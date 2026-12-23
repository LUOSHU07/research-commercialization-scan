# research-commercialization-scan

将一篇论文（PDF、DOI 或全文）转化为**可追溯的科研成果转化扫描报告**：检索相关专利、在售/在研产品与替代方案，核验性能可比性，梳理价值机制、潜在资助或投资来源和下一步验证方向。

## 核心机制

| 机制 | 说明 |
|---|---|
| 论文技术指纹 | 提取技术问题、关键指标、实验条件、验证环境，数值可回溯到页码/图表 |
| 多通道候选检索 | 原理/功能/应用/替代品/作者-发明人多查询，非仅标题 |
| 检索预算 | 单案例总计 ≤35 次（专利 ≤6、产品/竞品 ≤6、论文与引用 ≤5、公共资金 ≤5、投资机构 ≤5、补漏 ≤8）；遇反爬/需登录页即停；读完论文即建增量文件，边查边写 |
| 材料/化学宽词 | 主骨架宽词表（材料类别/功能/工艺/指标）见 `references/domain-adapters.md` |
| 关系分类 | 直接竞品 / 间接替代 / 在研 / 使能 / 相邻 / 排除 |
| 性能可比性 C0–C3 | C0 不可比、C1 弱比较、C2 可比自报、C3 独立验证；跨条件默认不可比 |
| 证据台账 + 检索日志 | 每条结论带 source_url、来源类型、独立性、置信度、核验状态 |
| 资金三层匹配 | 论文自身资助方(OpenAlex) → 公共/概念验证 → 产业/股权 |
| 成熟度与价值机制 | TRL 区间 + 性能/成本/流程/合规/可及性/新市场，无数据不估值 |

## 硬性边界

不写"市面没有该产品"（只写"未检出"）、不估值、不预测投资、不产出专利法律意见、不根据搜索条数推算市场规模、不设置统一"商业价值分"。

## 目录结构

```
.
├── README.md
├── COMPARISON.md              # 与现有技能/产品的对比报告
├── LICENSE                    # 木兰宽松许可证，第2版（MulanPSL-2.0）
├── SKILL.md                   # 主指令（A→H 阶段、检索预算、硬性规则）
├── references/                # 证据规则、数据源、领域适配器、评测、资金源
├── assets/                    # 报告模板、证据台账 schema
├── scripts/                   # validate_ledger.py + 回归测试 + eval_retrieval.py
└── benchmark/                 # pilot 种子集与检索结果
```

## 安装

仓库根目录即技能包：把本仓库克隆或复制到 Agent 技能扫描目录下的 `research-commercialization-scan/` 子目录（如 SciMaster/Codex 的 skills 目录）。新会话中即可触发，例如："用 research-commercialization-scan 分析这篇论文的成果转化和竞品情况"。

## 验证

- `scripts/validate_ledger.py`：证据台账校验，仅标准库；23 个回归测试。
- `scripts/eval_retrieval.py`：检索 Recall 评测；pilot 宏 Recall 0.867（n=3）。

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
