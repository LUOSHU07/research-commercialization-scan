# 领域适配器

通用流程之外，按领域补充数据源、术语与可比性规则。首版提供三个适配器（生物医药/器械、软件/人工智能、材料/化学）；其他领域使用通用流程并在报告标注。

## 生物医药 / 医疗器械

数据源补充：NMPA、FDA、EMA、ClinicalTrials.gov、PubMed 及相应注册/审批数据库。

术语扩展：药品通用名/商品名/靶点/适应证；器械通用名/分类目录/预期用途。

关键区分：

- 临床试验（在研）≠ 注册获批 ≠ 在售，三者分别记录；
- 适应证、剂型、给药途径、人群不同即不可比；
- 疗效指标（如 OS/PFS/ORR、灵敏度/特异度）须核对终点定义、随访期和对照组；
- 安全性与有效性分开记录，不合并成单一“效果”结论；
- 涉及临床有效性或安全性结论时停止并转交专业人士。

## 软件 / 人工智能

数据源补充：公开基准（注明版本与条件）、开源仓库、模型卡/论文、评测榜单、云厂商与开发者平台。

术语扩展：任务类型、输入/输出模式、部署方式（API/本地/边缘）、数据与算力依赖。

关键区分：

- 基准分数只在相同数据集、相同划分、相同评测协议下可比；
- 训练数据泄漏、参数规模、推理成本、时延、许可证须分别记录；
- 开源可用性 ≠ 可商用；许可证单独核验；
- 演示/原型 ≠ 生产可用。

## 材料 / 化学

数据源补充：专利数据库（中国专利、EPO OPS、Google Patents）、供应商产品目录（Sigma-Aldrich、Merck、TCI 等）、材料数据库（Materials Project、AFLOW、NOMAD）、化学品登记名录（CAS、ECHA、TSCA，仅作登记线索）。

主骨架宽词检索（五通道都要覆盖上位词与同义写法，不能只搜论文里的具体配方名或代号）：

- 材料类别：polymer / composite / alloy / ceramic / catalyst / perovskite / MOF / nanomaterial / coating / membrane / hydrogel / electrolyte / electrode；高分子 / 复合材料 / 合金 / 陶瓷 / 催化剂 / 钙钛矿 / 膜材料 / 水凝胶 / 电解液
- 功能属性：adsorption / separation / catalysis / energy storage / thermal management / barrier / degradation；吸附 / 分离 / 催化 / 储能 / 热管理 / 阻隔 / 降解
- 工艺路线：synthesis route / scalable synthesis / solution processing / electrospinning / 3D printing；合成路线 / 放大合成 / 溶液法 / 静电纺丝 / 增材制造
- 性能指标：capacity / selectivity / conversion / efficiency / durability / cost per kg；容量 / 选择性 / 转化率 / 效率 / 稳定性 / 单位成本

关键区分：

- 论文代号或简称（如 "P-1"、"MOF-5"）须先回溯到化学组成/结构，再用组成词重检；
- 实验室克级合成 ≠ 吨级工艺可得，须记录放大路线与原料可得性；
- 配方、纯度、粒径/分子量、测试条件不同即不可比，按 C0–C3 判定；
- 涉及安全、毒理或法规结论时停止并转交专业人士。
