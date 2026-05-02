"""
China Permanent Portfolio — Configuration
四大核心资产配置 + 策略参数
"""

from dataclasses import dataclass, field
from typing import Dict, List

# ========================
# 四大核心资产定义
# ========================
@dataclass
class Asset:
    name: str          # 显示名称
    ticker: str        # 代码
    market: str        # 市场: XSHG (上海) / XSHE (深圳) / SZ (深圳)
    asset_class: str   # 资产类别: stock / bond / gold / cash
    weight: float      # 目标权重
    enabled: bool = True
    notes: str = ""

ASSETS: Dict[str, Asset] = {
    "stock": Asset(
        name="沪深300",
        ticker="sh510300",       # 沪深300ETF（腾讯财经格式）
        market="XSHG",
        asset_class="stock",
        weight=0.25,
        notes="沪深300 ETF（510300）"
    ),
    "bond": Asset(
        name="国债30",
        ticker="sh511010",       # 国债ETF（腾讯财经格式）
        market="XSHG",
        asset_class="bond",
        weight=0.25,
        notes="国债ETF（511010）"
    ),
    "gold": Asset(
        name="黄金ETF",
        ticker="sh518880",
        market="XSHG",
        asset_class="gold",
        weight=0.25,
        notes="黄金ETF（华安黄金518880）"
    ),
    "cash": Asset(
        name="货币基金",
        ticker="sh511990",
        market="XSHG",
        asset_class="cash",
        weight=0.25,
        notes="货币基金ETF（华安现金管理511990）"
    ),
}

# 备用资产映射（当主 ETF 数据不可用时，Yahoo 格式 .SS/.SZ）
FALLBACK_ASSETS: Dict[str, List[str]] = {
    "stock": ["sh510300", "sh510310", "sz159919"],  # 沪深300 ETF
    "gold":  ["sh518880", "sh518800", "sz159934"],
    "bond":  ["sh511010", "sh511030"],
    "cash":  ["sh511990", "sh511880"],
}

# ========================
# 策略参数
# ========================
@dataclass
class StrategyConfig:
    # 再平衡
    rebalance_threshold: float = 0.05   # 偏离 >5% 触发再平衡
    rebalance_freq: str = "quarterly"    # quarterly / monthly / threshold_only

    # 趋势过滤
    trend_enabled: bool = False
    ma_short: int = 20                   # 短期均线（天）
    ma_long: int = 60                   # 长期均线（天）

    # 仓位计算
    position_mode: str = "equal_weight"  # equal_weight / kelly / risk_parity / vol_adj

    # Kelly 公式参数
    kelly_fraction: float = 0.25        # Kelly * fraction（保守使用）

    # 风险平价参数
    risk_free_rate: float = 0.02        # 无风险利率（年化）

    # 回测参数
    backtest_initial_cash: float = 1_000_000.0  # 初始资金 100万

    # 数据源
    data_source: str = "akshare"         # akshare / tushare / wind
    data_cache_days: int = 1             # 缓存天数

    # 推送
    push_enabled: bool = True
    push_time: str = "09:15"            # 每日推送时间

    # 回测指数增强（趋势过滤）
    use_trend_filter: bool = False      # True = 破位时减仓/空仓
    drawdown_stop: float = 0.10        # 回撤 >10% 时止损提示

config = StrategyConfig()
