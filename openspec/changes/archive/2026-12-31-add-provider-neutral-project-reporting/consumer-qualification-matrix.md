# 消费者与资格边界

矩阵起始日期：2026-12-12；最新差异见2026-12-30–31小节。AIB held-dispatch source `e4814cd`；Dashboard仍固定 dev12/de8c007。
这是当前消费事实与证据边界，不是第二份执行计划；状态只由 [tasks](tasks.md) 管理。
原 12-07 [核对记录](evidence/fast-convergence-inventory.json)及下方补证按各自时点保留；
当前变更以 [HTTP 资格](evidence/aib-http-admission-amendment.json)、
[project 制品](evidence/aib-soc-project-source.json)和
[session 决策及 source 回执](evidence/aib-soc-session-decision.json)为准。

## 2026-12-31：限定交付的人工接受与范围处置

owner已实际接受e2候选及披露限制作为所选Jira交付的Checkpoint2，并明确将未完成父级义务移入
[独立后续清单](../../../docs/reporting-retained-followups-2026-12-31.md)，不冒称已实现。已授权的集成
方式仅为reporting白名单提交/推送及面向main的PR，不包括自动merge/archive、Finalize或常驻服务。
见[接受记录](evidence/selected-delivery-acceptance-2026-12-31.json)和[交付说明](delivery-acceptance-2026-12-31.md)。
RC4的conditional TIMEOUT、单一live fragment到editor证明缺口及既有延期范围均保留。

## 2026-12-30–31：e2f99df 恢复对账

本节覆盖下方历史候选的“当前”措辞，不改写旧结果。工程候选为
`e2f99df564d48b150d1f8ebb96f56d0ff97b2b4e`，本机部署现已选择同一 e2；dev12 未升级。实际验证已正常结束，未保留常驻服务。
证据根为 `D:/AIGC/jira-fragment-entry-20261218/helper-private-readiness-20261224-01/a5-e2f99df-20261227-01`。
本节只是消费者适用性说明；执行、失败和下一步仍由 `tasks.md` 管理。

| 消费者／保留条款 | 已核对的当前依据 | 当前缺口与限定出口 |
| --- | --- | --- |
| 普通 fragment Run／恢复 → accepted reader／draft | `native-service-entry-01/consumer-evidence-resume-01.json` 核对原 e2 两个 worker selector 的 Job/JUnit：原 key 恢复不重发、大输入分片生成可读草稿；属于原644内的限定证据 | 不是新执行、mounted editor 或真实 provider/model 验收；原644不含 APP09/browser。早期 service-API-only 描述不能继续代表当前生产入口。 |
| Apply／Save／手工编辑／reopen／跨日跨周 continuity | `336d5d6..e2f99df` 实际改变 `report_sources`、`archive_reads`、report rendering 及运行入口依赖；不能仅因 browser test 字节未变复用全部旧结论 | 4个原 mounted selector 已分别完成 e2 适用的实际执行，normal/complete-empty、无 emergency；`mounted-consumer-resume-01/parent-verification-02.json` 绑定原 Job/JUnit/输入。原 SPI 和业务断言未改；不是实模或单个全链路 fragment/editor证明。 |
| Workbench APP09 session／frame／embed | 原 `metrics-workbench-qualification-2026-12-13.json` 是实际浏览器证据；dev12 和25个原断言的历史范围保留 | 原 APP09 selector 已在新绑定 Chrome 上实际通过，原25个断言保留；`mounted-consumer-resume-01/app09-02/parent-verification.json` 核对页面错误0、5个cold assets均200、原服务exit0/非forced。仍不证明新 fragment 操作界面或整个 topic。 |
| 已选 Sample／RCA AppPackage | `consumer-evidence-resume-02.json` 已复核 SDKdev14、Appdev3 三个 immutable wheel 及 installed/browser/正常旅程 packet hashes | 此次只读核对新增测试0、runtime调用0；保留原7个依赖限定正常旅程及原错误态证明，不推广到 Dashboard、AIB HEAD、legacy迁移或所有真实模型。 |
| Query／W5.MIGRATE；M13／EXP-30–31 | `/workbench/` 已选 METRICS_APP；旧 Query 属于不同 `template_runtime` 消费者。Dashboard维持dev12，未选择新的 M13 安装候选 | 保留独立旧消费者/恢复/迁移义务；不是此次两个依赖修复的前置，也没有 owner waiver 或新的迁移/推广许可。不能标为父级已关闭。 |
| W3.SHELL／W4.REMOVE／GATE.DATA | 原条款要求入口切换、旧状态保全与删除负例；现有选择是新空数据根、保留旧 store、不导出 | 当前没有旧数据删除或任意 store 迁移授权；保留为独立未关闭义务，不以新 App 安装或安全修复代替退役。 |
| SYN lifecycle／A5／人工接受 | 2026-12-31：`native-existing-recovery-01/actual-recovery-01/parent-lifecycle-verification.json` 及原 guarded outcome 核实 old-serve-04：匿名401、原 StopFile/drain、内外 Job exit0/normal/complete-empty、无 emergency、原 cleanup errors[]，原 owner 写 safe_transition/epoch2；catalog 不变。poststop 原 schema 检查为5个domain表0、audit_outbox0。old-serve-01/02/03失败全部保留 | 恢复 one-shot 已消耗，不重跑。launcher CLI1 是空 tuple/list 整字典比较的汇总误报，原错误回执保留并单列更正；不是服务失败。M1不计Job1/2。后续真实M2的Job1已正常安装3182文件（253.652s），但Job2 OLD child在exit capture初始化处失败、emergency-empty，整次episode停止而非通过。原guard复核native仍safe2、空工作表/outbox、selector OLD及catalog不变；已安装target保留。owner随后明确批准历史安装provenance＋新只读Job1/生命周期Job2；该新episode已在357.207s内正常完成（168.423s＋188.519s），两Job及内层roles均normal-empty。原guard确认target e2 selector、active_dirty/epoch4、domain/outbox0、catalog不变；target130次HTTP为3×401、127×200，含122静态资源响应。证据见syn-m2-requalification-01/actual-episode-01/parent-normal-episode-verification-01.json。原失败不改标，旧clock不续；SYN不授予REAL或人工credit。后续独立REAL A5已按owner修订完成（见下文），Checkpoint2已按上方披露限制由owner接受。 |

REAL 的完整只读准入现已单独验证：`real-readonly-admission-01/readonly-run-01/parent-verification-01.json`
核对真实 `Ports.admit → target/dependencies → memory probe → native` 及前后检查；owned Job179.612s、
exit0/normal/complete-empty、无 emergency。原配置/catalog/selector 哈希不变，OLD/active_dirty4、
target 不存在，migration-plan0、provider_clients0、5个domain表总行数0、audit_outbox0。
这是已修 schema owner/source-holder 接线的实际只读消费者证明，不是安装、维护、HTTP或未来准入；
没有创建 episode、runtime claim 或新端口。原REAL1/REAL2失败与已消耗claims保留；下一次实际
安装／维护的新限定续行由owner另行批准（`owner-real-same-port-continuation-authorization-02.json`），不是只读PASS授予。随后REAL03已消耗该授权：Job1正常安装3182文件（281.375s，normal/complete-empty），Job2在OLD启动前被拒绝（144.152s，emergency-empty）。原capture确认scope未打开、没有OLD process创建；原guard下停后native/config/catalog/selector哈希不变，仍OLD/active_dirty4、空工作和audit，但target现已存在并保留。证据在`real-a5-episode-03/actual-episode-03/{parent-stopped-verification-01,parent-poststop-verification-01}.json`。整体REAL A5仍未通过；不得重装或将历史安装计入另一个episode。owner在暂停后明确恢复，并另行批准REAL自己的existing-target只读Job1/同episode生命周期Job2修订（`owner-real-existing-target-requalification-authorization-01.json`），不是套用SYN决定。新回执必须明确未在本episode安装，历史安装仅作provenance；新canonical组装、当前源码的focused22/gate4/PUBLIC3/cold1及独立复核已完成；本packet实际安装后只读Job219.396s正常，完整target、plan0、空工作/audit及原config/catalog/selector哈希通过父核（`real-existing-target-requalification-01/readonly-run-01/parent-verification-01.json`）。其自身不提供Job1/2 credit。随后获准的新episode `1e7e41aeb1514b26988411b222ee6abd` 已正常完成：新readonly Job1为227.338s、OLD→target Job2为198.009s，episode起点至最后Job结算426.092s，原600秒不变；两外层Job及两内层role均normal/complete-empty，无emergency。原guard下父核capture、owner exit/drain、source/network事实和当前状态：e2 selector、target profile active_dirty/epoch6、domain/audit0、config/catalog不变；OLD1×401、target3×401+127×200（含原5 pages/APIs及122 static响应），两role的DNS/external attempts均0。最终证明为`real-existing-target-requalification-01/actual-episode-01/parent-normal-episode-verification-01.json`（SHA64732ee05df63548e9e698660f99296e801a71906a647aa76bfbd9ae5839e386）。新episode没有安装/发布，历史安装仅provenance；A5技术范围通过不是人类Checkpoint2或全父级关闭。

这里没有重跑644/242、重建 App 制品或启动真实业务。5个 mounted Job各自绑定2894个source输入和174个runtime文件；Job间只有tasks.md不同，不声称全输入快照完全相同。保留首个APP09缺临时父目录、首个跨周Git init128两次失败；后者由相同GitRunner的长/短路径对照定位，以新的短TEMP/TMP修复夹具，原Git设置/产品/断言不变。
Waitress/natsort 的局部源码测试不替代这些真实 mounted 检查；各层数字不相加为整体 PASS。

### 2026-12-31：父级关闭条款的限定对账

只读对账未发现需为当前 Jira 交付重新实现 Query、HSD 或 SoC 的新缺陷；这不等于父级义务已豁免。
`aib-consumer-qualification.md` 的选定入口矩阵明确将 legacy Query 排除在该次 App-wheel release 外；
`evidence/retained-input-and-open-gates-2026-12-14.json` 仍保留 Shell 入口/host、retirement/data 决策。
因此 Query/W5.MIGRATE、W3.SHELL、W4.REMOVE/GATE.DATA、M13/EXP-30–31 在父级关闭时仍需适用证明
或明确 owner disposition；不因共享 AIB 名称变为当前 REAL A5 的额外实现前置。

已存在的 HT30 选定 Outlook 样本证据（`evidence/current-outlook-qualification-2026-12-17.json`）
与 synthetic human ordinary-start/page/Ctrl+C 接受（`evidence/parent-applicability-2026-12-07.json`）
保持各自范围，不默认重复索取。当前 fragment 入口和5个 mounted 消费者已补证，旧“入口未实现”
或“浏览器未跑”叙述不再代表当前缺口；单一 live fragment→editor 旅程仍不能由分开通过的接缝拼成。

最终 Checkpoint2 应对明确候选及这些证据限制作实际人类接受，并明确 selected-delivery 与全父级关闭
的范围处置。原 RC4 条件接受及 A5 例外不重问、不扩大成 normal business PASS。持续服务、业务
Finalize/数据发布、main 集成与 archive 仍是不同动作；本对账不是这些动作的授权或第二份执行计划。

## 消费矩阵（历史分层身份；当前适用性见上节）

| 消费路径 | 执行引擎与身份 | 已建立的边界 | 尚未建立的资格 |
| --- | --- | --- | --- |
| Dashboard 产品 | `ai_host` 消费 embedded `ai-base-runtime`；manifest 固定 dev12 / `de8c007` | 所列174个安装文件匹配；G1和人工 ordinary serve 各有独立限定证据；`fullAibQualification=false` | 整体真实工作流、长期运行容量和多 App 资格；不消费 HEAD 的 M13 |
| AIB runtime | 已有不可变 dev13；HTTP 修复为 dev14；route-only 为 dev15 | 各自独立源码/制品和消费者证据；本次 sessions 未修改 SDK | 不能把新版本自动推广到 Dashboard 或所有 App；真实存量迁移仍单列 |
| AIB tasks-only SDK | 源码 `c4dd240`，制品整合 `29c7f21`；私有 dev16，显式 `tasks_only=True`，无 agent/Chat | TO91/owner16及保留消费者共173次/165独立key；独立70；180SDK members/5490RECORD/115origins | 不升级现有消费者，不授予 SoC 模型数据使用权限。WAL 检查不认证任意 foreign-salt 内容 |
| AIB held-dispatch 源码 | `e4814cd`，启动前 held、原请求 release、actual availability mode | RG4/4、strict36、最终143次及 finding-only 独立50；admission注册前放行和过期取消容量缺陷已修复 | 无 SDK17 安装资格；保留一次并行正向控制 pre-intent timeout，完整 RCA 未明；不授予 SoC 用途权限 |
| Sample AppPackage | 新 Appdev3 + SDKdev14，独立 chathttp1 lane | installed HTTP/App 检查及限定浏览器错误态；原正常旅程按依赖复用 | 不是所有真实模型、负载或默认 desktop 部署资格 |
| RCA AppPackage | 新 Appdev3 + SDKdev14，独立 chathttp1 lane | 独立 RCA installed HTTP/App 检查及限定浏览器错误态 | 不继承 Sample 业务证明，不等于 legacy RCA 已迁移 |
| Sample/RCA 旧profile | `app-service` / `template_runtime` 自有backend registry | legacy RCA 完整当前输入/最新 review 与 finalize 绑定修复，以及实际 mounted 失败旅程已资格化 | 不证明 legacy Sample 全面就绪；不是新 App 制品或真实用户部署迁移 |
| SoC 旧profile | `app-service` 的 domain pipeline；不是新 task-profile 执行 | 缺独立 checker 时明确 `unverifiable`，五类属性与实际 UI unavailable 表达已有补证 | 独立验证器、真实分析/合规仍缺；extraction confidence 不再算验证事实 |
| SoC 新 App：安装态 | SDKdev15 + SoCdev1，`socprojects1-env` | 不可变 project-only 三路由，installed15 项检查 | 不含 sessions，不原地 patch、不自动升级 |
| SoC 新 App：session 候选 | 源码 `6277399`，制品整合 `d7bea33`；Appdev2 + 原 SDKdev15；全新 `socsessions1-env` | 七个 POST；source6/6、strict28、完整 canonical/resource；installed28及独立28；5505RECORD/115origin；显式 synthetic migration | 不推广至旧消费者；DECLARED snapshot 不证明材料存在，schema 不等于 AI/approval/apply/UI 功能 |
| SoC 新 App：材料候选 | 源码 `46c605e`、制品 `9be753f`；Appdev3 + 原 SDKdev15；全新 `socmaterial1-env` | MAT6/6、strict34/owner13及锁竞态复审；installed47+独立47、5510RECORD/120origin；7/5/21 存储 | 仅本地 trusted producer 合同，不证明真实 producer 或分析输入；旧8环境未升级 |
| SoC 新 App：输入源码 | `57bf0bb`；8/5/25；sealed preview 与原 key 历史读取 | INPUT6/6、71+9及独立71+9；lease覆盖输入COMMIT，capture/input共享配额，精确UTF8与citation绑定 | 没有执行 definition、agent/profile 注册或dispatch；Appdev3仍是current7，暂不为内部preview另造制品 |
| SoC 执行/恢复接入 | held/release 源码 `e4814cd`；App extraction checkpoint 已由 `92de8c4` 冻结、`91cf9e0` 精确修订 | 冻结包含双授权、receiver/intent、恢复与引用边界；36-path working-tree 候选已保全，默认七路由不激活 AI | 候选尚未源码验收：346项跨修订诊断 PASS、298未跑，不是最终strict644；无SDK17/执行App安装资格，不能把freeze当执行授权 |
| Dashboard Query 旧profile | `template_runtime`宿主、application SDK/UI入口 | 有测试入口；fake transport只能证明其局部协议/UI行为 | 不等于Dashboard embedded消费，不证明当前runtime任务持久化、恢复或真实模型链 |

`services/app-service/pyproject.toml`没有声明`ai-base-runtime`依赖；
`app/main.py`接线`AgentRuntimeService`，其使用自己的`AgentBackendRegistry`。
因此不能把四个profile都列为新runtime的已验证消费者。
“未确认安装/资格”不是“没有实现”；声明依赖也不是实际部署证据。

## 本轮候选原则

当前Dashboard证明继续使用已准入的dev12/de8c007，不自动升级共享环境。
资格身份必须同时包含版本、源码SHA、wheel/文件哈希、消费契约与环境。
版本字符串相同不构成制品等价；追HEAD不是验收指标。

M13永久key/compaction仍是长期运行能力的独立开放项，不因本轮优先收敛而删除。
需要该能力的发布必须选择独立不可变候选，完成消费者检查，并单列真实state迁移。
现有私有候选通过过的限定检查，不自动授权推广或实际数据迁移。

旧 SoC 曾以 confidence 阈值生成 `verified`；当前已修复为无独立证据则 `unverifiable`。
真实独立验证仍未实现，不能把诚实的 unavailable 展示计入已验证事实或原生AI能力。
这里不评价AIB之外的SoC仓库，也不推断其他SoC路径都没有实现。

中立后端的演进方向是统一Task/Attempt、事件、产物、权限、审计和恢复契约，
不是强制统一Web宿主、进程或所有领域pipeline。本轮不新建远程服务或多租户架构，
也不以公共exports缩面代替消费契约验证。

## 2026-12-16 最终冻结 manifest 验收

受测候选 `336d5d6`（工程 `8e81589`）的 **56 feature／242 distinct selector 全部 fresh PASS**；
242 个 singleton owned Job 正常退出、complete-empty，无失败、错误、跳过或 emergency cleanup。
`compute_done.py` 为 `56/56 features done`、exit0；原47 feature／189 selector逐项结构未变。
[本次验收摘要](evidence/final-candidate-acceptance-2026-12-16.json)绑定完整原始回执、
2836 source／174 runtime／环境、Git commit/tree/blob及实际受测字节，含执行后独立核验。
使用原 dev12、原300s/5s/10s/30s和native60s，不拼接旧PASS，不把诊断计资格。

历史Git期限/清理失败及未知根因保留，不能称重启修复了根因。外层detached shell退出码未知，
与逐项记录且核实的242个测试Job/compute_done exit0分列。此证明不覆盖整库、RA72/parent39、
真实provider/Outlook/部署/数据迁移或Checkpoint2；独立发布审查和下面的保留消费者对账各有自己的门。

### 2026-12-16 保留消费者的依赖限定处置（FC4.1）

以下不是新增测试计数，也不是“测试文件未变所以全依赖可复用”。当前工程身份均为336d5d6／dev12；
独立只读对账全文为 `D:/AIGC/reporting-convergence-20261212/final-release-planning-01.txt`。
原始14＋1＋1＋5回执的身份列表见 `fc41-retained-receipt-recheck-20261216-01.json`；
新profile子集和修复后mounted fixture由 `final-release-retained-binding-01.json`
（SHA `f65c7b5c05da379a5c306213a81ea5a1a35288e48ce86a1cc2d8e9ff1337adb7`）再次核对。

| 条款／实际producer→consumer | 适用证据与变更处置 | 精确剩余动作／边界 |
| --- | --- | --- |
| PROFILE／APP01–05：profile loader/API/assets→METRICS_APP registration | **旧两profile精确集合证明已被替代**。`w5-i2-handoff-01.json`绑定`w5-i2-strict-final-01`中的当前5个`test_ai_profiles.py`用例；其command/Job/JUnit/log哈希及normal退出已复核，12个相关owner/assets/package/test文件匹配`w5-i2-source-final.json`。仅复用这5项，不把同包其他已变消费者升级为当前证明。 | 新4-profile集合有现存有效证明，无新执行缺口；不声称SDK升级或全部App资格。 |
| W5 native单任务summary：default@4/schema2→原生接受及reopen | `w5-summary-join-verification-01.json`的`TestSummaryRuntimeJoin::test_real_archive_and_installed_runtime_accept_one_summary_without_legacy_wire`保留其primary-only断言。显式recipe/FragmentAnalysisAttempt/schema3分支不被该夹具进入；无supplemental依赖；共享event helper省略expected_head仍在原位置取head，原profile/contract和legacy路径校验保留。 | 不扩为fragment或任意补充依赖证明；新增分支使用本次fresh242。 |
| W6 native authoring：authoring@1/TaskRunPort→Save、颜色修改、Finalize、继承 | `w6-authoring-join-verification-01.json`的`test_installed_runtime_recovers_authoring_and_preserves_native_archive_provenance`使用StaticSourceReader，不创建fragment accepted记录；report assist/draft owner与旧7字段reference含义未变。新recipe/projection分支另有新证明。 | 保留实际原生恢复/出版断言，不宣称fragment到编辑器的新操作旅程。 |
| Mounted Save与continuity：合成source/task SPI→真实mounted editor及原生report archive | 下列4个`test_report_assist_browser.py`原case依赖已修复DraftArchive/StaticSourceReader；采用`fixture-inputs-03.json`（SHA `109f234a3afe7378c8fc6687eb7d65ad32961e6b6d27a47887062da70f07eec7`），而不是修复前consumer-inputs-02。当前fixture字节相同；夹具无accepted fragment，新增purpose/reference分支不被偷偷算入旧断言。 | 已有4case的Apply/Save/手改/跨日断言可限定复用；不证明实模、Outlook或fragment操作界面。 |
| Workbench／APP09：METRICS_APP agent/session/embed→现有host pane | `metrics-workbench-qualification-2026-12-13.json`的`test_real_workbench_preserves_session_frame_and_uses_installed_embed_protocol`保留。test、browser policy、serve/pane/context/host-action/tool owner及174runtime身份未变；真实变更的profile enumeration由上述I2 package5及新installed fragment用例单列覆盖，不忽略间接依赖。 | 当前没有runtime升级，因此不触发APP09的升级重跑；不等于完整W5.MIGRATE或mounted fragment调用。 |
| W4 evidence/index/delta/reopen：legacy validator/capture authority/HTML/source-chain→原14项及重开控制 | `retained-consumer-observations-2026-12-13.json`、`w4-source-chain-reopen-2026-12-13.json`保留原边界。非recipe输入继续走同一@4内容/限额；profile loader迁移由新profile证明覆盖；capture principal/rule和HTML cells不消费fragment records；来源链重建不因analysis-attempt路径扩展而替换。 | 不扩为任意provider、进程/对象丢失恢复或全部W4；这些需要另给目标/观察。 |
| Selected AIB Sample/RCA／Query | 精确不可变App/SDK身份仍依`app-normal-journey-reuse-2026-12-13.json`等原回执；Dashboard维持dev12，clean AIB companion仍91cf9e0，不推广其HEAD或导入36个SoC WIP。 | 旧Query/真实迁移与实际部署仍OPEN；按既有目标/操作权限决策，不重开SoC实现。 |
| HSD、host/deployment、旧state/data-remote、Outlook/live、Checkpoint2 | 原有限HSD权限已耗尽；本轮没有新增调用、迁移、导出、发送或人工接受。具体owner动作仍见tasks外部门表及FC4.4。 | 提供有限HSD范围或metadata合同；选择host/安装/数据根/生命周期owner；逐store给出保留与迁移目的地；指定Outlook空草稿观察；实际接受明确候选。全部仍OPEN，不能以56/56代签。 |

四个保留mounted selector（同一文件 `ui_web/tests/test_report_assist_browser.py`）：
- `TestReportAssistBrowser::test_shouldApplyDailyCandidateThenSaveItsProvenanceThroughMountedEditor`
- `TestReportAssistBrowser::test_shouldKeepManualEditingAvailableWhenAiIsUnavailableInChinese`
- `TestReportAssistContinuityBrowser::test_shouldCarryEditedAiReferenceThroughNextDayAndNewWeek`
- `TestReportAssistContinuityBrowser::test_shouldRetainHumanReplacementOfAiAcrossThreeDaysWithRealGit`

对账的出口是每个所选条款有适用证明或一个明确动作，不是把外部OPEN条款标为完成。
未发现必须追加的产品实现或执行selector；独立发布审查仍是单独条件。

## 2026-12-13 历史候选冻结验收

Dashboard候选`4376a3f`维持dev12/de8c007。在同一冻结输入上实际运行原manifest的
189个不同selector：SUMMARY21、LISTS31、INPUT-E/G41、IMPORT-F33、ATTACH-H41、PROTECTION-P22，
全部strict通过；189个owned Job均正常退出、complete-empty、无emergency cleanup。
`compute_done.py`读取这些原始JUnit返回`47/47 features done`、exit0；完整命令、每个JUnit/Job
哈希与2774source/174runtime绑定见[当前验收回执](evidence/final-candidate-acceptance-2026-12-13.json)。
没有混入旧候选结果；原H32失败保留。修复只区分合法超配额与损坏元数据，未放宽读前约束。

此结果不覆盖整库测试、全部RA72/parent39、独立发布执行复审、真实provider/model、Outlook、
真实迁移或人工Checkpoint2。下面的8/47及先前计数只属于各自12-12包，不是当前manifest状态。
较高层消费者及保留义务仍按实际依赖、原始断言与明确处置判断，不能仅用上述计数关闭。

### 保留要求处置（不代表父级验收）

| 条款／消费者 | 当前证据与剩余边界 |
| --- | --- |
| W4.INDEX/DELTA/R | 当前`ArchiveReads`从固定Git head的manifest重建来源链并核验连续性，而不是计划早期的三个storage/index文件。五个既有控制覆盖原字节、A/B/C分页、accepted累计delta及断链/不完整/超限。随后新增[服务重开证明](evidence/w4-source-chain-reopen-2026-12-13.json)：新服务/仓库实例重建三代来源链与catalog，HEAD/可达历史/tree/manifest字节不变；新旧两个检查通过。不是进程重启、删除Git/原始对象后的恢复或完整W4验收。 |
| W4.EVIDENCE/W5.ACCEPT/W6证据展示 | [本轮实际观察](evidence/retained-consumer-observations-2026-12-13.json)中的14项既有检查覆盖reference成员、owner/quote/虚假确认拒绝、snapshot/profile/hash归属、真实归档principal/rule/原文完整性，以及HTML精确ID/pointer/hash/value单元格。不是任意provider或Outlook验收。 |
| W5.APP及W5/W6真实本地接线 | 历史同一回执绑定profile/package5项和两个分离的host singleton：installed dev12＋真实归档＋loopback scripted模型完成单次摘要接受；authoring已入场响应丢失后原intent恢复、Save/人工颜色修改、Finalize和次日来源继承通过。四Job共21个不同case正常排空，但旧两profile精确集合不能作为当前注册证明；当前改用上方I2五项profile子集，native两项按已写出的分支/fixture依据复用。实际usage审计、真实模型/来源及完整W5/W6仍分开。 |
| W5.INPUT／APP02、APP09准入 | 现有操作入口仍使用64 evidence／65,536字节的单任务summary路径。I1 `303a5cf`、I2 `a03fd24` 已发布显式 `summary_fragments_v1` 的 **service-API-only** 实现与限定资格：1MiB逻辑输入、至多16 fragment＋1 merge、每任务65,536字节、双profile授权及重开读取；见[第6节](application-integration.md)和[I1资格摘要](evidence/w5-fragment-i1-qualification-2026-12-15.json)。现有project worker/recovery仍拒绝fragment attempt，没有已核实的生产操作/UI调用方选择此recipe；早于I1的mounted证据不覆盖fragment操作入口。是否接入操作界面是单列人工范围决定。历史a03fd24跑次219PASS／1FAIL／22未跑保持原状；最终336d5d6的242/242和56/56已由本页新回执独立绑定，非F1/helper局部证明拼接。它仍不证明生产fragment操作入口或整个原始交付关闭；最新执行状态见[tasks](tasks.md)，旧[限定补证](evidence/retained-input-and-open-gates-2026-12-14.json)仅保留其历史范围。 |
| W3.REPLAN/W4.IMPORT | F33已在最终候选通过，覆盖其支持格式、来源关闭与historical-only合同；不等于真实donor迁移、principal映射或adoption授权。 |
| Sample/RCA新App及legacy安全 | [正常旅程复用](evidence/app-normal-journey-reuse-2026-12-13.json)已明确：208个产品成员比较，App代码/资源全同；SDK仅8个HTTP registry单元改变，其余AST不变。保留7个旧审批/重载/下载/取消旅程作为依赖限定支持，非fresh执行；变更错误态仍由installed56/browser2证明。历史digest链限制、默认部署及legacy迁移边界保留，不升级AIB HEAD。 |
| Query/W5.MIGRATE、M13/EXP-30–31 | 当前`/workbench/`已选择`METRICS_APP`＋host principal/ContextRef，不是待选择的legacy入口。[dev12 mounted证明](evidence/metrics-workbench-qualification-2026-12-13.json)通过会话/frame保持、单次scripted请求、embed协议与GET-only host actions；25个原断言未改。AIB旧Query profile、完整迁移/发布恢复仍分列；M13须另选实际消费者与不可变候选，无自动推广或真实state迁移授权。 |
| W3.SHELL/W4.REMOVE/GATE.DATA | host入口、切换范围、旧状态保全及删除负例资格未获本次接受；不能把新App安装或legacy安全修复当作已退役。 |
| W7.RUN/DEPLOY/PROTECTION | ordinary serve和项目级P22资格不覆盖整个安装、credentials/runtime恢复、remote、真实冷恢复或自动删除；所选安装、目的地、actor和操作权限仍须明确。 |
| RA12/W3.HSD；RA38/40 | [HSDES CLI本地准备](evidence/hsdes-cli-local-readiness-2026-12-13.json)完成隔离安装/构建与4个离线命令Job，不是provider资格；原有限HSD读取权限已用尽，CLI重试/响应大小仍不符合原诊断边界。HSD权威合同/字段资格、实际Outlook空草稿接收观察及单独授权的真实provider验证仍开放。 |
| W5.CHAT/RA70–72/W7.SCHEDULE | 维持disabled/deferred，不阻塞未启用这些能力的手动交付；不是父级义务删除或已实现声明。 |

W4五项证据：`D:/AIGC/reporting-convergence-20261212/w4-controls-verification-01.json`，
单一owned Job正常退出、complete-empty，源码/运行时稳定；只属于列明的既有断言。
所选W4.EVIDENCE、W5/W6与较高层消费者的逐项复用/剩余动作见上方2026-12-16对账；旧“未复核”分类不是新产品缺陷，未选或外部条款仍不继承完成。
原生只读审查路线已由用户批准，先前外部CLI拒绝不等于它也被禁止。单独验证职责现实际重跑
配额修复direct9/原冻结附件1/预算4，14PASS、3normal-empty Jobs；已核对24原始文件哈希和六个稳定快照。
预检包01因验证器错误包含13个原本排除的`.claude`文件而0tests失败；新包02纠正检查并保留原失败。
完整独立报告见当前验收回执；只读reviewer配置未变，不把此限定重跑当完整发布审查。执行状态仍只见`tasks.md`。

## 2026-12-12 接任证据绑定（FC4.1 局部）

以下分别标明静态核对与已实际执行的新证明；FC4.1 的完成状态只见 `tasks.md`。

| 条款／消费者 | 本次实际核对 | 可复用范围／精确待核项 |
| --- | --- | --- |
| SUMMARY-1..7；`SummaryJournal` → recovery/trust/history 消费者 | 后续G的c01-c07覆盖8个冻结case，三个实现与其最终绑定一致；现已在当前worktree重新执行完整21case，strict21PASS、10Job正常完整空清理，2772source/174runtime绑定未变 | `summary-current-report-01.json` SHA`b8229a3b…`绑定当前21case。原manifest计算为7/47，SUMMARY范围7/7，不代表其余40feature、RA68、mounted、live或人工验收；不重跑仅因后续文档更新而未失效的本轮证明。 |
| Sample/RCA installed HTTP/App → UI错误态 | `aib-http-admission-amendment.json` 引用的installed/browser两个packet哈希匹配；SDKdev14及Sample/RCA Appdev3三个原wheel哈希均匹配 | 对精确不可变制品保留原限定证明，不重建wheel、不声称当前AIB HEAD全部合格；installed origins/fixture差集及正常旅程复用链仍须按实际消费边界核对。 |

首轮SUMMARY静态比较仅覆盖三个实现、三个冻结测试文件和runtime manifest，不能单独证明全依赖闭包。
后续已通过原仓库owned/no-dotenv runner运行完整SUMMARY21，并记录执行前后source/runtime稳定性；
mounted Save、RA68及其他验收范围仍分开，不继承SUMMARY的PASS。
原始proof/packet位置、完整哈希和边界见 `evidence/aib-soc-session-decision.json` 的
`fc4_1_first_binding_20261212`、`fc4_1_current_summary_20261212` 和 `fc4_1_additional_binding_20261212`。

### 当前消费者补证与夹具修复

本轮没有修改生产权限策略或冻结manifest。首次mounted用例在浏览器启动前因共享
`DraftArchive`缺少新增用途检查接口失败；夹具现复用生产`SummaryAuthority`，没有空实现。
相关服务/HTTP55项及真实summary-only用途拒绝1项通过，原失败保留。
LISTS-D已支持`frozen_work_items`，旧“不支持”参数改为真正不支持的kind，原负例断言保留，
另加两个仅证明kind能力与原intent恢复的正例；不借此宣称真实provider已获资格。

在绑定的Chrome159上，四个原mounted Save/连续性用例已实际通过。RA68首次刷新揭示
时钟夹具漏掉提取后的`capture_admission`，导致模拟请求正确地被期限检查拒绝；
修正两个时钟夹具后，原跨进程午夜与readonly/周末用例均通过，原日期/期限/业务断言未改。
最终六个packet共62个不同case正常退出、complete-empty；不是完整topic或独立review PASS。
完整命令、source绑定、四个原始失败及最终JUnit/Job哈希见session receipt的
`fc4_2_consumer_fixture_repairs_20261212`。当前原manifest统计为8/47；余下39项仍需各自资格。

## 当前架构判断与演进边界

App 拥有项目/session、材料与 review/apply 业务真值；中立 runtime 拥有执行事实、
预算、恢复和公共接口。七路由 draft vertical 不需要虚构 agent、第二套 task engine
或 SDK 私有导入，说明这一所有权边界可以承载无 AI 的真实业务，不是能力声明空壳。
factory admission 与显式迁移共用精确 schema/内容准入；旧库不会随启动被升级。

本轮关闭两个真实实现/证据缺口：DDL 失败必须命中真实文件事务而非临时参考库；
内部对象过滤必须匹配字面 `sqlite_`，不能用 LIKE 通配符隐藏任意表/trigger。
原 RED、回归及独立 finding closure 均保留；并未削弱 owner、版本、P2 或历史断言。

新的不可变 session App 已完成限定资格；材料源码已落实本地 producer lease 和
实际字节/digest/scope 核验及独立材料制品资格，但尚未交付真实适配器或模型输入。
严格UTF8输入表示、版本化 citation/intent 和持有 lease 到输入 reservation 已在源码落实。
可执行 definition、输出引用验证、双授权、workflow scope 及 dispatch/UNKNOWN/result/cancel
边界已在后续 source checkpoint 冻结；当前实现仍未完成最终资格。不能把 sealed preview
或冻结测试当执行批准，不能把一次 extraction 称为完整 analysis，亦不能把模型陈述当独立验证。
SDK16 的自动恢复会先于 public observation 调度已排队任务。因此在 source/purpose
撤销或 receiver 改变后，不能用“启动后立刻 pause/cancel”证明零发送。该缺口已有
受控真实 runtime 反例；`e4814cd` 的 held/release 源码及两项并发修复已限定验收，
但 SDK16 不含新控制。未来恢复 extraction 时沿现有冻结候选与原验收门推进，不重做freeze；
源码接受与不可变 SDK/App 安装资格仍是分开的结论，不得自动推广 HEAD。
独立复审首次并行正向控制的 pre-intent timeout 保留，串行通过不等于完整 RCA。
review/approval/apply/Designer ack、W3.SHELL、UI、legacy migration/removal、
Dashboard Query/live/external 和最终人工门仍需各自证据。可选 assistant/scheduler
继续 disabled-by-default/deferred，不成为启动前置。

上述为证据限定的阶段评估，不是最终整体签合；后续限定 reviewer 与完整
compute_done/Checkpoint2 未满足前，不得 archive 或声称整个主题只剩人工验收。

## 历史与保留证据边界

以下保留原补证过程；旧 M13 的后续污染事件已使其环境失去准入，
不能根据这里的历史哈希匹配重新执行它。当前仅使用另行准入的 replacement lanes。

### 剩余L2的处置

以下全部为当前Windows路径的`NOT_RUN_L2`，不是通过、豁免或删除。
对应测试文件哈希由`postaccept-lifecycle-selection.json`绑定。
外层owned Job不能洗白内部PID控制；普通serve的限定验收不包含这些路径。

| 文件（均在`scripts/tests/`） | 函数 | 类别与处置 |
| --- | --- | --- |
| `test_service_lifecycle_platform_ops.py` | `test_waitProcessExitShouldReapKilledChildAfterCallerDropsHandle` | test cleanup；原Popen仍在强引用registry，但当前调用PID kill；不重启已回退实验 |
| 同上 | `test_startProcessShouldLeaveChildRunningWhenLauncherExits` | test cleanup；launcher退出后的child需独立安全控制设计；保留未验证 |
| `test_service_lifecycle_engine.py` | `test_shouldPersistPreparedThenAbortedWhenDirectStartFails` | engine失败路径；保留隔离资格缺口 |
| `test_service_lifecycle_process.py` | `test_start_and_stop_service_writes_termination_ledger` | launcher/stop行为；不能只改测试cleanup就称L1 |
| 同上 | `test_stop_all_recovers_from_pid_file_when_state_is_missing` | 持久PID恢复；不是retained-handle控制 |
| 同上 | `test_start_service_writes_launch_authority_with_identity_probe` | launcher身份/清理；隔离资格缺口 |
| 同上 | `test_start_service_emits_aborted_event_when_process_exits_before_readiness` | launcher异常路径；隔离资格缺口 |
| 同上 | `test_prepare_startup_force_stops_unowned_ports_when_requested` | 显式operator force；`e2e_provider_parity.py`有调用点，不按无消费者删除 |
| `test_service_lifecycle_exit_status.py` | `test_native_service_exit_is_preserved_in_result_and_termination_record` | native退出/账本；两个参数case仍只计一个函数 |

9个函数分为2个cleanup、6个engine/launcher/stop/error/recovery、1个operator force。
只在所选发布真的依赖这些行为时安排隔离资格；不以全部清零阻塞ordinary slice。
H4保持历史剩余风险的接受处置，不标根因技术PASS，不重现旧stall。

## 独立审查边界

外部review覆盖`f252308`及当时变化中的工作树，不自动覆盖`c9cbdcc`。
本轮请求了一次限定增量审查，但agent端点返回模型不可用，未产生审查结果。
这次失败调用未产生签合；协调者静态检查不能替代独立签合。
普通serve的既有人工确认不因此失效，也不扩展到整个父级或AIB。

19:01恢复后，[独立增量审查](evidence/fast-convergence-independent-review.json)
对FC1和f637bd2三天补证给出无阻断代码发现的静态结论，核对了原AST和证据哈希。
未重跑测试、未宣称跨厂商审查；它关闭FC1的限定审查缺口，不关闭整个产品。

## 当前有界补证

RA01-RA72已经逐项保留在[要求索引](evidence/authoring-current-coverage.json)；
[当前测试族索引](evidence/authoring-current-families.json)绑定源码与既有G1结果。
全部要求现有[独立断言对账](evidence/fast-convergence-assertion-review.json)，
其中实现、精确证据和未验证子句分开记录；RA38/40是外部资格，RA70-72是延期调度。
测试文件存在、同族用例通过或历史总数，都不等于一个完整RA通过。
原设计文档中的旧SDK命令不是当前执行入口；以当前validation guide和tasks为准。

本轮只对已检查的L0进程安全路径补了三个独立证明组：

| 证据 | 确切范围 | 不覆盖 |
| --- | --- | --- |
| [history3](evidence/fast-convergence-history-proof.json) | 日历映射/缺日期拒绝、稳定行位置、无变化不重复note | 完整跨日人工编辑、Git基线和跨周 |
| [contract10](evidence/fast-convergence-authoring-proof.json) | authoring独立profile、target/source绑定、伪证据/危险链接拒绝、缺证据不填内容 | 任意模型文本的事实真实性、实际runtime派发 |
| [recovery7](evidence/fast-convergence-recovery-proof.json) | 原key恢复、不重复submit、未知取消不释放、人工save不依赖AI就绪 | 真实provider取消、观察预算耗尽后的时间语义、mounted Apply/Save |

三个组使用released-dev12/CPython3.13.7、仓库no-dotenv runner和精确选择，
各有90秒上限，均正常返回，无超时cleanup。没有将它们计为native或真实模型证据。

随后[两天mounted流程](evidence/fast-convergence-two-day-proof.json)在当前released-dev12
通过：真实组件编辑/补全/颜色、Save/reopen、临时Git定稿、次日可编辑引用继承、
原出版字节不变及重复准备拒绝。owned Job在145.73秒正常排空，没有强制清理。
该流程明确为人工模式：0次runtime task调用、1次合成引用lookup，不能计为真实AI或全周资格。
首轮因验证脚本将TEMP置于源码树内而被归档保护拒绝；
[原失败](evidence/fast-convergence-two-day-failure.json)保留，修正仅为新packet的仓库外临时根。
产品保护、原测试断言与300秒/5秒边界均未修改。

[AI 编辑与跨周补证](evidence/fast-convergence-assist-nextweek-proof.json)分别通过：
3项 mounted AI 候选/Save来源、仅颜色变更拒绝旧候选、中文AI不可用时手工保存；
1项真实临时Git的三天/跨周继承及原六文件不变。两个Job正常排空，
分别26.09秒、56.62秒，未强制清理，原测试与输入哈希未变。
前者使用fake task/Git SPI，后者没有AI派发或浏览器；不能拼接成RA67全链路通过，
也未证明RA43的AI删改跨日血缘或RA68的进程重启恢复。
当前验收缺口的独立Validation Engineer审查同样遭遇模型端点400，未产生结论；
与之前生命周期增量审查是不同范围，两项都不得由协调者自签。

随后新增[三天AI人工改写证明](evidence/fast-convergence-joined43-proof.json)：
真实组件接受合成AI候选，人工替换原文并设红色，保存/重开/定稿后，
真实临时Git的第二、三天仍保留完整人工note与hash，原出版字节不变。
新用例和3项原有回归同组通过，Job正常排空。四次测试夹具/诊断失败均保留，
不计为产品回归或通过；没有修改已有测试类的AST或产品实现。
这补足了RA43的一个实际跨日链路，仍不等于RA67全周/#引用或RA68进程重启资格。

暂停前只读检查M13时，wheel `ea372942`的整体哈希匹配原记录，
但与AIB `6738dc8`源码比较在
`ai_base_runtime/testkit/host_support/_resource_observer.py`首次不匹配并停止。
尚无完整差异清单，不推断产品回归，也不能宣称候选与HEAD字节等价。
私有解释器未执行、候选未推广；旧资格范围和共享dev12保持不变。

恢复后已完成[差异归因](evidence/fast-convergence-m13-attribution.json)：
178个wheel/私有安装文件匹配原manifest；与源码相比仅4个testkit文件CRLF/LF不同，
归一化后内容完全相同，`cc42b7a..6738dc8`无runtime源码差异。
因此没有发现此前担心的testkit行为变化，但仍不声称原始字节相同或新的消费者资格。

[RA67联合补证](evidence/fast-convergence-joined67-proof.json)已将AI候选、人工删改、
颜色、实际`#`引用、Save/reopen和三次浏览器Finalize串联到次日与新周。
DOM/canonical/hash核对通过，旧出版同时核对历史commit和当前工作树字节。
准备日期/草稿通过service API，task/source/reference仍是合成SPI；
不冒充真实provider/runtime链路或完整全周部署验收。

[独立复验](evidence/fast-convergence-independent-workflow-proof.json)已对RA67及新增RA68
两个精确节点实际重跑：2项通过，Job188.49秒正常排空，2512个输入保持稳定。
RA68由两个独立进程重开同一临时SQLite/真实Git，跨业务午夜仍保留原
command/runKey/cutoff/meeting/deadline，只有一次capture/start，恢复走lookup/result。
它不覆盖断电、撕裂写或已有draft写入后的崩溃；SPI仍合成，不能算AIB持久化资格。
实现阶段第一次packet因协调者文档变动而失败，虽测试通过也未计为正常成功；
第二次及独立复验输入稳定。父级仍需要FC3逐项对账和保留要求的落实，
并非“全部自动化完成，只剩人工验收”。
Save/recovery及journal依赖改变后，四个保存消费者与单个跨午夜恢复节点已
[分别刷新通过](evidence/fast-convergence-current-frontier.json)，两包均正常排空；
不替代整个父级验收；周末只读/午夜无操作已由独立的
[负例证据](evidence/fast-convergence-readonly-proof.json)补齐。

[边界与人工创建补证](evidence/fast-convergence-owner-boundary-proof.json)补充了
16个精确节点的19个参数化case，以及RA29新建/渲染/保存/重开和相邻回归2项。
它们只覆盖实际断言：RA29使用合成source/archive，不推广为完整HTTP或native Git。
当前HSD单票引用缺乏默认适配路径，其官方API参考被工具的内网地址策略拒绝；
没有绕过该限制或猜测接口。RA12不据此降级或删除。
原PID-based restart/stop driver仍为L2，不能借外层Job在共享桌面运行。
当前`project_week_owned.py`改用原始创建句柄；`b5254a1`的全新原始旅程已通过，
见[完整合成周证据](evidence/fast-convergence-complete-week.json)：6日、weekly、换周及pending-gap，
初始3次模型调用、额外0次，全部服务exit0且Job正常排空；不等于整个RA67、live或人工验收。
`51939b4`的[周三就绪失败](evidence/fast-convergence-week-readiness-failure.json)已定位并修复。
完整周`8bae6c3`通过周一至周三和重启，但[周四Save失败](evidence/fast-convergence-week-save-failure.json)。
后续Save/恢复写入顺序修复已有[定向浏览器证据](evidence/fast-convergence-recovery-save-ordering.json)，
`50cde4a`的新周尝试在周一Save200后跳转中断；验证器已补上
[保存导航同步证据](evidence/fast-convergence-week-navigation.json)。这些失败记录保持不变，新成功未拼接旧日。
[冻结摘要验收](evidence/fast-convergence-summary-manifest.json)已刷新为21项通过、
SUMMARY-1..7计算7/7；不代表RA72/父级39项全部关闭。
[当前逐条对账](evidence/fast-convergence-current-frontier.json)保留有效owner边界证据。
新增负例2项通过，11次真实库存比较不变，Job正常排空；首次ORM观察器失败保留。
独立审查确认：结合完整周与4+1刷新，原RA67合成契约及JOIN操作连续性门可限定收口。
这不是2项测试单独证明完整周；W6.SKIP后续扩展仍保留独立证据边界。
FC3关闭的是72RA/39父行的分类交付，不是全部产品验收；契约、外部资格与人工门仍开放。
