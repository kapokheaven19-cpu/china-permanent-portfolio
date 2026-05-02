-- China Permanent Portfolio Schema
-- SQLite3

-- 持仓状态表（每资产一行）
CREATE TABLE IF NOT EXISTS portfolio_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset TEXT NOT NULL UNIQUE,
    ticker TEXT NOT NULL,
    shares REAL NOT NULL,
    avg_price REAL NOT NULL,
    current_price REAL,
    updated_at TEXT DEFAULT (datetime('now'))
);

-- 每日价格数据
CREATE TABLE IF NOT EXISTS daily_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    date TEXT NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    UNIQUE(ticker, date)
);

-- 信号记录
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    asset TEXT NOT NULL,
    ticker TEXT,
    direction TEXT NOT NULL,
    reason TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 再平衡记录
CREATE TABLE IF NOT EXISTS rebalance_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    asset TEXT NOT NULL,
    ticker TEXT NOT NULL,
    old_shares REAL NOT NULL,
    new_shares REAL NOT NULL,
    price REAL NOT NULL,
    cash_flow REAL NOT NULL,
    reason TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 回测结果
CREATE TABLE IF NOT EXISTS backtest_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    total_return REAL NOT NULL,
    annualized_return REAL NOT NULL,
    max_drawdown REAL NOT NULL,
    sharpe_ratio REAL,
    calmar_ratio REAL,
    win_rate REAL,
    trade_count INTEGER,
    params TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

-- 绩效指标快照
CREATE TABLE IF NOT EXISTS performance_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL UNIQUE,
    portfolio_value REAL NOT NULL,
    daily_return REAL,
    cumulative_return REAL,
    portfolio_volatility REAL,
    max_drawdown REAL,
    sharpe_ratio REAL,
    created_at TEXT DEFAULT (datetime('now'))
);

-- FTS5 搜索
CREATE VIRTUAL TABLE IF NOT EXISTS signals_fts USING fts5(
    signal_type, asset, direction, reason, content='signals', content_rowid='id'
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_prices_ticker_date ON daily_prices(ticker, date);
CREATE INDEX IF NOT EXISTS idx_signals_date ON signals(date);
CREATE INDEX IF NOT EXISTS idx_rebalance_date ON rebalance_log(date);
