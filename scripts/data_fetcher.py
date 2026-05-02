"""
China Permanent Portfolio — 数据获取模块
支持: 腾讯财经（主）/ akshare / Yahoo Finance / 手动CSV导入
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Optional
import os
import sys
import time
import re
import subprocess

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


def _fetch_tencent(tickers: list) -> Optional[Dict[str, dict]]:
    """
    使用腾讯财经 API 获取实时行情（支持批量）
   腾讯字段顺序（~分隔）:
        0: 未知, 1: 名称, 2: 代码, 3: 当前价, 4: 昨收, 5: 今开,
        6: 成交量(股), 30: 时间戳
    """
    joined = ",".join(tickers)
    cmd = [
        "curl", "-s",
        f"https://qt.gtimg.cn/q={joined}",
        "-A", "Mozilla/5.0",
        "--noproxy", "*",
        "-m", "10",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        raw = result.stdout
        # 腾讯财经返回 GBK 编码
        try:
            raw_text = raw.decode("gbk", errors="replace")
        except Exception:
            raw_text = raw.decode("utf-8", errors="replace")
    except Exception as e:
        print(f"[WARN] 腾讯财经请求失败: {e}")
        return None

    if not raw_text or "nolog" in raw_text.lower():
        return None

    prices = {}
    for line in raw_text.split(";"):
        line = line.strip()
        if not line or "=" not in line:
            continue
        # v_sh510300="1~..."
        m = re.search(r'v_(\w+)="([^"]+)"', line)
        if not m:
            continue
        ticker_key = m.group(1)   # e.g. sh510300
        fields_str = m.group(2)
        fields = fields_str.split("~")
        if len(fields) < 31:
            continue
        try:
            prices[ticker_key] = {
                "name": fields[1],
                "code": fields[2],
                "price": float(fields[3]),
                "prev_close": float(fields[4]),
                "open": float(fields[5]),
                "volume": int(fields[6]),
                "timestamp": fields[30],
            }
        except (ValueError, IndexError):
            continue
    return prices if prices else None


def _fetch_yahoo(ticker: str, start: str, end: str) -> Optional[pd.DataFrame]:
    """Yahoo Finance 获取历史数据（备用）"""
    try:
        import yfinance as yf
        df = yf.download(ticker, start=start, end=end, progress=False,
                         auto_adjust=True, timeout=15)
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
            columns={"Open": "open", "High": "high", "Low": "low",
                     "Close": "close", "Volume": "volume"}
        )
    except Exception as e:
        print(f"[WARN] yfinance failed for {ticker}: {e}")
        return None


def _try_akshare(ticker: str, start: str, end: str) -> Optional[pd.DataFrame]:
    """akshare 后备（A股 ETF）"""
    try:
        import akshare as ak
        symbol = ticker.lstrip("szh").lstrip("0")
        mkt = "XSHG" if ticker.startswith("sh") else "XSHE"
        df = ak.stock_zh_a_hist(
            symbol=symbol,
            start_date=start.replace("-", ""),
            end_date=end.replace("-", ""),
            adjust="qfq"
        )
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


def fetch_realtime() -> Optional[Dict[str, dict]]:
    """
    获取所有配置资产的实时行情（腾讯财经）
    返回: {asset_key: {"price": float, "prev_close": float, "volume": int, "timestamp": str}}
    """
    tickers = [asset.ticker for asset in ASSETS.values() if asset.enabled]
    return _fetch_tencent(tickers)


def fetch_price(ticker: str, start: str, end: str,
                use_cache: bool = True) -> Optional[pd.DataFrame]:
    """
    获取单一资产历史价格数据（用于回测）
    先查缓存，再尝试腾讯实时->akshare->yfinance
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

    df = None

    # 腾讯实时（批量获取后，取最后一个收盘价作当日 close）
    rt = _fetch_tencent([ticker])
    if rt and ticker in rt:
        today = datetime.now().strftime("%Y-%m-%d")
        d = rt[ticker]
        df = pd.DataFrame([{
            "date": today,
            "open": d["open"],
            "high": d["price"],   # 腾讯无high/low，用当前价近似
            "low": d["price"],
            "close": d["price"],
            "volume": d["volume"],
        }])

    # akshare 后备
    if df is None or df.empty:
        df = _try_akshare(ticker, start, end)

    # yfinance 后备
    if df is None or df.empty:
        # 尝试把腾讯格式 sh510300 转成 Yahoo 格式
        yahoo_ticker = ticker
        if ticker.startswith("sh"):
            yahoo_ticker = ticker[2:] + ".SS"
        elif ticker.startswith("sz"):
            yahoo_ticker = ticker[2:] + ".SZ"
        df = _fetch_yahoo(yahoo_ticker, start, end)

    # 备用资产
    if df is None or df.empty:
        asset_key = next((k for k, v in ASSETS.items() if v.ticker == ticker), "")
        fb_tickers = FALLBACK_ASSETS.get(asset_key, [])
        for fb in fb_tickers:
            rt = _fetch_tencent([fb])
            if rt and fb in rt:
                today = datetime.now().strftime("%Y-%m-%d")
                d = rt[fb]
                df = pd.DataFrame([{
                    "date": today,
                    "open": d["open"],
                    "high": d["price"],
                    "low": d["price"],
                    "close": d["price"],
                    "volume": d["volume"],
                }])
                break
            df = _try_akshare(fb, start, end)
            if df is not None and not df.empty:
                break
            if fb.startswith("sh"):
                yf_t = fb[2:] + ".SS"
            elif fb.startswith("sz"):
                yf_t = fb[2:] + ".SZ"
            else:
                yf_t = fb
            df = _fetch_yahoo(yf_t, start, end)
            if df is not None and not df.empty:
                break

    # 先写入（INSERT OR REPLACE），再查缓存
    if df is None or df.empty:
        conn.close()
        return None

    # 用 INSERT OR REPLACE 写入（SQLite 独家语法）
    df["ticker"] = ticker
    conn.execute("DELETE FROM daily_prices WHERE ticker = ? AND date BETWEEN ? AND ?",
                (ticker, start, end))
    df.to_sql("daily_prices", conn, if_exists="append", index=False)
    conn.close()
    return df[["date", "open", "high", "low", "close", "volume"]]


def fetch_all_prices(start: str, end: str,
                     use_cache: bool = True) -> Dict[str, pd.DataFrame]:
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
        f"SELECT close FROM daily_prices WHERE ticker='{ticker}' "
        f"ORDER BY date DESC LIMIT 1",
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
        "INSERT INTO rebalance_log (date, asset, ticker, old_shares, new_shares, "
        "price, cash_flow, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (date, asset, ticker, old_shares, new_shares, price, cash_flow, reason)
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    # 测试腾讯财经实时行情
    print("=== 腾讯财经实时行情测试 ===")
    rt = fetch_realtime()
    if rt:
        for k, v in rt.items():
            print(f"  {k}: {v['name']} = {v['price']} (昨收 {v['prev_close']})")
    else:
        print("  实时行情获取失败")

    print("\n=== 近期价格测试 ===")
    init_db()
    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    data = fetch_all_prices(start, end)
    for key, df in data.items():
        if df is not None and not df.empty:
            print(f"  {key}: {len(df)} rows, latest={df['close'].iloc[-1]:.4f}")
        else:
            print(f"  {key}: 获取失败")
