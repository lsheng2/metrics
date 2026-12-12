# Claude Code 接续提示词：Dashboard + AIB 收敛与安全交接

交接快照：2026-12-12。本文是给接任者的提示词，不是第二份执行台账。
唯一执行台账始终是同目录 `tasks.md`。以下内容可整体作为新会话首条提示词。

## 0. 接任校准：当前 checkout 与权限边界

2026-12-12，`main_executor_cc` 只读接任核验：

- 本会话执行目录是 `C:\Users\lsheng2\orca\workspaces\scrum_dashboard\ponyfish`，
  主分支已从 `lsheng2/chore-hi` 改名为 `lsheng2/reporting-convergence`，HEAD不变。
  `D:\AIGC\scrum_dashboard` 是交接来源，不是本会话的写入目录；命令保持在当前 worktree。
- AIB 的干净接续目录是 `C:\Users\lsheng2\orca\workspaces\Report_creater_agent\aib-convergence`，
  分支 `lsheng2/aib-convergence`，从精确91cf9e0建立，无setup/agent/安装激活。
  `D:\AIGC\Report_creater_agent` 的main/36候选保留为暂停来源，不导入干净接续目录。
  所有已登记历史分支/临时base都已被对应main包含，因此本次无需merge；未删除任何目录。
  Orca注记只指定主执行者，不代表已终止前任进程或对原目录施加文件系统只读。
- 两处 Dashboard 虽同 HEAD，原目录另有未提交暂停信息。已把 `tasks.md`、session receipt
  和本文带入当前 worktree；以后只更新本 worktree 同一 change 的台账，不维护两套执行状态。
  原目录及 AIB 的候选均未改动；原用户 review-feedback 仅在来源目录只读引用，不复制或 stage。
- 暂停包 SHA、36/36候选 raw hashes、11份原始 Job 的正常/完整空清理及22份 Job/JUnit
  manifest hashes 已匹配。没有重跑产品测试，也没有重复核验全部16,255制品或远端。
- 原有技术 checkpoint 与冻结 oracle 保留；旧会话的提交/推送授权不自动转移给新会话。
  本次接任和指令校准不授予真实 provider/model、数据迁移、运行激活或人工 Checkpoint2。
- 复用现有 `CLAUDE.md -> AI_CONTRACT.md` 共享契约，不重新生成平行政策或改全局配置。
- Dashboard 限定用户闭环不以完整 SoC 产品为前置；父主题的保留承诺也未被取消。
  本次用户已明确选择原始交付优先，extraction 保全为独立后续而非当前前置，不删除冻结要求。
  只读校准已完成，后续按 `tasks.md` 的 `Current Delivery Convergence` 执行，不重复本文旧首轮任务。
  该范围决定、当前执行状态和下一步只见 `tasks.md`；本文是交接事实，不是第二份进度表。

## 1. 你的任务与最新用户意图

你接手 Dashboard + AIB 中立 AI 后端的架构评估、缺陷处置和交付收口。
用户最初要求中立审查 Dashboard、AIB 及其 Sample/RCA/SoC 等消费者，并持续实施
既定范围内的改进，直到有真实证据支撑的 closure，而不是只把检查跑绿。

用户曾持续授权普通技术决策、实施、提交和推送；但最新两次明确指示是：

1. 在相对完整的一轮后安全暂停，复盘为何迟迟未收口。
2. 质疑“Dashboard + AIB 是否已全部完成，为什么转向 SoC”，随后要求交接给你实施。

前任已经安全暂停。用户把本提示词转给你并要求执行时，是新的接续请求，
但不能机械恢复旧 autopilot 的“继续所有 SoC 功能”。你的第一步是回到原始
Dashboard + AIB 收口范围，完成一次小范围、只读的剩余项分类，再选择最短必要路径。
不要把全部 SoC 产品路线图默认为 Dashboard 或共享 AIB 的完成前置。

使用简体中文沟通；代码和 commit message 使用英文。
保留已批准的安全和业务约束，不为减少工作量削弱冻结 oracle。
普通同契约技术判断不要反复请求泛化授权；新增产品范围、真实外部调用、实际数据迁移
或无法从当前契约判定的收口范围，必须明确区分，不能从技术授权自行推导。

## 2. 先读什么：渐进加载，不读巨大聊天日志

按顺序读取：

1. Dashboard：当前执行 worktree 的 `AI_CONTRACT.md`。
2. AIB：干净接续 worktree 的 `AGENTS.md`、`docs/common/AI-Agent-Contract.md`，
   以及涉及路径的 `.github/instructions/`；只有核对暂停候选时才读取原D盘来源。
3. 唯一台账：当前执行 worktree 的
   `openspec/changes/add-provider-neutral-project-reporting/tasks.md`。
   先读 `Now / Next / Blockers`、`Current Owner Decisions`，不要把历史父 checkbox 当新任务。
4. 同目录 `evidence\aib-soc-session-decision.json`：
   先取 `user_pause`、`soc_execution_checkpoint_1`、`soc_execution_policy_amendment`。
5. 同目录 `consumer-qualification-matrix.md`、`aib-consumer-qualification.md`。
   它们说明源码、安装制品、旧 profile 与新 AppPackage 是不同消费边界；
   部分文字早于最新 execution freeze，必须与当前台账/receipt 对照。
6. 原 Dashboard 来源目录中同一 change 下的用户文件 `review-feedback-2026-12-08-dashboard-aib.md`。
   只读，不编辑、不 stage。它解释最初五类执行包和“最短路径”，不是今天的未修缺陷清单。
7. 当前暂停包：
   `D:\AIGC\m13-replacement-1210\soc-execution-source-completion-1212\pause-result-packet.json`。
   先读取 `accounting`、`known_remaining`、`resources`、`changed_this_resume`、`timing`，
   再按需要读取具体路径/原始 JUnit。

R2 使用仓库 `r2-change-loop`，但不得另建 plan/tasks/SQL 进度账本。
索引按仓库核实：接任时当前 Dashboard worktree 索引为2026-12-12并受监视；AIB仍为
2026-11-29且未跟踪extraction候选。先查对应索引/路径覆盖，缺失或过期时说明并聚焦读源码，
不要无声重建索引。不要加载约764MB的原会话日志，也不要重新审查已准入环境。

## 3. 当前 Git 与安全暂停点

交接时核对的 HEAD：

| 仓库 | HEAD |
| --- | --- |
| Dashboard | `2d26f13e1cf07bf4e43fc77e97f5dfdbb720edee` |
| AIB | `91cf9e0cc789ef75000b09cf25ba7f7441569ce6` |

这两个 HEAD 在暂停前已经推送并核对远端。交接准备期间没有继续提交或推送。
先重新执行两仓 `git status --short`、`git rev-parse HEAD`，保留后续其他人的变化。

Dashboard 的未提交内容是暂停/交接元数据：
`tasks.md`、`evidence\aib-soc-session-decision.json`，以及本文。
用户原有 untracked `review-feedback-2026-12-08-dashboard-aib.md` 不属于你的提交范围。

AIB 有 **36 个未提交的 source candidate 路径**，包含 untracked 产品模块/资源和
已批准的 canonical/旧 stage 断言替换。不是垃圾文件，也不是已验收产品：
不要删除、reset、restore、盲目 stash，或把整个脏树直接提交。
完整列表和逐文件 raw hash 在暂停包 `inherited_candidate_paths`。

暂停包 SHA256：
`282dff4ae39aa46642663eed5bfd9592032c3de9026231eb8db616b55a921d75`。
前任已核对16,255个暂停制品哈希和36个当前候选路径；交接时36路径再次匹配。
`checkpoint-manifest.json` 是该目录的 flat path-to-hash map，勿误按嵌套格式解析。

本轮11个 owned Jobs 全部 root0、normal、complete-empty，无 emergency cleanup。
实现 agent 已 idle，没有需要你接管的后台服务。不要扫描全机进程或按名称杀进程。
共享8017和旧安装环境未动。当前候选不需要通过立即提交才能保全。

## 4. 前因后果：为什么进入 SoC，哪里发生了偏离

12月8日至10日，Dashboard 的 C/D/E/F/G/H/P 等限定技术范围已陆续集成，
随后按原审查范围转向 AIB 消费者。legacy SoC 的 confidence 冒充 verified、
legacy RCA 的 review/finalize 真值绑定，以及 Sample/RCA 指定制品资格都有实际处置。
这不等于整个 Dashboard 已交付，也不等于所有 AIB 消费者已经统一运行在新 SDK。

SoC 最初是 AIB 的具体消费者，用来发现共享能力缺口：
不能靠 dummy agent 开任务，不能把 local read 当 model-purpose grant，
恢复后不能在有机会观察/取消之前自动发送。tasks-only 和 held/release 是真实缺口，
不是虚构前置；现在已经有相应源码和限定验证。

之后工作逐渐延伸到新 SoC App 的 project/session/material/input/extraction。
它有后续技术授权和精确 checkpoints，但“方向已授权”不意味着所有 SoC 产品功能
都应成为原 Dashboard + AIB 收口的必做前置。前任没有充分约束这两种范围，
把一个“最小纵切”做成8个故事、369个向量、644个节点，准备过程反复展开。

用户已明确要求纠正这种倾向。因此不要接班后立即继续完整 SoC 产品建设，
也不要反过来删除已经形成的有效工作。先确定它与本次原始承诺的必要关系。

原12月8日审查的最小包是：
C5取消恢复窄修、D固定列表、被保留承诺中的授权正文、历史/数据保护、
指定 AIB 消费者与最终用户资格。很多后来已有完成证据，必须按当前台账核实，
不能拿旧文档中的“尚未实现”重新开工。
该审查明确说：旧 SoC 独立核验问题可通过诚实 unavailable/未核验表达处置，
不要求当场建设完整 RAG/SoC 产品；动态 Dashboard 用户闭环也不必等待全部消费者升级。

## 5. 已完成的有效成果：不要重做

| 范围 | 已形成的结果与边界 |
| --- | --- |
| Dashboard C/D/E/F/G/H/P | 限定源码、用户路径、权限/历史/保护等有提交与独立证据；不等于整体 live/human closure |
| legacy SoC / RCA | SoC 无独立 checker 时诚实 unverifiable；RCA 当前输入/最新 review/finalize 绑定修复；不等于新 App 全功能 |
| Sample / RCA 新 App | Appdev3 + SDKdev14 的限定 installed/HTTP/browser 证据；不自动迁移旧部署 |
| SoC project | source `1e065a9`，artifact `12eed7e`；SDK15 + SoCdev1，三路由 |
| SoC session | source `6277399`，artifact `d7bea33`；七POST，Appdev2 + SDK15 |
| SoC material | source `46c605e`，artifact `9be753f`；本地 producer lease/实际字节，Appdev3 + SDK15 |
| SoC sealed input | source `57bf0bb`；current8、原 key/intent/UTF8/citations；不是执行授权，没有另造 App 制品 |
| tasks-only SDK | source `c4dd240`，artifact integration `29c7f21`；SDKdev16，无 Chat，限定 installed173实例/165独立key、独立70 |
| held/release SDK | source `e4814cd`；RG4/4、strict36、最终143实例、finding-only独立50；无SDK17制品 |

held/release 的两项真实缺陷已经修复：
admission已提交但本地注册前成功release丢失；expired cancel未归还等待容量。
一个独立并行正向控制曾出现 real claim 后、intent 前 timeout；串行原样通过，
完整RCA未建立，不能声称全部历史执行全绿或具备普遍并行性能资格。
不因交接而重新跑这个旧实验，除非它成为选定交付的具体阻塞。

Dashboard 产品仍固定 dev12 / `de8c007`。不可变 SDK/App 和现有消费者没有自动升级。
版本字符串相同不证明代码相同，源码测试也不证明 wheel 安装资格。

## 6. 现在的 SoC 候选：仅在确认它是当前必要路径后继续

### 冻结与变更身份

- 初始 freeze：`92de8c4a1e7ea959a99db299a604adaaa3393cd9`。
- 当前 amended Checkpoint1：`91cf9e0cc789ef75000b09cf25ba7f7441569ce6`。
- 原89 feature 对象保留，加8个 SOC-EXEC，合计97；644不同节点、654 memberships。
- `apps\soc_ai_driver\tests\test_g*.py` 和 `test_remaining_*.py` 是冻结验收。
  Helpers同样受冻结范围约束；不得为了转绿改断言，只可在实际通过后去掉xfail。
- API契约：
  `openspec\changes\extract-embeddable-agent-runtime\soc\soc-execution-contract-20261212-proposed.md`。
- Delta：
  `openspec\changes\extract-embeddable-agent-runtime\specs\soc-snapshot-text-extraction\spec.md`。
- Freeze receipt：同一change下 `evidence\w3\soc-execution-freeze-20261212.json`。
- G2 amendment receipt：`evidence\w3\soc-execution-policy-amendment-20261212.json`。

注意 committed source仍是前一App阶段；**当前working tree** 已应用12路径 canonical/
design/resource amendment和8文件10处旧 stage imports，作为未完成current10实现的一部分。
不要读旧freeze receipt的“deferred”就再次应用这些patch。
不要把已应用reference schema当作App行为已经实现或验收。

### 已批准且必须保留的核心契约

- 下一App只有exact10 tables/5views/33triggers；canonical54schemas。
  默认仍七POST、agents0/profiles0、未来业务表空；只有显式composition启用一个任务profile。
- 已知1/6/7/8旧schema各走明确的synthetic离线迁移直达10；当前10核验后False；
  未知/部分/篡改库拒绝；没有启动自动升级、双格式fallback或真实用户库迁移授权。
- 精确原input/intent/key/profile/host limits/timeout/not_after/retention，不截断、重键或延期。
  snapshot declaration/IP VLNV不证明真实Designer状态；opaque/nullable规则保留。
- source-owner和model-purpose两份独立typed授权；capture/read不等于模型发送权。
  实际fixed receiver custody由可信credential resolver绑定，secret不写SQL/日志。
- 明确opt-in有限drain：L1前撤权不release；release尝试后可能与发送竞争，
  在原请求/receiver/deadline内取消并drain，结果不再eligible。不能承诺即时零发送撤权。
  `dispatched=False + unknown` 不是未发送证明；超时后保留UNKNOWN归属而不是重新发送。
- SDK public held/release是唯一任务引擎。App仅绑定/证据两张事实表，不新增queue/status engine，
  不访问SDK私有journal。NULL run_id + lookup None保持unknown，不再start。
- output schema/UTF8 BOM/CRLF字节引用/完整collateral tuple/provenance/currentness都要核对。
  eligible要求单一完整reported model及精确wire观察。历史ineligible记录可保存结构有效、
  但不满足eligibility的观察；所有记录仍须绑定正确run/input/profile。
- F7明确限制：SDK解析已丢失原始模型JSON重复键，App不能声称检测这项。
  App自有JSON重复键/非有限值，以及重复evidence/property names，仍严格拒绝。
- capture/input/binding/receipt四类写入共享App字节配额，JSON cells计一次，
  包括两份grant和receipt。保留exact-fit/+1、双方顺序、count cap、过期key不退款。
  receipt失败不得返回eligible或重执行；仅可在原公共证据仍可用且授权有效时重试首次证据落盘。

### 最新进展与真实未完成项

此前首候选117节点中82PASS/35FAIL，527未跑。最新这一轮：
346个不同节点的最近诊断记录均PASS，298未跑。
**结果跨源码修订；最后storage修改只新跑1个回归。不是final strict644，也不是8/8。**
所有xfail还在；没有scoped compute_done或source review-ready结论。

本轮改4文件，已收敛的方向是producer lease、context/caller cancellation ownership、
恢复lookup/custody、结果分类和一个storage rollback问题：
`_extraction_authority.py`、`_extraction_runtime.py`、
`_extraction_results.py`、`storage.py`。

仍需：历史记录审计、迁移故障矩阵、四writer quotas、所有入口回归、
cleanup极端边界，以及同步ExtractionStore I/O是否阻塞event loop的审查。
最终必须fresh strict644、oldApp80、完整canonical main/18registration/resource check、
当前指南truth sync和独立源码审查。没有已证明必须推倒架构或新加SDK seam的阻塞。

G2两例已精确裁定并提交，不要再被旧日志阻塞：
`changed-host-limits` 用原4096+1=4097，SDK可接纳，App仍因原host不等而拒绝；
profile2048/host1024在eager composition entry以公共`limit_exceeded`拒绝，
不要求先得到controller再调用run。其他四参数/全部node IDs/原无发送断言保留。

## 7. 证据与运行环境：按需要取，不重建整套流程

当前实现入口：
`D:\AIGC\m13-replacement-1210\soc-execution-source-completion-1212`。
包含 `pause-result-packet.json`、`latest-scoped-nodes.json`、`resume-delta.patch`、
`preserved-failures.json`、`prepare_source.py`、`supervise.py`。
原失败基线在 `soc-execution-source-1212\blocked-review-packet.json`。
G2独立处置在 `soc-execution-policy-boundary-1212`。

确需查freeze来源时：
`soc-execution-freeze-integration-1212` 是实际repo-path644pending/RED与old80证据；
`soc-execution-readiness-followup-1212\freeze-integration.json` 是精确allowlist。
初始准备曾有r2/r3/r4/r5/r6修订；不要因为历史包写NOT_READY就重做所有准备。
三项readiness缺陷IR-1/2/3已独立关闭：reader表白名单、G1错误空表要求、
canonical patch中回滚旧proposal的无关hunk。当前集成使用修正后的版本。

环境：

| 用途 | 路径/限制 |
| --- | --- |
| D12 controller / Dashboard released lane | `D:\AIGC\d12-1202\venv-r2\Scripts\python.exe` |
| 准入独立base | `D:\AIGC\m13-replacement-1210\candidate-01\python` |
| Source依赖环境 | 同base父目录的`build-env`；安装SDKdev13仅是依赖基线，不是本次SDK源码 |
| 不可变消费环境 | `socprojects1-env`、`socsessions1-env`、`socmaterial1-env`、`tasksonly1-env`，不得原地patch |

复用已有guarded正常`-I -B` source recipe：closed inventory在import前核验，
实际SDK/App/helper origins明确，base/RECORD/source before-after匹配。
每次新owned输出leaf，外层Job300s/cleanup5s/source inner240s不延长。
按相关节点分组串行跑；不使用ambient pytest、legacy `.venv`、旧受污染M13、
`-S`/fakeprefix/`--no-deps`，不读dotenv/真实凭据，不调用真实provider/model。
只使用owned synthetic port-zero receiver。禁止碰8017、全机PID发现/按名称杀进程。

读取旧runner参数后再复用；它们绑定旧HEAD/parent hashes/非存在输出目录。
新接续应在新leaf冻结**当前**明确输入，不修改旧manifest来掩盖变化。
Job正常清理不等于测试通过；原失败永远保留；stdout关闭后才封存其hash。
Git LF和checkout/archive CRLF分开记录，不能泛化normalize忽略真实字节变化。
没有配置好的runtime lint/type gate，不要声称typecheck已通过或因此擅自改全局环境。

## 8. 如何快速收敛：先校准范围，再做最小必要闭环

第一轮先只读：核对heads/脏树/暂停包，把当前要求分成四类：

1. 本次原始Dashboard+AIB交付必须完成，而且当前确实未完成。
2. 核心已实现，只缺具体消费者、制品或未覆盖证据。
3. SoC等独立产品后续演进，需决定是否属于本次退出条件。
4. 真实外部/数据/人工门，不能用内部synthetic替代。

给用户一张简短表：每项对应当前证据、缺口、是否阻断本次收口及下一最小动作。
只处理今天的缺口，不重做全量架构审查，不扫描所有历史checkbox制造新任务。
特别注意`Parked Parent Reporting Work`不是默认merge prerequisite；
反过来也不能未经范围处置就宣布那些承诺都已完成。

若当前SoC extraction确属本次必要路径，沿现有36-path候选继续，先完成298未跑范围和
真实失败，再刷新受影响结果/最终gates；不要重写、重冻369向量或再开generic SDK准备。
若它属于独立后续范围，保全候选并明确记录deferred及恢复条件，
不要把“不做完整SoC”误作“共享AIB无需具体消费者验证”。
不要擅自丢弃候选或对脏树做破坏性隔离；若与主线修改冲突，再制定明确保全方案。

一次只选择一个有用户结果的bounded packet；定义producer/consumer、负例、测试和停止条件。
实现、独立验证、安装制品、真实外部资格、人工接受分开。
同契约修复自主推进，发现真正新契约问题才升级决策；独立review后仅重审改变的finding/消费者。
两次等价失败无新信息即改假设；不得重试拖延、弱化oracle或扩大deadline。
提交只stage明确allowlist；未完成候选不可冒充green milestone。推送后核对remote SHA。

现有完整架构方向未被证据推翻。主要问题是范围/验收前置过大和实现细节，
不是再建一个runtime、统一所有宿主、增加daemon/远程服务或多租户平台能解决的。
不要用测试数、生成文件数或feature checkbox数量充当产品完成率。

## 9. 整体收口与时间判断

最终应回到原始任务：更新Dashboard+AIB整体架构评估、缺陷处置和演进建议，
完成本次必做消费者的限定证据及中立独立review；明确外部/人工/延期边界。
W3.SHELL、Designer真实协议/ack、legacy migration/removal、Dashboard Query/live/external、
SUMMARY最终绑定及SoC后续analysis/verification/compliance/review/apply/UI等，
必须逐项判断适用性，不能全部自动前置，也不能默认都已解决。
Optional assistant/scheduler继续disabled-by-default/deferred。

此前“当前源码1–3工作日、制品再1–2日、完整产品路线图数周”的说法只是低置信估计，
不是期限承诺，也不是本提示词要求实施全部产品路线图。
先锁定真实closure清单，才能给出有依据的剩余工时；外部/人工等待不能代为定日。

只有适用的fresh strict JUnit/compute_done、必要独立review以及真实Checkpoint2成立，
才可按仓库policy归档整体change。当前业务0/8的source候选、暂停请求完成标记、
“收到交接”、schema存在或fixture通过都不构成整体closure。
不要加载旧自动续跑目标然后声称获准做任何真实数据/模型/迁移操作。

请从上述只读范围校准开始，保留所有现有成果，把接下来推进重新对准最短可信收口路径。
