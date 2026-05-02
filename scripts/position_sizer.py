"""
China Permanent Portfolio — 仓位计算模块
支持: 等权 / Kelly公式 / 风险平价 / 波动率调整
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple

from config import ASSETS, config


def calculate_equal_weight(cash: float) -> Dict[str, float]:
    """等权重25%×4"""
    allocation = {}
    for key, asset in ASSETS.items():
        if asset.enabled:
            allocation[key] = cash * asset.weight
    return allocation


def calculate_kelly(prices: Dict[str, pd.DataFrame], cash: float) -> Dict[str, float]:
    """
    Kelly 公式: f* = (bp - q) / b
    b = 赔率, p = 胜率, q = 败率
    简化版：用历史收益率计算
    """
    allocation = {}
    win_rates = {}
    avg_returns = {}

    for key, asset in ASSETS.items():
        if key not in prices or not asset.enabled:
            continue
        df = prices[key].tail(60).copy()
        if len(df) < 20:
            continue

        returns = df["close"].pct_change().dropna()
        wr = (returns > 0).mean()           # 胜率
        avg_win = returns[returns > 0].mean() if (returns > 0).any() else 0
        avg_loss = abs(returns[returns < 0].mean()) if (returns < 0).any() else 0.001

        b = avg_win / avg_loss if avg_loss > 0 else 1.0  # 赔率
        p = wr
        q = 1 - wr

        kelly = (b * p - q) / b if b > 0 else 0
        kelly = max(0, min(kelly * config.kelly_fraction, 0.50))  # 上限50%

        win_rates[key] = wr
        avg_returns[key] = kelly

    # 归一化
    total = sum(max(0, v) for v in avg_returns.values())
    for key, v in avg_returns.items():
        allocation[key] = cash * (max(0, v) / total if total > 0 else 0.25)

    return allocation


def calculate_risk_parity(prices: Dict[str, pd.DataFrame], cash: float) -> Dict[str, float]:
    """
    风险平价：各资产对组合总风险的贡献相等
    权重 ∝ 1 / volatility
    """
    volatilities = {}

    for key, asset in ASSETS.items():
        if key not in prices or not asset.enabled:
            continue
        df = prices[key].tail(60).copy()
        if len(df) < 20:
            volatilities[key] = 0.25
            continue

        returns = df["close"].pct_change().dropna()
        vol = returns.std() * np.sqrt(252)  # 年化波动率
        volatilities[key] = vol if vol > 0 else 0.01

    # 波动率倒数加权
    inv_vol = {k: 1 / v for k, v in volatilities.items()}
    total = sum(inv_vol.values())
    allocation = {k: cash * (v / total) for k, v in inv_vol.items()}

    return allocation


def calculate_vol_adj(prices: Dict[str, pd.DataFrame], cash: float) -> Dict[str, float]:
    """
    波动率调整仓位：波动率高的资产减仓，低的加仓
    权重 = 目标权重 / 波动率（归一化后）
    """
    vols = {}

    for key, asset in ASSETS.items():
        if key not in prices or not asset.enabled:
            continue
        df = prices[key].tail(20).copy()
        if len(df) < 10:
            vols[key] = 1.0
            continue
        returns = df["close"].pct_change().dropna()
        vols[key] = returns.std() * np.sqrt(252) if len(returns) > 0 else 1.0

    adj_weights = {}
    for key, asset in ASSETS.items():
        if not asset.enabled:
            continue
        vol = vols.get(key, 1.0)
        adj_weights[key] = asset.weight / vol if vol > 0 else asset.weight

    # 归一化
    total = sum(adj_weights.values())
    return {k: cash * (v / total) for k, v in adj_weights.items()}


def calculate_shares(allocation: Dict[str, float], prices: Dict[str, pd.DataFrame]) -> Dict[str, int]:
    """将资金分配转换为份额数量（取整）"""
    shares = {}
    for key, amount in allocation.items():
        if key not in prices:
            continue
        price = prices[key]["close"].iloc[-1]
        shares[key] = int(amount / price)
    return shares


def calculate_position(cash: float, prices: Dict[str, pd.DataFrame],
                       mode: str = None) -> Tuple[Dict[str, float], Dict[str, int]]:
    """
    主入口：根据配置的模式计算仓位
    返回: (资金分配, 份额数量)
    """
    mode = mode or config.position_mode

    if mode == "kelly":
        allocation = calculate_kelly(prices, cash)
    elif mode == "risk_parity":
        allocation = calculate_risk_parity(prices, cash)
    elif mode == "vol_adj":
        allocation = calculate_vol_adj(prices, cash)
    else:
        allocation = calculate_equal_weight(cash)

    shares = calculate_shares(allocation, prices)
    return allocation, shares


if __name__ == "__main__":
    # 简单测试
    print("Position sizing modes:")
    for mode in ["equal_weight", "kelly", "risk_parity", "vol_adj"]:
        print(f"  {mode}: not tested (no price data)")
