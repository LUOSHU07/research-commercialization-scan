# research-commercialization-scan

将一篇论文（PDF、DOI 或全文）转化为**可追溯的科研成果转化扫描报告**：检索相关专利、在售/在研产品与替代方案，核验性能可比性，梳理价值机制、潜在资助或投资来源和下一步验证方向。

## 核心机制

| 机制 | 说明 |
|---|---|
| 论文技术指纹 | 提取技术问题、关键指标、实验条件、验证环境，数值可回溯到页码/图表 |
| 多通道候选检索 | 原理/功能/应用/替代品/作者-发明人多查询，非仅标题 |
| 检索预算 | 单案例总计 ≤35 次（专利 ≤6、产品/竞品 ≤6、论文与引用 ≤5、公共资金 ≤5、投资机构 ≤5、补漏 ≤8）；遇反爬/需登录页即停；读完论文即建增量文件，边查边写 |
| 领域适配器 | 生物医药/医疗器械、软件/AI、材料/化学、半导体/电子硬件、小分子药物五类，含主骨架宽词与口径核对规则，见 `references/domain-adapters.md` |
| 关系分类 | 直接竞品 / 间接替代 / 在研 / 使能 / 相邻 / 排除 |
| 性能可比性 C0–C3 | C0 不可比、C1 弱比较、C2 可比自报、C3 独立验证；跨条件默认不可比 |
| 证据台账 + 检索日志 | 每条结论带 source_url、来源类型、独立性、置信度、核验状态 |
| 资金三层匹配 | 论文自身资助方(OpenAlex) → 公共/概念验证 → 产业/股权 |
| 成熟度与价值机制 | TRL 区间 + 性能/成本/流程/合规/可及性/新市场，无数据不估值 |

## 运行档位（按可用时间）

未指定时间上限时采用标准档（≤20 分钟）。三档均输出三件套并运行校验，档位只改变检索深度与报告详略，不改变 C0–C3 判据与硬性边界。

| 档位 | 时间预算 | 联网检索上限 | 台账规模（参考） | 交付重点 |
|---|---|---|---|---|
| 快筛档 | ≤10 分钟 | 总计 ≤15 次（专利 ≤4、产品/竞品 ≤3、论文 ≤2、公共资金 ≤2、投资机构 ≤2、补漏 ≤2） | 12–20 条 | 三件套齐全；报告 0–3、7–8 节必填，4–6 节可压缩；判断“是否值得继续” |
| 标准档（默认） | ≤20 分钟 | 总计 ≤35 次（专利 ≤6、产品/竞品 ≤6、论文与引用 ≤5、公共资金 ≤5、投资机构 ≤5、补漏 ≤8） | 25–40 条 | 完整三件套；专利/产品核对摘要或页面；公共资金分列在开窗口与已截止窗口 |
| 深度档 | 60–90 分钟 | 总计 ≤90 次（专利 ≤25、产品/竞品 ≤20、论文与引用 ≤15、公共资金 ≤10、投资机构 ≤10、补漏 ≤10） | 60–100 条 | 关键专利读权利要求/全文与法律状态来源；在售产品读官方页；每个 C1/C2 写条件差异；附人工复核清单 |

## 硬性边界

不写"市面没有该产品"（只写"未检出"）、不估值、不预测投资、不产出专利法律意见、不根据搜索条数推算市场规模、不设置统一"商业价值分"。

## 目录结构

```
.
├── README.md
├── COMPARISON.md              # 与现有技能/产品的对比报告
├── LICENSE                    # 木兰宽松许可证，第2版（MulanPSL-2.0）
├── SKILL.md                   # 主指令（A→H 阶段、检索预算、硬性规则）
├── references/                # 证据规则、数据源、领域适配器、评测与评审量表、资金源
├── assets/                    # 报告模板、证据台账 schema
├── scripts/                   # validate_ledger.py + 回归测试 + eval_retrieval.py + eval_benchmark.py + agreement.py + build_gold.py + udi_index.py + content_review.py
└── benchmark/                 # pilot 种子/检索结果 + 金标准 schema + 标注指南/执行计划 + 内容质量评分表 + 候选论文池 + 示例
```

## 安装

仓库根目录即技能包：把本仓库克隆或复制到 Agent 技能扫描目录下的 `research-commercialization-scan/` 子目录（如 SciMaster/Codex 的 skills 目录）。新会话中即可触发，例如："用 research-commercialization-scan 分析这篇论文的成果转化和竞品情况"。

## 验证（自用初筛）

自用初筛的最小验证闭环不需要专家标注：

- `scripts/validate_ledger.py`：证据台账校验，仅标准库；23 个回归测试（含可选枚举字段 null 拒绝），每次产出必跑。
- `scripts/build_gold.py`：从 Crossref / DataCite / openFDA(510(k)) / NMPA UDI / OpenAlex 免密钥确定性生成**结构化金标准**（独立于技能的网页检索通道）；专利通道走 EPO OPS（需免费 key，设 `EPO_OPS_KEY`/`EPO_OPS_SECRET` 后启用，未设则跳过；无 key 可用 `patent_numbers` 人工补号）。实测：论文自报资助 4/4、中国 UDI 产品 6/6。
- 边界与对抗测试（35 项边界、盲测误配 `HiNa` 从 R=1.00 降到 0.00）：记录见 `COMPARISON.md` 与对比测试报告。

### 使用后 3 分钟自查（推荐每次都做）

1. **抽查 2–3 条 claim 的 `source_url`**：能打开，且页面里确有该句（不是搜索页或聚合页）。
2. **越界检查**：报告不应出现估值、市场规模推算、投资预测、FTO/侵权结论、临床有效性结论。
3. **可比性检查**：C1/C2 是否写明条件差异（材料 / 模型 / 剂量 / 人群 / 测试标准）。
4. **专利盲区**：报告写「未检出」时，自己到 CNIPA 或 Espacenet 手检一次主关键词，或注册免费 EPO OPS key 用 `patent_terms`。
5. **数值回对**：论文的关键指标与报告引用的数值逐项核对，防止错位或放大。

## 进阶：对外证明用评测基础设施（可选）

以下仅在需要对外声称指标（论文、基金申报、评估报告）时使用；自用初筛不需要：

- `scripts/eval_retrieval.py`：检索 Recall 评测；pilot 宏 Recall 0.867（n=3，作者定义种子，**非专家金标准**）。
- `scripts/eval_benchmark.py`：按实体类型（专利/产品/竞品/论文资助/资金计划/投资）计算 Precision/Recall/F1（检索侧按去重实体计），并单独报告 `must_find=true` 子集 Recall，直接读技能产出的 `evidence.jsonl`；金标准 schema 与标注纪律见 `benchmark/gold-labels.schema.json`、`benchmark/annotation-guide.md`，字段示例见 `benchmark/gold-example.json`（作者示例，非专家金标准）。
- `scripts/agreement.py`：双标注一致性（实体级 F1＝人类上限）+ 分歧清单，供第三位专家裁定。
- `scripts/content_review.py`：报告内容质量六维双盲评分汇总（0–4 分/维、<18 不合格、任一维 0 分不合格；输出评审间分歧、完全一致率/±1 一致率与二次加权 κ）；记录格式见 `benchmark/content-review-sheet.md`。
- 内容质量评审量表：`references/evaluation.md`（六维 0–4 分，专家双盲评分）。
- 候选论文种子池：`benchmark/candidate-pool.json`（9 篇、跨 5 领域，降低 30–50 篇专家基准的选篇成本）。
- 专家金标准标注计划与模板：`benchmark/annotation-plan.md`、`benchmark/annotation-guide.md`、`benchmark/gold-blank.json`。

> 说明：本技能定位为研究者**自用初筛**——验证基线是结构化金标准（`build_gold.py`）+ 边界/盲测 + 报告内限制声明，不需要专家双标注基准。30–50 篇专家标注基准仅在对外声称指标（论文、申报、评估报告）时才需按 `benchmark/annotation-plan.md` 建立；当前 Recall pilot 为 n=3、作者定义种子；`eval_benchmark.py` 为骨架，正式基准需带消歧的实体对齐与独立专家标注。结构化金标准可替代「金标准来自技能输出」的循环，但不替代专家对相关性的判断。

## 许可证

Copyright (c) 2026 LUOSHU07

本项目采用**木兰宽松许可证，第2版（MulanPSL-2.0）**授权。许可证全文见 [LICENSE](LICENSE)，亦可从 http://license.coscl.org.cn/MulanPSL2 获取。使用、复制、修改与分发须遵守该许可证条款。

```
Copyright (c) 2026 LUOSHU07
research-commercialization-scan is licensed under Mulan PSL v2.
You can use this software according to the terms and conditions of the MulanPSL v2.
You may obtain a copy of MulanPSL v2 at:
         http://license.coscl.org.cn/MulanPSL2
THIS SOFTWARE IS PROVIDED ON AN "AS IS" BASIS, WITHOUT WARRANTIES OF ANY
KIND, EITHER EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
NON-INFRINGEMENT, MERCHANTABILITY OR FIT FOR A PARTICULAR PURPOSE.
See the Mulan PSL v2 for more details.
```
