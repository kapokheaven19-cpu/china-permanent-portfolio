"""
China Permanent Portfolio — 组合管理工具
持仓查询 / 再平衡计算 / 偏离度分析
"""

import sqlite3
import pandas as pd
from datetime import datetime
from typing import Dict, Optional

from config import ASSETS
from data_fetcher import get_latest_price, get_db_path


def get_current_portfolio() -> pd.DataFrame:
    """查询当前持仓状态"""
    conn = sqlite3.connect(get_db_path())
    df = pd.read_sql("SELECT * FROM portfolio_state WHERE id=1", conn)
    conn.close()
    return df


def get_portfolio_value() -> float:
    """计算当前组合总市值"""
    conn = sqlite3.connect(get_db_path())
    holdings = pd.read_sql("SELECT * FROM portfolio_state", conn)
    conn.close()

    total = 0.0
    for _, row in holdings.iterrows():
        price = get_latest_price(row["ticker"]) or row["current_price"] or 0
        total += row["shares"] * price
    return total


def compute_deviation() -> pd.DataFrame:
    """
    计算各资产当前偏离度
    返回: DataFrame[asset, target_weight, current_weight, deviation]
    """
    conn = sqlite3.connect(get_db_path())
    holdings = pd.read_sql("SELECT * FROM portfolio_state", conn)
    conn.close()

    rows = []
    total_value = get_portfolio_value()

    for key, asset in ASSETS.items():
        if not asset.enabled:
            continue
        h = holdings[holdings["asset"] == key]
        if h.empty:
            current_weight = 0.0
        else:
            price = get_latest_price(asset.ticker) or h.iloc[0]["current_price"] or 0
            value = h.iloc[0]["shares"] * price
            current_weight = value / total_value if total_value > 0 else 0

        deviation = current_weight - asset.weight
        rows.append({
            "asset": key,
            "name": asset.name,
            "ticker": asset.ticker,
            "target_weight": asset.weight,
            "current_weight": current_weight,
            "deviation": deviation,
            "deviation_pct": deviation * 100,
        })

    return pd.DataFrame(rows)


def format_portfolio_status() -> str:
    """格式化当前组合状态"""
    conn = sqlite3.connect(get_db_path())
    holdings = pd.read_sql("SELECT * FROM portfolio_state", conn)
    conn.close()

    if holdings.empty:
        return "组合状态: 空仓，请先运行初始化"

    lines = [
        "【永久组合 当前状态】",
        f"更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        ""
    ]

    total_value = get_portfolio_value()
    lines.append(f"总市值: ¥{total_value:,.2f}")
    lines.append("")
    lines.append(f"{'资产':<8} {'名称':<10} {'份额':>8} {'现价':>10} {'市值':>12} {'权重':>8} {'目标':>8} {'偏离':>8}")
    lines.append("-" * 80)

    for key, asset in ASSETS.items():
        if not asset.enabled:
            continue
        h = holdings[holdings["asset"] == key]
        if h.empty:
            shares = 0
            price = get_latest_price(asset.ticker) or 0
            value = 0
        else:
            shares = h.iloc[0]["shares"]
            price = get_latest_price(asset.ticker) or h.iloc[0]["current_price"] or 0
            value = shares * price

        weight = value / total_value if total_value > 0 else 0
        dev = weight - asset.weight
        dev_str = f"{dev*100:+.1f}%"
        lines.append(
            f"{key:<8} {asset.name:<10} {shares:>8} {price:>10.4f} {value:>12,.2f} "
            f"{weight*100:>7.1f}% {asset.weight*100:>7.1f}% {dev_str:>8}"
        )

    lines.append("-" * 80)
    dev_df = compute_deviation()
    max_dev = dev_df["deviation"].abs().max()
    status = "✅ 正常" if max_dev < 0.05 else f"⚠️ 偏离 {max_dev*100:.1f}%，建议再平衡"
    lines.append(f"最大偏离: {max_dev*100:.1f}%  {status}")

    return "\n".join(lines)


if __name__ == "__main__":
    print(format_portfolio_status())
