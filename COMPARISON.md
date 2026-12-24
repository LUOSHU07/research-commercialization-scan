# 科研成果转化扫描 Skill — 与现有技能 / 产品对比报告

- 对象：`research-commercialization-scan`
- 日期：2026-12-06
- 状态：已安装、fresh-turn 发现通过（Ready）；本报告为发布配套材料

## 1. 结论摘要

本 Skill 的差异化不在"又一个大模型报告生成器"，而在**三个纪律**：论文全文优先、C0–C3 可比性强制分级、证据台账 + 检索日志强制追溯。这些能力在现有技能与商业产品中均无等价物。

但它的边界同样明确：**不做估值、不预测投资、不深挖专利权属**——这些正是商业价值密度最高的环节，也是它与 PatSnap / 科易网等工具差距最大、且无法靠提示词补齐的地方。

## 2. 与现有技能对比

| 技能 | 职责 | 与本 Skill 重叠度 |
|---|---|---|
| academic-writing | 论文/基金/综述写作 | 无（写作 vs 转化扫描） |
| paper-review | 审稿、评估创新性/方法/证据 | 低（审稿质量 vs 商业化机会） |
| thesis-proposal | 开题/研究计划 | 无 |
| mrna-design-skill-library | mRNA 设计 | 无 |
| virtual-cell-meta-skill | 虚拟细胞多模型编排 | 无 |
| lit-bilingual-translation | 论文中英对照翻译 | 无 |
| iterative-refinement | 闭环打磨与验证 | 无（通用方法，可作本 Skill 的构建过程） |

结论：现有技能库中**无同类**。"论文 → 市场/竞品/资金扫描"是空白；最接近的 paper-review 只评论文质量，不映射到产品与投资。

## 3. 与现有产品对比

| 维度 | 本 Skill | Novoscan Bizscan | 智者大模型 | 科易网 | PatSnap | Commercify |
|---|---|---|---|---|---|---|
| 输入 | **论文全文/DOI/摘要** | 商业想法 | 关键词/成果登记 | 成果/专利 | 专利检索式 | 成果组合 |
| 竞品筛查 | 论文+专利+产品+商标(设计) | 竞品拆解(搜索) | 供需匹配 | 专利快筛 | 专利相似/竞争 | 市场情报 |
| 性能可比性 | **C0–C3 强制分级** | 无分级、打分 | 五维评分 | 无 | 无 | 无 |
| 价值来源 | 分类+证据 | BII 指数 | 五维价值 | 专利价值度 | 专利价值 | 估值模型 |
| 投资来源 | 分层候选+证据 | VC 评级 | 合作方推荐 | 无 | 无 | 无 |
| 未来方向 | 缺口→验证 | 战略建议 | 场景预测 | Fisher-Pry 成熟度 | 技术趋势 | 组合策略 |
| 证据追溯 | **强制台账+检索日志** | 部分 | 弱 | 弱 | 强(专利) | 中 |
| 诚实不确定性 | **强制(未检出/不可比)** | 评级置信度 | 自报 70% | 弱 | 中 | 中 |
| 本地/无密钥 | **可** | 云端 | 云端 | 云端 | 云端 | 云/框架 |
| 估值/投资预测 | **明确不做** | 评分评级 | 无 | 专利价值度 | 估值 | 估值 |

来源：[Novoscan](https://novoscan.cn/docs) · [智者大模型](https://www.yuhang.gov.cn/art/2025/2/21/art_1532122_59131947.html) · [科易网](https://m.1633.com/article/564349.html) · [Commercify](https://commercify.com/blog/5-ai-powered-strategies-for-successful-tech-transfer)

## 4. 差异化与弱项

### 4.1 差异化（有证据支持）

1. **论文全文优先**：从实验设计、性能指标、验证环境出发，而非从一句创意或专利摘要出发。
2. **C0–C3 可比性纪律**：实测中，论文"电池效率 29.11%" vs Oxford PV"组件效率 26.9%"被正确判为 C0 不可比，防止把不同口径指标写成"优于"。这是防止伪结论的核心。
3. **证据台账 + 检索日志**：每条结论带 source_url、来源类型、独立性、置信度、核验状态；对应 2026 年国内调研指出的"算法推演缺少透明依据"痛点。[数智工具调研](https://news.qq.com/rain/a/20261128A04Y8600)
4. **资金源三层提取**：论文自身资助方（OpenAlex funders/awards）→ 公共/概念验证 → 产业/股权；实测用 OpenAlex 提取到 NRF/MSIT/KIST 及资助号。
5. **本地可运行、无密钥**：校验脚本仅用 Python 标准库。
6. **独立评测基础设施**：金标准 schema + 实体级 P/R/F1（`eval_benchmark.py`）+ 双标注一致性（`agreement.py`）+ 结构化金标准生成（`build_gold.py`，Crossref/openFDA/OpenAlex），拆解「金标准来自技能自身输出」的循环；多数同类工具只有自评或没有基准。

### 4.2 弱项（如实）

1. **无专利数据库深覆盖**：无 FTO/权属结论，与 PatSnap/科易网差距明显。
2. **无估值、无投资预测**：主动放弃高价值环节。
3. **无真实产品库**：依赖公开搜索信号。
4. **单通道召回有短板**：pilot（n=3）单网页通道宏召回 0.867，CRISPR 案例单查询仅 0.6（漏 Verve/Editas）；多查询流程补回后升到 1.0——说明召回由检索通道决定，不由大模型决定。

## 5. 实测证据

- 端到端跑通多篇真实论文（钙钛矿叠层、CRISPR 碱基编辑递送、SMCC 创面水凝胶、普鲁士蓝钠电、GaN HEMT、MXene），三产物（report/evidence/search-log）+ 校验器 exit 0。
- 自动化测试：静态完整性、能力矩阵、评测脚本边界 35 项（eval_retrieval/eval_benchmark/agreement/build_gold/udi_index/content_review）、确定性、四案例合规、发布一致性；全量 0 失败。
- 评分与一致性：`agreement.py`（双标注实体级 F1）与 `content_review.py`（六维双盲评分 + 二次加权 κ）使「人类上限」与「内容质量」都可量化。
- `validate_ledger.py` 23 个回归测试（缺字段/枚举/重复 claim/空文件/坏 JSON/BOM/编码等）。
- 实体级评测 `eval_benchmark.py`：六类实体 P/R/F1、检索侧按去重实体计 Precision、宏平均仅计已标注类型；`funding` 拆分为论文资助/资金计划/投资三类。
- 独立结构化金标准 `build_gold.py`（Crossref/DataCite 资助、openFDA 美国器械、NMPA UDI 中国器械、OpenAlex）：SMCC 案例论文资助通道 Recall 1.0（4/4，与 Crossref 逐条吻合）；产品通道中国 6/6、美国 1/8（定域错配），照出市场区域与定域口径差异。
- 口径对比实测（同一台账）：funding P 0.17→1.00（类型拆分）、多词定域使 product precision 0.25→0.50、`HiNa`/`made in China` 误配归零。
- 双标注一致性 `agreement.py`（实体级 F1＝人类上限）+ 独立专家标注执行计划（见 `benchmark/annotation-plan.md`）。
- 基准 pilot 宏 Recall 0.867（n=3，作者定义种子，非专家金标准）；30–50 篇专家金标准仅在对外声称指标时需要（技能定位为自用初筛，不阻塞使用）。

## 6. 边界与免责

本 Skill 是**决策支持初筛工具**，不是商业决策产品。它不提供：专利法律意见（FTO/可专利性/侵权）、货币估值、投资推荐或成功率预测、临床有效性/安全性结论。"未检出"仅指在列明数据源与检索式覆盖下未检出，不等于"市面没有"。
