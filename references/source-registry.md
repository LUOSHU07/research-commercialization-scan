# 数据源登记

按优先级使用。无许可数据时须在 `search-log.md` 写明覆盖下降，不得用模型记忆替代检索。所有 URL 以实际检索到的官方页面为准，失效时降级并记录。

## 论文与引用

- `paper_search`、OpenAlex API（https://help.openalex.org/api/）
- 用途：扩展候选、作者/机构/主题消歧、引用关系；不等于专利数据库。

## 中国专利/商标

- 国家知识产权公共服务平台（https://ggfw.cnipa.gov.cn/ztk）
- 专利检索及分析系统（https://pss-system.cponline.cnipa.gov.cn/）
- 用途：官方检索与权属线索；部分功能需注册；不作为 FTO 结论。

## 国际专利

- EPO Open Patent Services（https://www.epo.org/en/searching-for-patents/data/web-services/ops）：注册后免费用量 4 GB/周（OAuth）；`build_gold.py` 的专利通道读 `EPO_OPS_KEY`/`EPO_OPS_SECRET` 后启用（`patent_terms`）。
- USPTO Open Data Portal（https://data.uspto.gov）：API 需 USPTO.gov 账户 + ID.me 验证 + MFA，供美国申请/授权数据。
- 用途：专利家族、书目与文本补充；按账户与配额运行。本机无 key 时均不可用（PatentsView 旧 API 已退役、Google Patents/Espacenet 网页反爬）。

## 商标市场信号

- WIPO Global Brand Database（https://www.wipo.int/en/web/global-brand-database）
- 用途：商品/服务概念与申请人线索；商标不等于产品已上市。

## 通用产品

- 厂商官网、说明书、监管/认证、采购平台与主流销售平台
- 官网只证明厂商自报状态；销售存在、性能、市场份额须分别取证。

## 生物医药/器械

- **NMPA UDI 本地索引（中国器械在售状态首选，免密钥、权威）**：`scripts/udi_index.py build --out udi.sqlite --packs monthly`（约 10MB / 28 万条，1–2 分钟）建库，再 `query --index udi.sqlite --term 敷料` 返回产品名 + 注册证号（国械注准/国械注进）+ 注册人。全量包 348MB / 661 万条，约需 8GB 磁盘与 30–40 分钟，仅在需要穷尽历史证号时使用（支持缓存续跑：`<out>.cache/` + 分片检查点）。增量包只覆盖近期新增记录，**未命中不等于不在售**，查证「某证号是否在售」须用全量或回退 NMPA 网页。
- NMPA 数据查询（https://www.nmpa.gov.cn/datasearch/search-result.html）
- ClinicalTrials.gov API（https://clinicaltrials.gov/data-api/api）
- 用途：区分临床试验/注册/上市状态，三者不可相互替代；注册证号是「已注册上市」的硬证据，聚合网站转述不作为第一手来源。

## 企业与融资

- 投资机构官网、被投企业公告、监管披露、可选商业数据库
- 新闻仅作辅助；投资事件优先回到投资方或被投方原始公告。

## 美国上市公司

- SEC EDGAR API（https://www.sec.gov/search-filings/edgar-application-programming-interfaces）
- 用途：上市公司提交历史与 XBRL 财务数据；不覆盖全部私营融资。

## 当前资助机会

- 政府、学校、基金会、概念验证中心当期通知
- 必须记录申报窗口、地区、主体资格、截止日期；不维护静态清单。
- 论文自身资助方提取与分层匹配规则见 `funding-sources.md`。

## 评估标准（仅作维度参照）

- GB/T 44731—2024 科技成果评估规范：科学、技术、经济、社会和文化价值、转化推广潜力。
- GB/T 42748—2023 专利评估指引：法律、技术、经济价值。

二者只作维度参照，不机械合成总分，不替代专业资产评估。
