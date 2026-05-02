"""
China Permanent Portfolio — 主流程编排
python scripts/pipeline.py --mode [full|signal|backtest|paper|status]
"""

import os
import sys
import argparse
import sqlite3
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))

from config import config, ASSETS
from data_fetcher import init_db, fetch_all_prices, get_latest_price
from signal_generator import SignalGenerator, generate_signals
from position_sizer import calculate_position
from portfolio_utils import format_portfolio_status, compute_deviation
from performance import compute_metrics, generate_report
from push import push_signal_summary

try:
    from backtest_engine import BacktestEngine
except ImportError:
    BacktestEngine = None


def init_portfolio():
    """初始化组合（写入目标权重）"""
    init_db()
    conn = sqlite3.connect(
        os.path.join(os.path.dirname(__file__), "..", "data", "portfolio.db")
    )

    # 清空旧数据
    conn.execute("DELETE FROM portfolio_state")
    conn.commit()

    for key, asset in ASSETS.items():
        if asset.enabled:
            conn.execute(
                "INSERT INTO portfolio_state (asset, ticker, shares, avg_price) VALUES (?, ?, 0, 0)",
                (key, asset.ticker)
            )
    conn.close()
    print("✅ 组合初始化完成")


def run_signal_mode():
    """快速信号模式"""
    print("=== 信号生成模式 ===")
    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")

    print("📥 获取数据中...")
    prices = fetch_all_prices(start, end)
    if not prices:
        print("❌ 数据获取失败")
        return

    for key, df in prices.items():
        latest = df["close"].iloc[-1]
        print(f"  {key}: 最新价={latest:.4f}, 数据行数={len(df)}")

    print("\n📊 信号分析...")
    signals = generate_signals(prices)

    print("\n【信号结果】")
    for s in signals:
        icon = "🟢" if s.direction == "buy" else ("🔴" if s.direction == "sell" else "⚪")
        print(f"  {icon} [{s.signal_type}] {s.asset}: {s.direction} — {s.reason}")

    dev_df = compute_deviation()
    if not dev_df.empty:
        print("\n【偏离度】")
        for _, r in dev_df.iterrows():
            dev = r["deviation_pct"]
            status = "✅" if abs(dev) < 5 else f"⚠️ {dev:+.1f}%"
            print(f"  {r['name']:<8} 目标{r['target_weight']*100:.0f}% 当前{r['current_weight']*100:.1f}% {status}")

    max_dev = dev_df["deviation"].abs().max() if not dev_df.empty else 0
    print(f"\n最大偏离: {max_dev*100:.1f}%")
    if max_dev > config.rebalance_threshold:
        print("⚠️ 超过阈值，需要再平衡")
    else:
        print("✅ 偏离在可控范围")


def run_backtest_mode(start: str, end: str, mode: str):
    """回测模式"""
    print(f"=== 回测模式: {start} ~ {end} ===")
    if BacktestEngine is None:
        print("❌ backtest_engine 未正确加载")
        return

    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "data"), exist_ok=True)
    init_db()

    engine = BacktestEngine(start, end)
    equity = engine.run()
    metrics = engine.get_metrics(equity)
    engine.save_results(equity, metrics)

    report = generate_report(equity, mode)
    print(report)


def run_status_mode():
    """状态查询模式"""
    print("=== 当前组合状态 ===")
    print(format_portfolio_status())


def run_full_mode():
    """完整模式：信号 + 推送"""
    print("=== 完整模式 ===")
    run_signal_mode()
    print("\n" + "="*50)
    msg = push_signal_summary("feishu")
    print(f"\n✅ 推送完成")


def run_paper_mode():
    """模拟交易模式"""
    print("=== 模拟交易模式 ===")
    print("模拟交易功能开发中...")


def main():
    parser = argparse.ArgumentParser(description="China Permanent Portfolio Pipeline")
    parser.add_argument("--mode", default="status",
                       choices=["full", "signal", "backtest", "paper", "status", "init"],
                       help="运行模式")
    parser.add_argument("--start", default="2022-01-01", help="回测开始日期")
    parser.add_argument("--end", default=datetime.now().strftime("%Y-%m-%d"), help="回测结束日期")
    parser.add_argument("--no-push", action="store_true", help="禁用推送")
    args = parser.parse_args()

    if args.mode == "init":
        init_portfolio()
    elif args.mode == "signal":
        run_signal_mode()
    elif args.mode == "backtest":
        run_backtest_mode(args.start, args.end, config.position_mode)
    elif args.mode == "paper":
        run_paper_mode()
    elif args.mode == "status":
        run_status_mode()
    elif args.mode == "full":
        run_full_mode()
    else:
        print("未知模式")


if __name__ == "__main__":
    main()
