# China Permanent Portfolio
**中国版永久投资组合** — Harry Browne 永久组合的A股实践版

## 核心理念

Harry Browne 永久组合：25% 股票 + 25% 长期国债 + 25% 黄金 + 25% 现金。

**中国版适配：**

| 资产 | 代码 | ETF 示例 | 目标权重 |
|------|------|---------|---------|
| 沪深300 | 000300.XSHG | 510310 | 25% |
| 国债30 | 019547.SH | 511010 | 25% |
| 黄金ETF | 518880.XSHG | 518880 | 25% |
| 货币基金 | 511850.XSHG | 511850 | 25% |

## 四大特点

- 🌍 **全天候**：覆盖股/债/金/现金四资产，抗通胀
- ⚖️ **再平衡**：季度调整，恢复25%×4目标权重
- 🤖 **自动化**：每日信号推送，全自动运行
- 📈 **可回测**：完整绩效分析，可验证历史表现

## 快速开始

```bash
cd ~/.hermes/skills/research/china-permanent-portfolio

# 初始化
python scripts/pipeline.py --mode init

# 查看当前状态
python scripts/pipeline.py --mode status

# 生成信号
python scripts/pipeline.py --mode signal

# 回测（2022~2026）
python scripts/pipeline.py --mode backtest --start 2022-01-01 --end 2026-01-01
```

## 项目结构

```
china-permanent-portfolio/
├── SKILL.md               # 技能文档
├── README.md
├── schema.sql             # SQLite 表结构
├── scripts/
│   ├── config.py          # 策略配置
│   ├── data_fetcher.py    # 数据获取（akshare）
│   ├── signal_generator.py # 信号生成
│   ├── position_sizer.py   # 仓位计算
│   ├── backtest_engine.py  # 回测引擎
│   ├── performance.py      # 绩效分析
│   ├── portfolio_utils.py  # 组合管理
│   ├── push.py            # 飞书推送
│   └── pipeline.py         # 主流程
└── data/                  # SQLite 数据库
```

## 数据源

- [akshare](https://akshare.akfamily.xyz/) — 免费、开源、覆盖A股/ETF/期货
- 备用：TuShare（需Token）、手动CSV导入

## 策略模式

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| `equal_weight` | 等权25%×4 | 默认，极简 |
| `kelly` | Kelly公式动态 | 激进 |
| `risk_parity` | 风险平价 | 低波动 |
| `vol_adj` | 波动率调整 | 适应市场 |

## 推送

每日 09:15 自动推送信号摘要到飞书（Home channel）

---

*Inspired by Harry Browne's Permanent Portfolio (1970s)*
