盈利能力分析｜Profitability Materials

（NotebookLM · 表结构强制版 · 精简稳定版）


请基于年报、合并利润表（P&L）、财报附注、分部信息披露及管理层讨论（MD&A），
严格按照以下 TABLE_ID 结构输出内容。



⚠️ 通用强制规则（必须遵守）

一、TABLE_ID 与表格格式


所有表格类信息 必须以 TABLE_ID: 开头，且 TABLE_ID 必须顶格

每一个 TABLE_ID 后 必须先空一行，然后紧跟一个标准 Markdown 表格（pipe table）

表格各行必须连续，每一行以 | 开头

不得省略 TABLE_ID，不得用自然段替代表格

不得在表格中夹杂解释性文字


二、表头规则（用于 add_yoy.py 自动加 YoY，必须遵守）


每一张“数据表”必须包含 两列金额列

两列金额列的列名 必须以日期括号结尾：(YYYY-MM-DD)

当期与上期日期需明确区分，例如：

Amount (2024-12-31)

Amount (2023-12-31)



允许使用 Amount / Value / Current / Prior 等列名，但必须满足“括号日期”格式

若原披露仅给出年度（无具体日期），统一写为：

当期 (2024-12-31)

上期 (2023-12-31)
（仅用于列名，不改变数值口径）



Currency 列可保留原披露单位（如 EURm），无需在此处换算


三、数据抽取原则


不得自行计算同比、占比、差额

当期与上期如分散在不同表格或附注中，请合并到同一张表后输出

项目名称、层级、口径以“原披露”为准，不要求统一标准化

若某项未披露，请明确标注 Not disclosed


四、文字说明规则


所有解释性内容 只能写在文末【文字附注说明】

【文字附注说明】中 不得出现表格



一、合并口径利润表（完整 P&L）

TABLE_ID: PL_CONSOLIDATED


Item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source

（要求：提供合并口径完整利润表；如原表项目较多，可完整保留，不得删减。）



二、关键利润表科目标识（口径映射，不计算）

TABLE_ID: PL_KEY_LINE_MAPPING


Analysis Concept	P&L Line Name (as disclosed)	Source
Operating income concept used in analysis		
Net interest income		
Fee and commission income (net)		
Trading income		
Operating expenses		
Staff expenses		
Other administrative expenses		
Depreciation / amortisation / impairment		
Cost of risk / credit impairment		
Net profit		


三、净利息收入明细（当期 + 上期）

TABLE_ID: NII_BREAKDOWN


Item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source

（要求：如当期与上期分散在不同披露中，请合并后输出。）



四、手续费及佣金收入明细（重点）

TABLE_ID: FEE_COMMISSION_BREAKDOWN


Item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source


五、交易性收入明细（如披露）

TABLE_ID: TRADING_INCOME_BREAKDOWN


Item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source

（如未披露，请保留表头并标注 Not disclosed。）



六、营业费用（三大经典科目）

⚠️ 仅分析以下三类费用，不得扩展：
1）Staff expenses
2）Other administrative expenses
3）Depreciation / amortisation / impairment


TABLE_ID: OPERATING_EXPENSES_CORE


Expense Category	Line Name (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source
Staff expenses					
Other administrative expenses					
Depreciation / amortisation / impairment					

如年报或附注披露了上述三类费用的进一步拆分，请另行输出明细表：


TABLE_ID: OPERATING_EXPENSES_BREAKDOWN


Expense Category	Sub-item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source


七、风险成本 / 信用减值损失

TABLE_ID: COST_OF_RISK


Item (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	P&L Position (as disclosed)	Source


八、分部信息中的“收入类”指标

TABLE_ID: SEGMENT_INCOME


Segment	Income Metric Name (as disclosed)	Amount (2024-12-31)	Amount (2023-12-31)	Currency	Source

（要求：选取各分部中最接近“营收/营业收入/净银行收入”概念的指标。）



九、关键盈利比率（仅抽取，不计算）

TABLE_ID: PROFITABILITY_RATIOS


Ratio (as disclosed)	Value (2024-12-31)	Value (2023-12-31)	Definition (if disclosed)	Source
ROE / ROAE				
Cost-income ratio (CIR)				
ROTE (if disclosed)				


十、文字附注说明（仅文字，不得表格）

【文字附注说明】

请补充与上述表格直接对应的解释性披露文字，包括但不限于：



净息收入变动原因

手续费收入结构与业务模式

交易性收入波动原因（如有）

营业费用变化（人员、行政、折旧摊销）

风险成本变化原因

分部收入变化的业务背景


⚠️ 本节不得出现任何表格，仅允许自然段文字。