"""
China Permanent Portfolio — 绩效分析模块
"""

import pandas as pd
import numpy as np
from typing import Dict, List
from datetime import datetime


def compute_metrics(equity_curve: pd.DataFrame, risk_free_rate: float = 0.02) -> Dict:
    """
    计算完整绩效指标
    """
    if equity_curve.empty or len(equity_curve) < 2:
        return {}

    equity = equity_curve["portfolio_value"]
    returns = equity_curve["daily_return"].dropna()

    # === 收益类 ===
    total_return = (equity.iloc[-1] / equity.iloc[0] - 1) if equity.iloc[0] > 0 else 0

    # 年化收益
    days = len(equity_curve)
    ann_return = (1 + total_return) ** (252 / max(days, 1)) - 1

    # === 风险类 ===
    ann_vol = returns.std() * np.sqrt(252)
    downside = returns[returns < 0]
    downside_std = downside.std() * np.sqrt(252) if len(downside) > 0 else 0

    # 最大回撤
    peak = equity.cummax()
    drawdown = (equity - peak) / peak
    max_drawdown = drawdown.min()
    max_drawdown_date = equity_curve.loc[drawdown.idxmin(), "date"] if drawdown.min() != 0 else ""

    # === 风险调整收益 ===
    sharpe = (ann_return - risk_free_rate) / ann_vol if ann_vol > 0 else 0
    sortino = (ann_return - risk_free_rate) / downside_std if downside_std > 0 else 0
    calmar = ann_return / abs(max_drawdown) if max_drawdown != 0 else 0

    # === 胜率类 ===
    win_rate = (returns > 0).mean()
    avg_win = returns[returns > 0].mean() if (returns > 0).any() else 0
    avg_loss = abs(returns[returns < 0].mean()) if (returns < 0).any() else 0
    profit_factor = abs(avg_win * win_rate / (avg_loss * (1 - win_rate))) if (1 - win_rate) > 0 else 0

    return {
        "total_return": total_return,
        "annualized_return": ann_return,
        "annualized_volatility": ann_vol,
        "max_drawdown": max_drawdown,
        "max_drawdown_date": max_drawdown_date,
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "calmar_ratio": calmar,
        "win_rate": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "profit_factor": profit_factor,
        "trading_days": days,
    }


def compare_with_benchmark(equity_curve: pd.DataFrame, benchmark_returns: pd.Series) -> Dict:
    """
    对比基准（沪深300指数）的超额收益
    benchmark_returns: Series with date index, daily returns
    """
    if equity_curve.empty:
        return {}

    strategy_returns = equity_curve["daily_return"].dropna()

    # 对齐日期
    common_dates = strategy_returns.index.intersection(benchmark_returns.index)
    if len(common_dates) == 0:
        return {}

    strat = strategy_returns.loc[common_dates]
    bench = benchmark_returns.loc[common_dates]

    excess = strat - bench
    tracking_error = excess.std() * np.sqrt(252)
    info_ratio = excess.mean() * 252 / tracking_error if tracking_error > 0 else 0

    beta = np.cov(strat, bench)[0][1] / np.var(bench) if np.var(bench) > 0 else 0

    return {
        "excess_return": excess.mean() * 252,
        "tracking_error": tracking_error,
        "information_ratio": info_ratio,
        "beta": beta,
    }


def generate_report(equity_curve: pd.DataFrame, mode: str = "equal_weight") -> str:
    """
    生成文本格式绩效报告
    """
    metrics = compute_metrics(equity_curve)
    if not metrics:
        return "数据不足，无法生成报告"

    lines = [
        "=" * 50,
        "   中国版永久投资组合 绩效报告",
        "=" * 50,
        f"策略模式: {mode}",
        f"回测期: {equity_curve['date'].iloc[0]} ~ {equity_curve['date'].iloc[-1]}",
        f"交易日数: {metrics['trading_days']}",
        "",
        "【收益】",
        f"  总收益:     {metrics['total_return']*100:>8.2f}%",
        f"  年化收益:   {metrics['annualized_return']*100:>8.2f}%",
        "",
        "【风险】",
        f"  年化波动率: {metrics['annualized_volatility']*100:>8.2f}%",
        f"  最大回撤:   {metrics['max_drawdown']*100:>8.2f}%  ({metrics['max_drawdown_date']})",
        "",
        "【风险调整收益】",
        f"  夏普比率:   {metrics['sharpe_ratio']:>8.3f}",
        f"  索提诺比率: {metrics['sortino_ratio']:>8.3f}",
        f"  卡玛比率:   {metrics['calmar_ratio']:>8.3f}",
        "",
        "【交易统计】",
        f"  胜率:       {metrics['win_rate']*100:>8.1f}%",
        f"  盈亏比:     {metrics['profit_factor']:>8.3f}",
        "",
        "=" * 50,
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print("Performance module loaded OK")
