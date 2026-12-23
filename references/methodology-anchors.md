# 方法学锚定

本文件把技能的每个设计决策映射到已发表的方法学文献，说明「为什么这么设计」。锚定是**方法学依据**，不等于「技能已被这些文献验证有效」；技能的有效性仍须由专家金标准基准与内容评审单独检验（见 `references/evaluation.md`）。

> 引用来源均为本次检索实际读取的页面；部分奠基性论文以检索结果中出现的完整引文给出。

## 锚定总表

| 技能设计点 | 锚定文献 | 映射关系 |
|---|---|---|
| 性能可比性 C0–C3 分级；跨条件默认不可比 | GRADE 证据确定性分级（Guyatt 等, *BMJ* 2008;336:924–926）；Bucher 间接比较（Bucher 等, *J Clin Epidemiol* 1997;50(6):683–91） | C0/C1 对应「间接/不可比，只列数值不下结论」，与 Bucher 调整间接比较对「无头对头试验不得直接推断优劣」的告诫一致；C2（自报）/C3（独立验证）对应 GRADE 的确定性高低决定结论强度 |
| 成熟度 TRL 区间 | Mankins 1995 TRL 白皮书；Vik 等 2021 平衡就绪度评估（*Technol. Forecast. Soc. Change*, DOI 10.1016/j.techfore.2021.120854） | 用 TRL 1–9 定位实验室验证→量产的距离；BRLa 提醒就绪度须与需求/风险平衡，避免单一数字 |
| 证据台账逐条带 source_url、来源类型、独立性、核验状态 | FAIR 数据原则（Wilkinson 等 2016, *Sci. Data* 3:160018, DOI 10.1038/sdata.2016.18） | 可追溯（provenance）、可复用、每条结论可回到原始来源 |
| 「未检出」而非「市面没有」 | Altman & Bland 1995, *BMJ* 311:485, DOI 10.1136/bmj.311.7003.485 | 「absence of evidence is not evidence of absence」——未检出只陈述检索覆盖，不推断不存在 |
| 多通道查询（原理/功能/应用/替代品/作者-发明人） | 技术情报 proactive scanning / reactive searching（Shehabuddeen & Probert 2004, *IEEE IEMC*, DOI 10.1109/iemc.2004.1407130） | 主动扫描（找替代/潜在威胁）+ 定向检索（找具体竞品）两层，非仅标题匹配 |
| 专利/竞品图谱 | 专利景观与 IP 竞争情报（Pargaonkar 2016, *World Patent Inf.*）；专利分析综述（Mejia 2025, PMC11751822）；WIPO《专利景观报告编制指南》（wipo_pub_946） | 把专利检索、竞争情报、报告编制作为有既定方法的活动，而非自由发挥 |
| Recall/Precision 金标准基准 | LLM 辅助系统综述筛选研究（abstract screening 中位 Recall≈88%、full-text≈96%；诊断准确性研究） | 自动化筛查的效度必须用金标准测 P/R，而不是只看「跑通了」 |
| 成果转化/技术转移评估 | 高校技术转移评估框架（Hong 2023, PMC10721043）；技术就绪度评估 Cloverleaf 模型 | 成果转化扫描是技术转移评估的一个环节，输出需对接机构评估口径 |
| 算法推演透明依据 | 2026 年国内数智工具调研（「算法推演缺少透明依据」痛点） | 台账+检索日志+来源分级针对该痛点 |

## 逐条依据

### 可比性分级（C0–C3）

- **GRADE**（Guyatt GH, Oxman AD, Vist GE 等. GRADE: an emerging consensus on rating quality of evidence and strength of recommendations. *BMJ* 2008;336:924–926）把证据确定性分为高/中/低/极低四级，确定性决定推荐强度——本技能的 C2/C3 沿用「结论强度由证据来源独立性决定」这一思想。该引文经 [PLOS Medicine 视角文章](https://journals.plos.org/plosmedicine/article?id=10.1371/journal.pmed.1000151) 交叉确认。
- **Bucher 间接比较**（Bucher HC, Guyatt GH, Griffith LE, Walter SD. The results of direct and indirect treatment comparisons in meta-analysis of randomized controlled trials. *J Clin Epidemiol* 1997;50(6):683–91）确立：缺乏头对头试验时只能做调整间接比较，且结论强度受限——对应本技能「跨条件比较默认 C0/C1、不得写更优」的硬规则。该文题录与卷期经 [Google Scholar 题录](https://scholar.google.com/scholar_lookup?title=The%20results%20of%20direct%20and%20indirect%20treatment%20comparisons%20in%20meta-analysis%20of%20randomized%20controlled%20trials&author=HC%20Bucher&publication_year=1997&journal=J%20Clin%20Epidemiol&volume=50&pages=683-91) 与 [oipub 题录](https://oipub.com/papers/7414489) 确认。

> 说明：C0–C3 四级本身是本技能的**操作化**，不是已发表的既定标准；其思想来源是上述 GRADE/间接比较文献。

### 成熟度（TRL）

- Mankins JC. *Technology Readiness Levels: A White Paper*. NASA Office of Space Access and Technology, 1995（题名经 SciSpace 转引确认）。
- [Vik J 等. Balanced readiness level assessment (BRLa). *Technol. Forecast. Soc. Change* 2021;169:120854](https://www.sciencedirect.com/science/article/pii/S0040162521002869)（DOI 10.1016/j.techfore.2021.120854）——综述 TRL 源流（Mankins 1995/2009、Sadin 1989）并指出就绪度须与需求/风险平衡。

### 证据可追溯

- [Wilkinson MD 等. The FAIR Guiding Principles for scientific data management and stewardship. *Sci. Data* 2016;3:160018](https://www.nature.com/articles/sdata201618)（DOI 10.1038/sdata.2016.18）——Findable/Accessible/Interoperable/Reusable；本技能的证据台账、检索日志与逐条 claim 引用是 FAIR 可追溯性的具体化。

### 「未检出」表述

- [Altman DG, Bland JM. Statistics notes: Absence of evidence is not evidence of absence. *BMJ* 1995;311:485](https://www.bmj.com/content/311/7003/485)（DOI 10.1136/bmj.311.7003.485）——本技能「只写未检出、禁止写市场没有」直接源于此。

### 多通道检索 / 技术情报

- [Shehabuddeen N, Probert D. Excavating the technology landscape: deploying technology intelligence. *IEEE IEMC* 2004](http://ieeexplore.ieee.org/document/1407130/)（DOI 10.1109/iemc.2004.1407130）——proactive scanning（替代/威胁预警）与 reactive searching（定向检索）两形式，对应本技能的多通道查询。

### 专利景观与竞争情报

- [Pargaonkar YR. Leveraging patent landscape analysis and IP competitive intelligence for competitive advantage. *World Patent Inf.* 2016](https://www.sciencedirect.com/science/article/abs/pii/S0172219016000193)。
- [Mejia C. Patent research in academic literature: landscape and trends with a focus on patent analytics. 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC11751822/)。
- [WIPO. Guidelines for Preparing Patent Landscape Reports](https://www.wipo.int/edocs/pubdocs/en/wipo_pub_946.pdf)。

### 自动化筛查的效度（Recall/Precision 基准）

- [Combining large language models enhances screening sensitivity in systematic reviews](https://www.researchgate.net/publication/397155828_Combining_large_language_models_enhances_screening_sensitivity_in_systematic_reviews)（abstract screening 中位 Recall≈88%、full-text≈96%）——说明 LLM 自动化筛查必须用金标准测召回，且单模型召回不稳定，这正是本技能「专家金标准 + P/R/F1」的设计依据。
- [Large language models for abstract screening in systematic- and scoping reviews: a diagnostic test accuracy study](https://www.researchgate.net/publication/384571092_Large_language_models_for_abstract_screening_in_systematic-_and_scoping_reviews_A_diagnostic_test_accuracy_study)（2024）。

### 成果转化/技术转移评估

- [Hong J 等. Evaluation framework for facilitating the technology transfers of universities. 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10721043/)——高校技术转移评估需覆盖技术、市场、团队与机制；本技能输出结构与其对接。
- Cloverleaf Model of Technology Transfer（技术就绪度评估），经 [Academia.edu 题录](https://www.academia.edu/98756447/Development_of_a_Technology_Readiness_Assessment_Measure_The_Cloverleaf_Model_of_Technology_Transfer) 确认。

### 透明性痛点

- [2026 年国内数智工具调研（「算法推演缺少透明依据」）](https://news.qq.com/rain/a/20261128A04Y8600)——本技能的台账/日志/来源分级直接针对该痛点。

## 未锚定的设计（如实）

- **检索预算数字**（单案例 ≤35 次、专利 ≤6 等）与**三档时间**（10/20/60–90 分钟）：工程/成本权衡选择，无文献依据，按实测校准。
- **报告八节结构**、**证据台账字段枚举**：本技能的规范设计，非通用标准。
- **「商业价值分」的禁止**：源于对「未经验证统一评分不可靠」的判断，未直接引用单一文献。
