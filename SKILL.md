---
name: china-permanent-portfolio
description: 中国版永久投资组合 — Harry Browne永久组合的A股实践版。触发：用户提到"永久组合"、"Permanent Portfolio"、"全天候配置"、"中国版永久投资"、"资产配置"。
---
## 项目状态
- 仓库: github.com/kapokheaven19-cpu/china-permanent-portfolio (public)
- 工作目录: ~/.hermes/skills/research/china-permanent-portfolio
- DB: data/portfolio.db (SQLite)
- 已完成: SKILL.md, schema.sql, config.py, data_fetcher.py, signal_generator.py, position_sizer.py, backtest_engine.py, performance.py, portfolio_utils.py, push.py, pipeline.py

## 四大核心资产配置
- 000300.SS: 沪深300 (25%) — stock
- 019547.SH: 超长期国债30年 (25%) — bond
- 518880.XSHG: 黄金ETF (25%) — gold
- 511850.XSHG: 货币基金 (25%) — cash

## 数据源踩坑记录
**yfinance** (主源):
- 限速: YFRateLimitError，短时间内多次请求触发
- 解决: 每次请求间加 5s+ delay，或批量请求后缓存
- 中国股票代码格式: 000300.SS (上交所) / 000001.SZ (深交所)

**akshare** (备源):
- eastmoney push2his.eastmoney.com: proxy问题，RemoteDisconnected
- Sina接口: ETF代码(518880,511850等)返回空数据，只适合A股个股
- 推荐替代方案: fund_etf_hist_em() (Eastmoney ETF页面) 或 baostock (无token免费A股)
- 安装: pip3 install akshare --quiet

**eastmoney直连**: curl返回exit code 52 (empty reply)，Python requests可能成功但不稳定

**网络故障时的备选**: 手动CSV导入 (data/manual/ 目录)

# China Permanent Portfolio — SKILL.md

## 核心理念

Harry Browne 永久组合：25% 股票 + 25% 长期国债 + 25% 黄金 + 25% 现金。

**中国版适配：**
- 25% 沪深300 ETF（A股核心股票）
- 25% 国债30ETF（长期国债）
- 25% 黄金ETF（实物黄金）
- 25% 货币基金/国债逆回购（现金管理）

**信号层（可选）：**
- 仅在风险资产破位时做再平衡提示
- 平时持有不动，极简管理
- 可选增强：趋势过滤、波动率仓位调整

## 项目结构

```
china-permanent-portfolio/
├── SKILL.md
├── README.md
├── .gitignore
├── schema.sql              # SQLite 表结构
├── scripts/
│   ├── __init__.py
│   ├── config.py           # 策略配置（资产/参数）
│   ├── data_fetcher.py     # 数据获取（akshare）
│   ├── signal_generator.py # 信号生成（趋势/再平衡）
│   ├── position_sizer.py   # 仓位计算（Kelly/风险平价）
│   ├── backtest_engine.py  # 回测引擎
│   ├── performance.py      # 绩效分析
│   ├── portfolio_utils.py  # 组合管理工具
│   ├── push.py             # 飞书/微信推送
│   └── pipeline.py         # 主流程编排
├── data/                   # SQLite 数据库
├── logs/                   # 运行日志
└── cron/
    └── daily_push.sh       # 每日信号推送
```

## 配置说明

### 四大核心资产
| 资产 | 代码 | 名称 | ETF 示例 |
|------|------|------|---------|
| A股股票 | 000300.XSHG | 沪深300 | 510310 |
| 国债 | 019547.SH | 国债30 | 511010 |
| 黄金 | 518880.XSHG | 黄金ETF | 518880 |
| 现金 | SHF | 货币基金 | 511850 |

### 信号类型
- `rebalance`: 再平衡信号（季度或偏离>5%触发）
- `trend_follow`: 趋势跟踪信号（均线金叉/死叉）
- `risk_off`: 风险规避信号（市场恐慌时提示）
- `all_clear`: 全天候无风险信号

### 仓位计算模式
- `equal_weight`: 等权25%×4（默认，最简单）
- `kelly`: Kelly公式动态调整（激进）
- `risk_parity`: 风险平价（波动率倒数加权）
- `vol_adj`: 波动率调整（ATR或布林带）

## 使用方法

```bash
# 完整运行（含回测+信号+推送）
python scripts/pipeline.py --mode full

# 仅信号生成（快速）
python scripts/pipeline.py --mode signal

# 回测绩效分析
python scripts/pipeline.py --mode backtest --start 2020-01-01 --end 2026-01-01

# 模拟交易
python scripts/pipeline.py --mode paper

# 查看当前组合状态
python scripts/pipeline.py --mode status
```

## 数据库表

- `portfolio_state`: 当前持仓状态
- `daily_prices`: 每日价格数据
- `signals`: 历史信号记录
- `backtest_results`: 回测结果
- `performance_metrics`: 绩效指标
- `rebalance_log`: 再平衡记录

## 推送机制

cronjob: 每日 09:15 推送前一日信号摘要到飞书
- 飞书: Home channel
- 内容: 当日信号 + 各资产偏离度 + 操作建议

## 设计原则

1. **极简**：不频繁交易，季度再平衡即可
2. **可验证**：每次调仓都有日志记录
3. **可实盘**：兼容主流券商API（富途/老虎/Interactive Brokers）
4. **中国特色**：用A股ETF代替美股，用国债ETF代替美国国债
