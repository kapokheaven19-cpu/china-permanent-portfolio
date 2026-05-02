"""
China Permanent Portfolio — 信号生成模块
生成: 再平衡信号 / 趋势跟踪信号 / 风险规避信号
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, field

from config import ASSETS, config
from data_fetcher import fetch_all_prices, get_latest_price, store_signal


@dataclass
class Signal:
    date: str
    signal_type: str      # rebalance / trend_follow / risk_off / all_clear
    asset: str            # stock / bond / gold / cash / portfolio
    direction: str         # buy / sell / hold
    reason: str
    confidence: float = 0.5


class SignalGenerator:
    def __init__(self, prices: Dict[str, pd.DataFrame]):
        self.prices = prices
        self.results: List[Signal] = []

    def compute_weights(self) -> Dict[str, float]:
        """计算各资产当前权重（基于最新价格）"""
        weights = {}
        total = 0.0
        values = {}

        for key, asset in ASSETS.items():
            if key not in self.prices or not asset.enabled:
                continue
            price = get_latest_price(asset.ticker)
            if price is None:
                df = self.prices[key]
                price = df["close"].iloc[-1]
            values[key] = price
            total += price

        for key, price in values.items():
            weights[key] = price / total if total > 0 else 0.0

        return weights

    def check_rebalance(self, current_weights: Dict[str, float]) -> List[Signal]:
        """检查是否需要再平衡"""
        signals = []
        today = datetime.now().strftime("%Y-%m-%d")

        for key, asset in ASSETS.items():
            if not asset.enabled:
                continue
            target = asset.weight
            current = current_weights.get(key, 0.0)
            deviation = abs(current - target)

            if deviation > config.rebalance_threshold:
                direction = "buy" if current < target else "sell"
                signals.append(Signal(
                    date=today,
                    signal_type="rebalance",
                    asset=key,
                    direction=direction,
                    reason=f"偏离 {deviation*100:.1f}% (目标{target*100:.0f}%, 当前{current*100:.1f}%)",
                    confidence=min(deviation / 0.10, 1.0)
                ))
                store_signal(today, "rebalance", key, asset.ticker, direction,
                           f"偏离 {deviation*100:.1f}%")

        if not signals:
            signals.append(Signal(
                date=today,
                signal_type="rebalance",
                asset="portfolio",
                direction="hold",
                reason="各资产偏离度在阈值内，无需调整",
                confidence=0.9
            ))

        return signals

    def check_trend(self) -> List[Signal]:
        """趋势跟踪信号（均线金叉/死叉）"""
        if not config.trend_enabled:
            return []

        signals = []
        today = datetime.now().strftime("%Y-%m-%d")

        for key, asset in ASSETS.items():
            if key not in self.prices or not asset.enabled:
                continue
            df = self.prices[key].tail(config.ma_long + 5).copy()
            if len(df) < config.ma_long:
                continue

            ma_short = df["close"].rolling(config.ma_short).mean()
            ma_long = df["close"].rolling(config.ma_long).mean()

            if ma_short.iloc[-1] > ma_long.iloc[-1] and ma_short.iloc[-2] <= ma_long.iloc[-2]:
                signals.append(Signal(
                    date=today,
                    signal_type="trend_follow",
                    asset=key,
                    direction="buy",
                    reason=f"MA{config.ma_short}上穿MA{config.ma_long}，均线多头",
                    confidence=0.6
                ))
            elif ma_short.iloc[-1] < ma_long.iloc[-1] and ma_short.iloc[-2] >= ma_long.iloc[-2]:
                signals.append(Signal(
                    date=today,
                    signal_type="trend_follow",
                    asset=key,
                    direction="sell",
                    reason=f"MA{config.ma_short}下穿MA{config.ma_long}，均线空头",
                    confidence=0.6
                ))

        return signals

    def check_risk_off(self) -> List[Signal]:
        """风险规避信号（VIX/恐慌指数）"""
        # 简版：用沪深300波动率代替
        if "stock" not in self.prices:
            return []

        signals = []
        today = datetime.now().strftime("%Y-%m-%d")
        df = self.prices["stock"].tail(20).copy()

        if len(df) < 20:
            return []

        # 布林带判断
        ma20 = df["close"].rolling(20).mean()
        std20 = df["close"].rolling(20).std()
        upper = ma20 + 2 * std20
        lower = ma20 - 2 * std20

        latest = df["close"].iloc[-1]
        if latest < lower.iloc[-1]:
            signals.append(Signal(
                date=today,
                signal_type="risk_off",
                asset="portfolio",
                direction="sell",
                reason="价格跌破布林带下轨，市场恐慌信号",
                confidence=0.7
            ))
        elif latest > upper.iloc[-1]:
            signals.append(Signal(
                date=today,
                signal_type="all_clear",
                asset="portfolio",
                direction="buy",
                reason="价格突破布林带上轨，市场强势信号",
                confidence=0.7
            ))

        return signals

    def generate_all(self) -> List[Signal]:
        """生成所有信号"""
        current_weights = self.compute_weights()
        all_signals = []

        all_signals.extend(self.check_rebalance(current_weights))
        all_signals.extend(self.check_trend())
        all_signals.extend(self.check_risk_off())

        self.results = all_signals
        return all_signals


def generate_signals(prices: Dict[str, pd.DataFrame]) -> List[Signal]:
    """快速入口"""
    gen = SignalGenerator(prices)
    return gen.generate_all()
