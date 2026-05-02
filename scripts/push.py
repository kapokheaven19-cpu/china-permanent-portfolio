"""
China Permanent Portfolio — 飞书/微信推送模块
"""

import sqlite3
import pandas as pd
from datetime import datetime
from typing import Optional

from data_fetcher import get_db_path
from portfolio_utils import compute_deviation, get_portfolio_value
from config import ASSETS


def build_signal_message() -> str:
    """构建信号摘要消息"""
    conn = sqlite3.connect(get_db_path())

    # 最新信号
    signals = pd.read_sql(
        "SELECT * FROM signals ORDER BY date DESC, created_at DESC LIMIT 10",
        conn
    )

    # 再平衡记录
    rebalances = pd.read_sql(
        "SELECT * FROM rebalance_log ORDER BY date DESC LIMIT 5",
        conn
    )
    conn.close()

    lines = [
        "📊 **中国版永久投资组合** 信号日报",
        f"📅 {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        ""
    ]

    if not signals.empty:
        lines.append("【近期信号】")
        for _, s in signals.head(5).iterrows():
            icon = "🟢" if s["direction"] == "buy" else ("🔴" if s["direction"] == "sell" else "⚪")
            lines.append(f"{icon} {s['date']} [{s['signal_type']}] {s['asset']}: {s['direction']} — {s.get('reason','')}")
        lines.append("")

    # 偏离度
    dev_df = compute_deviation()
    if not dev_df.empty:
        total_value = get_portfolio_value()
        lines.append(f"【组合状态】总市值 ¥{total_value:,.2f}")
        lines.append(f"{'资产':<6} {'目标':>6} {'当前':>6} {'偏离':>6}")
        lines.append("-" * 30)
        for _, r in dev_df.iterrows():
            dev = r["deviation_pct"]
            status = "✅" if abs(dev) < 5 else ("🔴" if dev > 0 else "🟢")
            lines.append(
                f"{r['name']:<6} {r['target_weight']*100:>5.0f}% {r['current_weight']*100:>5.1f}% "
                f"{status}{dev:+.1f}%"
            )
        lines.append("")

    if not rebalances.empty:
        lines.append("【最近再平衡】")
        for _, r in rebalances.head(3).iterrows():
            lines.append(f"  {r['date']} {r['asset']}: {r['old_shares']:.0f}→{r['new_shares']:.0f}股")
        lines.append("")

    max_dev = dev_df["deviation"].abs().max() if not dev_df.empty else 0
    if max_dev > 0.05:
        lines.append("⚠️ **建议：触发再平衡**（偏离超5%）")
    else:
        lines.append("✅ **状态正常**，无需操作")

    return "\n".join(lines)


def push_to_feishu(message: str, chat_id: str = None) -> bool:
    """推送到飞书"""
    try:
        from send_message import send_message
        send_message(
            action="send",
            target=chat_id or "origin",
            message=message
        )
        return True
    except Exception as e:
        print(f"[WARN] Feishu push failed: {e}")
        return False


def push_signal_summary(platform: str = "feishu") -> str:
    """生成并推送信号摘要"""
    message = build_signal_message()
    if platform == "feishu":
        ok = push_to_feishu(message)
    else:
        print(message)
        ok = True
    return message


if __name__ == "__main__":
    msg = build_signal_message()
    print(msg)
