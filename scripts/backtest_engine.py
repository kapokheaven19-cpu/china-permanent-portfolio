"""
China Permanent Portfolio — 回测引擎
"""

import pandas as pd
import numpy as np
import sqlite3
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from config import ASSETS, config
from data_fetcher import fetch_all_prices, init_db
from signal_generator import SignalGenerator
from position_sizer import calculate_position


class BacktestEngine:
    def __init__(self, start_date: str, end_date: str, initial_cash: float = None):
        self.start = start_date
        self.end = end_date
        self.initial_cash = initial_cash or config.backtest_initial_cash
        self.cash = self.initial_cash
        self.holdings: Dict[str, float] = {k: 0.0 for k in ASSETS if ASSETS[k].enabled}
        self.portfolio_values: List[Dict] = []
        self.trades: List[Dict] = []
        self.prices: Dict[str, pd.DataFrame] = {}

    def load_data(self):
        """加载回测期间数据"""
        self.prices = fetch_all_prices(self.start, self.end, use_cache=False)
        print(f"[Backtest] Loaded {len(self.prices)} assets")

    def _get_price(self, ticker: str, date: str) -> float:
        """获取指定日期收盘价"""
        if ticker not in self.prices:
            return None
        df = self.prices[ticker]
        row = df[df["date"] <= date]
        if row.empty:
            return None
        return row["close"].iloc[-1]

    def _get_portfolio_value(self, date: str) -> float:
        """计算组合市值"""
        total = self.cash
        for key, asset in ASSETS.items():
            if not asset.enabled or key not in self.holdings:
                continue
            price = self._get_price(asset.ticker, date)
            if price:
                total += self.holdings[key] * price
        return total

    def run(self) -> pd.DataFrame:
        """运行回测"""
        if not self.prices:
            self.load_data()

        # 获取所有交易日
        all_dates = set()
        for df in self.prices.values():
            all_dates.update(df["date"].tolist())
        dates = sorted([d for d in all_dates if self.start <= d <= self.end])

        if not dates:
            print("[ERROR] No trading data in range")
            return pd.DataFrame()

        last_rebalance_date = None
        quarter_months = {3, 6, 9, 12}  # 季度末

        for date in dates:
            # 季度再平衡
            month = int(date[5:7])
            need_rebalance = (
                last_rebalance_date is None or
                (month in quarter_months and date > last_rebalance_date)
            )

            if need_rebalance:
                self._rebalance(date)
                last_rebalance_date = date

            # 记录每日组合价值
            pv = self._get_portfolio_value(date)
            prev_pv = self.portfolio_values[-1]["portfolio_value"] if self.portfolio_values else pv
            self.portfolio_values.append({
                "date": date,
                "portfolio_value": pv,
                "cash": self.cash,
                "daily_return": (pv - prev_pv) / prev_pv if prev_pv > 0 else 0,
            })

        return pd.DataFrame(self.portfolio_values)

    def _rebalance(self, date: str):
        """执行再平衡"""
        total_value = self._get_portfolio_value(date)
        allocation, shares = calculate_position(total_value, self.prices)

        for key, asset in ASSETS.items():
            if not asset.enabled:
                continue
            price = self._get_price(asset.ticker, date)
            if price is None or price <= 0:
                continue

            target_value = allocation.get(key, 0)
            current_value = self.holdings[key] * price
            diff = target_value - current_value

            if abs(diff) > total_value * 0.01:  # 变动超过1%才交易
                new_shares = int(target_value / price)
                self.holdings[key] = new_shares
                self.cash -= diff
                self.trades.append({
                    "date": date,
                    "asset": key,
                    "ticker": asset.ticker,
                    "old_shares": self.holdings[key],
                    "new_shares": new_shares,
                    "price": price,
                    "cash_flow": -diff,
                })

    def get_metrics(self, equity_curve: pd.DataFrame) -> Dict:
        """计算绩效指标"""
        if equity_curve.empty:
            return {}

        returns = equity_curve["daily_return"].dropna()
        equity = equity_curve["portfolio_value"]

        # 总收益
        total_return = (equity.iloc[-1] / equity.iloc[0] - 1) if equity.iloc[0] > 0 else 0

        # 年化收益
        days = (datetime.strptime(self.end, "%Y-%m-%d") -
                datetime.strptime(self.start, "%Y-%m-%d")).days
        ann_return = (1 + total_return) ** (365 / max(days, 1)) - 1

        # 最大回撤
        peak = equity.cummax()
        drawdown = (equity - peak) / peak
        max_dd = drawdown.min()

        # 夏普比率
        ann_vol = returns.std() * np.sqrt(252)
        sharpe = (ann_return - config.risk_free_rate) / ann_vol if ann_vol > 0 else 0

        # Calmar比率
        calmar = ann_return / abs(max_dd) if max_dd != 0 else 0

        # 胜率
        win_rate = (returns > 0).mean()

        return {
            "total_return": total_return,
            "annualized_return": ann_return,
            "max_drawdown": max_dd,
            "sharpe_ratio": sharpe,
            "calmar_ratio": calmar,
            "win_rate": win_rate,
            "trade_count": len(self.trades),
        }

    def save_results(self, equity_curve: pd.DataFrame, metrics: Dict):
        """保存回测结果"""
        init_db()
        conn = sqlite3.connect(
            os.path.join(os.path.dirname(__file__), "..", "data", "portfolio.db")
        )
        run_id = str(uuid.uuid4())[:8]

        conn.execute("""
            INSERT INTO backtest_results
            (run_id, start_date, end_date, total_return, annualized_return,
             max_drawdown, sharpe_ratio, calmar_ratio, win_rate, trade_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (run_id, self.start, self.end, metrics["total_return"],
              metrics["annualized_return"], metrics["max_drawdown"],
              metrics["sharpe_ratio"], metrics["calmar_ratio"],
              metrics["win_rate"], metrics["trade_count"]))
        conn.commit()
        conn.close()

        print(f"[Backtest] Results saved: run_id={run_id}")
        return run_id


def run_backtest(start: str, end: str, mode: str = "equal_weight") -> Tuple[pd.DataFrame, Dict]:
    """快速入口"""
    import os
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "data"), exist_ok=True)
    init_db()

    engine = BacktestEngine(start, end)
    equity = engine.run()
    metrics = engine.get_metrics(equity)
    engine.save_results(equity, metrics)

    print(f"\n=== Backtest Results ({mode}) ===")
    print(f"Period: {start} ~ {end}")
    print(f"Total Return: {metrics['total_return']*100:.2f}%")
    print(f"Ann. Return:  {metrics['annualized_return']*100:.2f}%")
    print(f"Max Drawdown: {metrics['max_drawdown']*100:.2f}%")
    print(f"Sharpe:       {metrics['sharpe_ratio']:.3f}")
    print(f"Calmar:       {metrics['calmar_ratio']:.3f}")
    print(f"Win Rate:     {metrics['win_rate']*100:.1f}%")
    print(f"Trades:       {metrics['trade_count']}")

    return equity, metrics


if __name__ == "__main__":
    run_backtest("2022-01-01", "2026-01-01")
