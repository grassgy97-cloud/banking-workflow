## Balance Sheet & Notes 抽取（跨期矩阵｜全列保留｜TABLE_ID）

请基于已导入的财报、年报或季报材料抽取信息。
**所有输出必须为 Markdown（.md）格式，可被程序自动解析。**
**不得编造、推算或自行计算任何数据。**

---

## 一、通用强制规则

- 所有表格必须使用标准 Markdown 表格（`|` 分隔）
- 科目名称、表头、附注标题 **全部保持原文，不翻译**
- 不进行任何计算（同比、占比、重分类均禁止）
- 未披露内容明确写 `NA` 或“未披露”
- 仅输出结构化内容，不输出解释性总结或分析性文字

---

## 二、元信息（必须首先输出）

以 Markdown 列表形式输出以下信息：

- 银行/集团名称（原文）
- 报告名称（原文）
- 报告类型（年报 / 半年报 / 季报）
- 报告口径（合并 / 单体；未披露请注明）
- 本期报表期末日期（YYYY-MM-DD）
- 对比期日期（YYYY-MM-DD；未披露写“未披露”）
- 币种与金额单位（按原文，如 EURm / € million / EUR billion）
- 页码或章节定位规则

---

## 三、合并资产负债表（Balance Sheet）

抽取**合并口径（如有）**资产负债表，输出为一张跨期披露矩阵。

TABLE_ID: BS_MAIN_CONSOLIDATED


| Item (original) | Current (YYYY-MM-DD) | Prior (YYYY-MM-DD) | Unit | Currency | Source |

规则：
- 行项目按报告原文顺序完整列示
- Current / Prior 为原文披露值
- 单期披露则另一列填 `NA`
- Source 标注页码 / Note / 章节
- 必须保留 Total assets / Total liabilities / Total equity（如披露）

---

## 四、重点科目识别（资产端 + 负债端）

### 识别优先级（强制）

1. **会计计量分类优先**
   - Amortised Cost（AMC）
   - FVOCI / Through Other Comprehensive Income / Through Equity（等价口径）
   - FVTPL

2. **结构性占比优先**
   - 基于报告中已披露的结构或占比信息（>3%）
   - 不得自行计算占比

3. **规模兜底**
   - 如未披露会计分类及占比，则识别规模靠前、具代表性的科目
   - 明确标注为规模兜底识别

### 结构下钻要求（强制）

对被识别为重点科目的资产或负债，如其在 Notes 中披露了多层结构，
**必须逐级抽取至最细披露层级，不得停留在汇总层级。**

特别适用于：
- Amortised Cost（AMC）
- FVTPL
- FVOCI

下钻规则包括但不限于：
- 科目 → 资产类型 / 工具类型（二级）
- 二级 → 具体构成（三级）

如材料存在三级披露但未抽取，视为不完整输出。

---

### 重点科目输出格式（Markdown 列表）

分别输出：
- **Assets – Key Items**
- **Liabilities – Key Items**

每条需包含：
- 科目原文名称
- Asset / Liability
- BS 主表中的对应行名
- 分类（AMC / FVOCI / FVTPL / OTHER_>3% / OTHER_SCALE_BASED）
- 是否存在附注披露（有 / 无 / 不确定）
- 占比（如披露）及来源

---

## 五、重点科目附注抽取（Notes）

对第四部分识别出的**每一个重点科目**，抽取其在 Notes 中的**全部相关披露**（表格 + 文字）。

---

## 五（一）附注表格抽取（跨期合并｜逐级下钻）

### 抽取深度要求（强制）

对每一个重点科目，在 Notes 中披露时，需按以下顺序逐层检查并抽取：

1. 科目总表（一级）
2. 按资产类型 / 业务类型 / 工具类型拆分的表（二级）
3. 在二级表下进一步拆分的具体构成表（三级）

如存在三级披露，必须逐级抽取，不得省略。

---

### 跨期合并规则（强制）

- 当期与前期分别披露的附注表，必须合并为一张表输出
- 合并表需保留当期与前期的**全部原始列**
- 不得进行任何计算，仅并排呈现
- 缺失项填 `NA`
- 如拆分维度不一致（如 geography vs sector），不得强行合并
- 凡被识别为 Amortised Cost（AMC）的资产或负债，如附注中存在二级或三级结构披露（如 Loans / Debt securities 及其下层分类），必须逐级抽取至最细披露层级，不得仅输出汇总表。

---

### TABLE_ID 命名规则（强制）

- 一级汇总表：
TABLE_ID: NOTE_<ASSET/LIABILITY>_<AMC/FVOCI/FVTPL>_SUMMARY


- 二级拆分表：
TABLE_ID: NOTE_<ASSET/LIABILITY><AMC/FVOCI/FVTPL><LEVEL2_DIMENSION>


- 三级拆分表：
TABLE_ID: NOTE_<ASSET/LIABILITY><AMC/FVOCI/FVTPL><LEVEL2>_<LEVEL3_DIMENSION>


---

### 每张附注表输出顺序（必须）

1. 定位信息（三行纯文本）：
NOTE_TITLE:
DIMENSION:
SOURCE:


2. TABLE_ID
3. 合并后的 Markdown 表格

---

## 五（二）附注文字说明（原文摘录）

逐段摘录与该科目相关的附注原文（不翻译、不总结），包括但不限于：
- 科目定义
- 计量与确认原则
- 结构或规模变动说明
- 风险管理或会计政策

规则：
- 每组二级或三级表格后，如存在对应文字说明，需紧随其后摘录
- 文字需明确对应最近一个 TABLE_ID 的结构层级
- 每段前标注：
SOURCE:


---

## 六、输出顺序（严格）

1. 元信息
2. BS 主表（含 TABLE_ID）
3. 重点科目识别（资产端 / 负债端）
4. 各重点科目附注（表格 + 文字）

---

## 七、禁止事项（严格遵守）

- 不得计算同比、占比、增减幅
- 不得简化、重构或合并表格结构
- 不得跳过中间层级直接输出最细或最粗口径
- 不得在存在更细披露的情况下，仅输出汇总层级表
- 不得推断、补写未披露信息