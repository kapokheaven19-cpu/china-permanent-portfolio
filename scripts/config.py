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
        ticker="000300.SS",      # Yahoo格式：沪深300指数
        market="XSHG",
        asset_class="stock",
        weight=0.25,
        notes="沪深300指数（Yahoo: 000300.SS，可换成 510310.SS ETF）"
    ),
    "bond": Asset(
        name="国债30",
        ticker="512880.SS",      # 国债30ETF（Yahoo格式）
        market="SH",
        asset_class="bond",
        weight=0.25,
        notes="国债ETF，可换成 511010.SS"
    ),
    "gold": Asset(
        name="黄金ETF",
        ticker="518880.SS",
        market="XSHG",
        asset_class="gold",
        weight=0.25,
        notes="黄金ETF（华安黄金）"
    ),
    "cash": Asset(
        name="货币基金",
        ticker="511850.SS",
        market="XSHG",
        asset_class="cash",
        weight=0.25,
        notes="现金管理，货币基金ETF"
    ),
}

# 备用资产映射（当主 ETF 数据不可用时，Yahoo 格式 .SS/.SZ）
FALLBACK_ASSETS: Dict[str, List[str]] = {
    "stock": ["510310.SS", "159919.SZ", "000300.SS"],  # 沪深300 ETF
    "gold":  ["518800.SS", "159934.SZ"],
    "bond":  ["511010.SS", "511030.SS"],
    "cash":  ["511880.SS", "511850.SS"],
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
