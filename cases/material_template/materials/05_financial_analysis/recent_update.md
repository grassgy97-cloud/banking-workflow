## 近况更新｜Recent Update Materials（NotebookLM · YoY可计算版）

请基于申请人最近一期季报/半年报披露（含附注与MD&A），抽取“截至报告期末”的关键指标与表格数据。
本文件用于后续程序自动计算YoY与筛选前三大科目，请严格遵守表结构要求。

### 必须遵守的规则
- 所有表格必须以 `TABLE_ID:` 开头，且 TABLE_ID 必须顶格
- 每个 TABLE_ID 后加入'\N'空行，空行后输出标准 Markdown pipe table，且表格行必须连续（每行以“|”开头）
- 不得自行计算YoY、占比、差额；只填披露的原始数值
- “近况”取最新一期YTD时点：例如Q3为截至 9/30 的时点值（不是单三季度流量）
- BS 对比口径：
  - 当期：报告期末（例如 2025-09-30）
  - 上期：上年同一时点（例如 2024-09-30）
  - 若找不到上年同一时点，请退而求其次用上年末（例如 2024-12-31），并在【文字附注说明】中明确说明
- PL 对比口径（必须YTD同口径）：
  - 当期：YTD（例如 2025-01-01~2025-09-30）
  - 上期：上年同期YTD（例如 2024-01-01~2024-09-30）
- 表头规则（用于 add_yoy.py 自动加YoY，必须遵守）：
  - 每张数据表必须至少包含两列数值列，列名必须以日期括号结尾：`(YYYY-MM-DD)`
  - 允许写成 `Amount (YYYY-MM-DD)` / `Value (YYYY-MM-DD)` / `Current (YYYY-MM-DD)` / `Prior (YYYY-MM-DD)`，但必须满足括号日期格式
  - Currency 列保留披露单位（如 EURm），无需在此处换算

---

## 一、合并资产负债表（用于自动计算资产/负债YoY与筛选前三大科目）

TABLE_ID: BS_MAIN_CONSOLIDATED
| Item (as disclosed) | Amount (YYYY-MM-DD) | Amount (YYYY-MM-DD) | Share (YYYY-MM-DD) | Share (YYYY-MM-DD) | Currency | Source |
|---|---:|---:|---:|---:|---|---|
| Total assets |  |  |  |  |  |  |
| Total liabilities |  |  |  |  |  |  |
| Total equity |  |  |  |  |  |  |
| (Add ALL major BS lines as disclosed, keep original order) |  |  |  |  |  |  |

要求：
- 两个日期请替换为“当期报告期末”与“上年同一时点”（例如 2025-09-30 与 2024-09-30）
- Share列如披露了占比则填写；未披露可留空（但Total行的Share可空）
- 必须尽量完整保留合并BS主要科目（便于后续自动筛选前三大科目）

---

## 二、利润表（YTD口径，同一披露口径的当期 vs 上年同期）

TABLE_ID: PL_YTD_CONSOLIDATED
| Item (as disclosed) | Amount (YYYY-MM-DD) | Amount (YYYY-MM-DD) | Currency | Source |
|---|---:|---:|---|---|
| Operating income / Net banking income / Total income (as disclosed) |  |  |  |  |
| Net interest income (if disclosed as a subtotal) |  |  |  |  |
| Net fee & commission income (if disclosed as a subtotal) |  |  |  |  |
| Trading income / Net trading result (if disclosed) |  |  |  |  |
| Operating expenses (total) |  |  |  |  |
| Cost of risk / Impairment losses (as disclosed) |  |  |  |  |
| Profit before tax |  |  |  |  |
| Net profit (Group share / attributable) |  |  |  |  |

要求：
- 两个日期请替换为“当期报告期末”与“上年同一时点”（例如 2025-09-30 与 2024-09-30）
- 该表必须是YTD累计口径（1月至报告期末），不是单季/单季度差额
- 行项目名称必须使用原披露名称（可在括号里标注等效概念，但不要改写原名）

---

## 三、资产质量（最新披露口径）

TABLE_ID: ASSET_QUALITY
| Metric (as disclosed) | Value (YYYY-MM-DD) | Value (YYYY-MM-DD) | Unit | Source |
|---|---:|---:|---|---|
| NPL ratio / Net NPL ratio (as disclosed) |  |  | % |  |
| (Other disclosed asset quality indicators if any) |  |  |  |  |

要求：
- 两个日期同上（报告期末 vs 上年同一时点）

---

## 四、资本与流动性（用于近况结论）

TABLE_ID: CAPITAL_LIQUIDITY
| Metric (as disclosed) | Value (YYYY-MM-DD) | Value (YYYY-MM-DD) | Unit | Source |
|---|---:|---:|---|---|
| LCR |  |  | % |  |
| CET1 ratio |  |  | % |  |
| Total capital ratio |  |  | % |  |

要求：
- 两个日期同上（报告期末 vs 上年同一时点）

---

## 五、文字附注说明（仅文字，不得表格）

### 【文字附注说明】
请摘录与上述表格直接相关的解释性披露文字（可按要点分段），包括但不限于：
- 近况数据口径声明（如季报披露不完整、仅按披露口径分析）
- 资产扩表/缩表的主要驱动（如披露）
- 净银行收入/净利润变动的主要原因（YTD口径）
- 资本与流动性指标变化原因（如披露）
- 若无法获得“上年同一时点”对比数据，说明你采用了哪个替代日期及原因（仅按披露说明，不推断）

