"""
China Permanent Portfolio — 数据获取模块
支持: akshare（A股/ETF）/ Yahoo Finance（国际品种）/ 手动CSV导入
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Optional
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from config import ASSETS, FALLBACK_ASSETS

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "portfolio.db")


def get_db_path():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return DB_PATH


def init_db():
    """初始化数据库"""
    sql_path = os.path.join(os.path.dirname(__file__), "..", "schema.sql")
    conn = sqlite3.connect(get_db_path())
    with open(sql_path, "r") as f:
        conn.executescript(f.read())
    conn.close()


def _fetch_yahoo(ticker: str, start: str, end: str, delay: float = 0) -> Optional[pd.DataFrame]:
    """使用 Yahoo Finance 获取 ETF 数据"""
    if delay > 0:
        time.sleep(delay)
    try:
        import yfinance as yf
        yahoo_ticker = ticker  # 已经是 .SS / .SZ 格式
        df = yf.download(yahoo_ticker, start=start, end=end, progress=False, auto_adjust=True, timeout=15)
        if df is None or df.empty:
            return None
        df = df.reset_index()
        if "Date" in df.columns:
            df["date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
        elif "Datetime" in df.columns:
            df["date"] = pd.to_datetime(df["Datetime"]).dt.strftime("%Y-%m-%d")
        else:
            return None
        return df[["date", "Open", "High", "Low", "Close", "Volume"]].rename(
            columns={"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"}
        )
    except Exception as e:
        print(f"[WARN] yfinance failed for {ticker}: {e}")
        return None


def _try_akshare(ticker: str, start: str, end: str) -> Optional[pd.DataFrame]:
    """akshare 后备：仅用于 A 股"""
    try:
        import akshare as ak
        symbol = ticker.split(".")[0].lstrip("0")
        mkt = ticker.split(".")[-1]
        # A股用股票接口
        if mkt in ("SS", "SZ", "XSHG", "XSHE"):
            df = ak.stock_zh_a_hist(symbol=symbol, start_date=start.replace("-", ""),
                                     end_date=end.replace("-", ""), adjust="qfq")
        else:
            return None
        if df is None or df.empty:
            return None
        df = df.rename(columns={
            "日期": "date", "开盘": "open", "收盘": "close",
            "最高": "high", "最低": "low", "成交量": "volume"
        })
        df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        for col in ["open", "high", "low", "close", "volume"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df[["date", "open", "high", "low", "close", "volume"]]
    except Exception as e:
        print(f"[WARN] akshare failed for {ticker}: {e}")
        return None


def fetch_price(ticker: str, start: str, end: str, use_cache: bool = True) -> Optional[pd.DataFrame]:
    """
    获取单一资产价格数据
    先查缓存，再尝试多个数据源
    """
    conn = sqlite3.connect(get_db_path())

    # 查缓存
    if use_cache:
        cached = pd.read_sql(
            f"SELECT date, open, high, low, close, volume FROM daily_prices "
            f"WHERE ticker='{ticker}' AND date BETWEEN '{start}' AND '{end}' "
            f"ORDER BY date",
            conn, parse_dates=["date"]
        )
        if len(cached) >= 10:
            conn.close()
            return cached

    # 尝试 Yahoo Finance（主）
    df = _fetch_yahoo(ticker, start, end)
    # 尝试 akshare 后备
    if df is None or df.empty:
        df = _try_akshare(ticker, start, end)
    # 尝试备用代码
    asset_key = next((k for k, v in ASSETS.items() if v.ticker == ticker), "")
    fb_tickers = FALLBACK_ASSETS.get(asset_key, [])
    if (df is None or df.empty) and fb_tickers:
        for fb in fb_tickers:
            df = _fetch_yahoo(fb, start, end)
            if df is None or df.empty:
                df = _try_akshare(fb, start, end)
            if df is not None and not df.empty:
                break

    if df is None or df.empty:
        conn.close()
        return None

    # 写入缓存
    df["ticker"] = ticker
    df.to_sql("daily_prices", conn, if_exists="append", index=False)
    conn.close()
    return df[["date", "open", "high", "low", "close", "volume"]]


def fetch_all_prices(start: str, end: str, use_cache: bool = True) -> Dict[str, pd.DataFrame]:
    """获取所有配置资产的价格数据"""
    results = {}
    for key, asset in ASSETS.items():
        if not asset.enabled:
            continue
        df = fetch_price(asset.ticker, start, end, use_cache=use_cache)
        if df is not None and not df.empty:
            results[key] = df
        else:
            print(f"[WARN] Failed to fetch {key} ({asset.ticker})")
    return results


def get_latest_price(ticker: str) -> Optional[float]:
    """获取最新收盘价"""
    conn = sqlite3.connect(get_db_path())
    row = pd.read_sql(
        f"SELECT close FROM daily_prices WHERE ticker='{ticker}' ORDER BY date DESC LIMIT 1",
        conn
    )
    conn.close()
    return float(row["close"].iloc[0]) if not row.empty else None


def store_signal(date: str, signal_type: str, asset: str, ticker: str,
                 direction: str, reason: str = ""):
    """写入信号记录"""
    conn = sqlite3.connect(get_db_path())
    conn.execute(
        "INSERT INTO signals (date, signal_type, asset, ticker, direction, reason) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (date, signal_type, asset, ticker, direction, reason)
    )
    conn.commit()
    conn.close()


def store_rebalance(date: str, asset: str, ticker: str,
                    old_shares: float, new_shares: float, price: float,
                    cash_flow: float, reason: str = ""):
    """写入再平衡记录"""
    conn = sqlite3.connect(get_db_path())
    conn.execute(
        "INSERT INTO rebalance_log (date, asset, ticker, old_shares, new_shares, price, cash_flow, reason) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (date, asset, ticker, old_shares, new_shares, price, cash_flow, reason)
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    # 测试数据获取
    init_db()
    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")

    print("Fetching prices for all assets...")
    data = fetch_all_prices(start, end)
    for key, df in data.items():
        print(f"  {key}: {len(df)} rows, latest={df['close'].iloc[-1]:.4f}")
