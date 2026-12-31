# Dashboard AI 发布联调 Runbook

## Main 整合与扩展所有权 topic 的最终验收

整体顺序以唯一 [执行计划](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md#merge-first-topic-closure-plan-2026-12-06) 为准：
优先完成当前候选必需的合并门禁、证据留存与 main 运行安全核对，再合并、迁移执行会话并清理旧工作树。
合并不代表 owner 宿主/pipe、原生生命周期、Grafana/消费者迁移或人工验收已经完成。
若其中某项实际阻塞当前合并门禁，只前置其完整依赖范围，不跳过必需测试来提前合并。

后文2026-12-05的137例及 Checkpoint2 文本仅针对旧 `b1b60f7` 候选；
它们不能签收新增 hosted owner 或最终扩展 topic。最终验收前 coordinator 应提供新的源码、解释器、
runtime/profile、冻结接口与适用 manifest 身份，以及实际可用的隔离入口、精确命令和证据路径。
当前没有由本计划启动的新实例或可交付 URL；不得自行代入旧8017或猜测尚未实现的 CLI。
使用 synthetic 数据，不调用真实 provider/model；真实服务、Grafana实例或数据操作仍需单独授权。

| 最终验收步骤 | 用户观察或审阅 | 通过条件 |
| --- | --- | --- |
| 1. 核对交付身份 | 查看候选、注册计划、隔离实例及正常/应急停止说明 | 与最终技术签合一致，能够区分 owner 终端与短命 client 终端 |
| 2. 验证短命 client | 在已明确启动的前台 owner 下启动测试服务，仅退出 client，再由新 client 查询 | 服务仍存活，仍由原 owner/原 generation 持有；没有自动脱离的 daemon 或 PID 接管 |
| 3. 验证正常停止与新一代 | 正常停止，再按交付命令显式启动新的 generation | 前一代 root exit0、Job complete-empty、normal=true；新旧回执独立，无强制停止冒充正常 |
| 4. 审阅故障与身份拒绝 | 查看 owner 缺失、错误 peer/epoch、未知回执、owner death 和 foreign sentinel 的自动化原始证据 | 不重复创建、不接管 PID、不误伤外部对象；owner death 不以外层强制清理冒充内层成功 |
| 5. 验证迁移消费者 | 在批准的隔离实例上操作 backend/full-stack 与 Grafana 对应启动、状态及停止流程 | 消费者使用同一所有权契约；Grafana 有真实控制就绪证据和正常退出，不仅是 HTTP 健康 |
| 6. 分别签核 | 分开记录 H1 知情处置及绑定最终候选的 Checkpoint2 | 保留未知事实；明确哪些步骤亲自操作、哪些只审阅证据，不代签、不沿用旧候选验收 |

owner death/故障注入由已审查的有界自动化包执行，用户不需要扫描或手动终止任何 PID。
任一步不满足即保留失败、停止后续验收，由 coordinator 仅收尾本包持有的资源。
可提前完成 H1 知情处置，但最终 Checkpoint2 在完整技术签合后进行；H2-H7 已接受的建议不重复索取批准。
关闭这个 topic 不关闭 reporting/F17/AIB 的其余需求，也不自动归档其父 OpenSpec。

## 2026-12-05 限定所有权验收

本节是当前 Windows ownership/qualification 子 topic 的人工验收入口，不是第二份执行清单。
唯一状态以 [reporting tasks](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md) 为准。
已完成的技术签合为 `6814ea7`，被资格覆盖的产品源码为 `b1b60f7`；
后续文档提交不会把运行中的其他环境变成这个候选。
用户于17:24接受七项历史处置建议；H2-H7已记录。H1只读记录核对已完成，
发现80192与 Microsoft Copilot 桌面应用的强身份关联，终止动作及影响仍未知，待知情处置。
Checkpoint2尚未签署，也没有记录用户亲自执行了 E2E。

### A. 推荐本次执行：只读证据验收

这条路径不启动服务、不调用 provider/model、不重新运行已消耗的八步 packet。
它验收的是已执行技术资格的范围和证据，不冒充用户 UI E2E。

1. 打开 [资格回执](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/console-ownership-qualification.json)。
   确认 `source_commit=b1b60f7`，packet SHA256 为
   `80be07d334024671393d85e1a3f2cc98c85cc8f42fe6668368003cbc37b3a540`。
2. 核对八步：N1–N6 各1例、host67、nonhost64，共137例；每步 failures/errors/skipped 均为0，
   原始 Job 均 `normal=true`、`scope=complete-empty`、`scope_complete=true`、exit code0、无 emergency。
   主回执列出了原始 `job.json`、`junit.xml`、`qualification.json` 和 full-CLI 回执的 hash。
3. 在本地原始目录 `D:\AIGC\m13-1205\own-console-role-v2\qualification` 只读查看相应文件；
   host 的 `stdout.log` 应只有一个 `owned_control_session_ready` 事件，
   `actor_pid=37212` 与 host `job.json` 的 `creation_pid=37212` 一致。
4. 核对最终 `state.json`：`next_index=8`、`failed=false`、`inflight=null`；
   consumed 为原八步检查点的 `6437.963230600134`，累计上限9000。后续独立UI v2-v5分别扣除
   104.9630824、319.840505、174.0099271、180.7989641秒；三次诊断和修正v6继续扣费，
   最新累计7906.730740100134/9000；
   旧八步state保持不变，剩余预算不是新运行授权。
5. 核对16份 manifest 的 `exit_code=0` 和独立技术签合 `BOUNDED_TECHNICAL_PASS`。
   其中 AIB44/44 是经依赖审计的未变叶子沿用，不是本次重新执行，也不证明整个 AIB 或旧 supervisor 正确。
6. 阅读历史事件说明并分别作出下方两项签核。文件缺失、hash不符或范围不一致时停止签核；
   不删除 marker、不改 state、不重新启动旧 packet 来掩盖差异。

可以用以下只读命令核对 packet 与最终状态，不会启动应用：

```powershell
$root = 'D:\AIGC\m13-1205\own-console-role-v2'
Get-FileHash -Algorithm SHA256 -LiteralPath "$root\packet.json", "$root\qualification\state.json"
Get-Content -LiteralPath "$root\qualification\state.json"
```

最终 state SHA256：
`0d7b98b70c45ebee77f7f191720e1f3682b4b995277f8a579ab5740da14a0ace`。

### B. 可选：亲自操作业务 E2E

**尚未为本轮准备或启动可供人工试用的实例，暂无可交付 URL。**
以下是操作顺序，不是已执行结果，也不是启动真实环境的命令。
本轮所有权验收不要求用业务 UI 重新证明 kernel Job/console 归属；若选择此路径，
它是另一个有界人工验证包，必须先满足实例准入，不能复用下面历史 dev11 的授权。

执行前 coordinator 必须交付：被选定的源码/解释器/runtime/profile 身份，
新隔离数据库与 archive、本次独占 loopback URL、受控测试账号与 synthetic 数据，
启动/停止所有者、原始 Job 回执位置、运行预算和清理方式，并验证实例响应正常。
不得使用现有8017、修改已冻结资格副本、共享解释器或真实数据库。
若准备过程需要新的入口/profile 资格，应先完成 exact readiness；不能把资格 profile 直接当生产 profile。
真实 provider/model、Grafana、服务重启及真实数据操作都需另行明确授权。
未经真实 provider/model 授权时，只能记录为 synthetic UI E2E，不是 live acceptance。

| 步骤 | 用户操作 | 通过条件 |
| --- | --- | --- |
| 1 | 打开 coordinator 提供的隔离 URL，选择指定测试项目/阶段 | 页面能正常加载，项目与数据范围符合交付卡，不是生产或旧候选 |
| 2 | 对固定测试范围执行一次阶段报告，等待结束 | 只有一个业务运行；来源完整，摘要 accepted，页面 draft_ready；失败/unknown 不自动当成功 |
| 3 | 添加可辨认的人工备注，Save，刷新并重开 | 人工内容与保存修订保留，无意外重复修订；需要首次 Save 才出现 AI targets 时按正常流程处理 |
| 4 | 选定 Summary 字段生成候选，检查内容，再 Apply 和 Save | 候选生成前后可区分；Apply 只改本地脏内容，Save 才持久化，未选择内容不被悄悄替换 |
| 5 | 显式选择精确保存修订进行本地 Finalize，下载并重开 | 定稿对应指定修订；下载原文件与该修订 HTML hash 一致，备注和来源仍在；不得向远端发布 |
| 6 | 由 coordinator 对本次隔离实例执行一次正常停止 | 原始 root exit0、Job complete-empty、normal=true、无 emergency；以持有的能力回执判断，不扫描或重开历史PID |
| 7 | 仅在另外批准“重启本次隔离实例”后重开并复查 | 保存/定稿内容与 hash 不变，单纯读取没有新增模型运行；未授权时记录 NOT RUN，不伪造通过 |

任一步失败：记录步骤、时间、原始错误和私有证据路径，停止后续步骤，由 coordinator 做本次资源的安全收尾。
不要反复点击到成功，不延长原业务 deadline，不把强制清理当正常退出。
用户记录自己的实际操作结果；自动化回执不代签人工步骤。
Workbench/Grafana、真实多日增量、性能指标和其他 provider 不属于这份最小清单；
需要时按后文更大业务流程单独确定范围，不能因此扩大本轮关闭条件。

### 历史处置进度与待签 Checkpoint2

历史处置以 [逐项决定](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/process-ownership-decision.md#owner-accepted-historical-disposition-2026-12-05)
为准，不能用一个总括句覆盖不同事件。用户17:24已接受七项建议，并于17:55授权有界只读调查。
[H1核对回执](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/h1-retained-record-review.json)
记录了约6分18秒的调查：WER报告的PID/出生时间与80192精确对应，指向 Microsoft Copilot 桌面应用，
不是 GitHub Copilot CLI；另外7个对象不能跟随推定。出生窗口内的JS错误早于清理约23分钟，
不是清理导致它的证据。所查清理窗口没有应用崩溃/服务失败事件，也不能据此断言无影响。
接下来需要的是具体用户中断线索或对这项已披露关联的知情风险处置，不再重复查相同记录。
H2-H7不再重复请求相同风险批准。下面Checkpoint2仍只是建议文本，**不是已发生的签名**。

**H1最后一项事实确认：**
由共享主机负责人说明2026-12-03的13:02-13:04（UTC+8）附近，Microsoft Copilot桌面窗口是否意外关闭、
会话或工作是否中断；若没有记忆或可用记录，应明确这一限制及是否接受不再追加调查的残余风险。
任何确认都不能把“无关联线索”改写为“已证明无影响”，也不能声称监督器实际终止了80192或全部8个对象。
这些都是待确认选项，coordinator不得自动替用户选择。

**Checkpoint2：**
“我已完成上述A只读证据核对，接受源码 b1b60f7、packet80be07d3 对应的 Windows
ownership/qualification 限定技术交付。验收方式为证据审阅，不声称亲自完成业务E2E；
如另做B，则另附实际步骤及结果。此确认不关闭 reporting/F17/AIB 父级，
不授权 push、部署、真实服务重启、真实数据操作或整份 OpenSpec 归档。”

用户完成确认后，coordinator 才记录原话、时间和准确范围，并更新唯一台账的对应人工门禁。
若用户只接受其中一项，另一项保持未完成；不能根据“继续执行”补签。

## 状态与边界

### 当前 authoring 证据适用性

2026-12-05的 [W6.AUTHOR.R只读核对](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/authoring-evidence-applicability.json)
完成了RA01–RA72静态映射和历史回执完整性检查，不是完整authoring验收。
旧workflow的7份JUnit原hash匹配，199个case元素去重为179；dev10的PM973/UI773回执也仍有效，
但都只证明各自旧候选。对当前私有候选，workflow47项指纹中32项仅换行规范化后相等、15项不同或未证明；
dev10限定1188项执行相关输入中598项原字节相等、430项仅规范化相等、160项不同或未证明。
这些差异不是相应数量的产品缺陷，单文件相等也不能证明新解释器/runtime/fixture依赖等价。

本轮137例ownership/SUMMARY/embedding资格没有任何`ui_web`节点，不能替代mounted编辑器证据。
现有Django live-server/Playwright测试可证明实际编辑器交互，但不能自动证明private `serve` 的原始Job归属。
后续 [completion补证](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/authoring-completion-proof.json)
已通过9项Python与36项Node检查：实际synthetic HTTP403/404到公开`COMPLETION_ITEM_UNAVAILABLE`的L1链路、
先成功再拒绝时不保留title/owner选项、原草稿不变，以及13种token拒绝上下文、有效token与防抖控制。
测试缺失的依赖按原lockfile离线恢复；未改产品或旧bundle。故意移除关键守卫的进程内突变均触发预期断言失败。
独立审查接受RA16的L1闭合及RA08/09的词法/controller证明，不把DOM/fetch doubles或最小ProseMirror schema当真实页面。
实际Milkdown mount、页面GET、模板切换及浏览器选择/focus仍需另行冻结当前候选与执行边界；
不能直接重用已消耗的八步packet或把剩余预算当新运行授权。
收据中的12个现存nodeid只是诊断候选，不覆盖全部RA，不授权启动浏览器或服务。
Outlook接收端、真实provider及调度器分别属于RA38、RA40、RA70–RA72的独立外部/延期门禁。

### 独立 mounted 小包：失败已停

用户19:10批准的一次600秒工作＋5秒清理小包已执行，结果是
[FAILED/STOP](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/authoring-mounted-qualification.json)，不是UI通过。
冻结了Program Files中的Chrome，并不代表`channel='chrome'`实际使用它：隔离后的`LOCALAPPDATA`
改变了Playwright发现路径，manifest中的绝对路径未传入launcher，首个浏览器启动解析即失败。
此外，`unittest.subTest`吞异常导致同一测试内继续四个失败子场景，甚至打印了成功样式marker。
JUnit最终只有首个testcase且带4个failure；其余5个节点未运行，不能把终端的“1 passed”当作UI成功。
原始Job的应急清理证明complete-empty，但没有正常退出verdict。

当前资格启动采用单一消费链：UI packet schema2中的`chrome_executable`及bindings哈希，
由`owned_ui_launch`构造实际LaunchSpec；静态检查与执行使用同一builder，仍委托原Job控制器。
夹具要求`AUTHORING_UI_EVIDENCE_ROOT`、`AUTHORING_UI_CHROME_EXECUTABLE`、
`AUTHORING_UI_CHROME_SHA256`三个字段完整，并在启动Playwright driver前复核路径和磁盘哈希。
资格模式只传`executable_path`，不再使用channel发现；字段缺失或文件变化直接拒绝。
普通非资格测试保留原行为。首异常直接传播，不再由`subTest`吞掉。
53项契约/生命周期/原Job替身检查及2项新调度入口接线检查通过，均没有启动真实浏览器。
这些证据不等于mounted UI资格；失败v2与其已消费的一次授权保持原样。
随后获准的v3已实际使用该Chrome，但启动在180秒后超时：Chrome拒绝默认/无法辨识为非默认
数据目录的远程调试。只有首个节点失败，其余5个未运行；原Job应急清理complete-empty，
不是正常UI通过。full CLI新增319.840505秒，累计6862.766818000134/9000。
新的边界检查复现了Windows目录语义问题：扁平APPDATA/LOCALAPPDATA与
`USERPROFILE\AppData\Roaming`和`USERPROFILE\AppData\Local`不一致，两个真实目录查询均失败。
当前修复使用并预建上述owned子目录；55项检查通过，其中2项为真实只读Windows目录API。
v4已实证该布局能启动Chrome并进入页面：首个GET/文本测试完整通过，第二个测试在
点击已附着但不可见的空`pre code`时失败。结果1通过、1失败、4未运行；原Job应急清理
complete-empty，整个包仍为FAILED。新增174.0099271秒，累计7036.776745100134/9000。
独立重审允许仅修正测试交互：沿用既有测试的editor焦点与code内折叠选区等待，再输入；
不强制点击、不延长超时、不改变业务断言。新的完整浏览器资格仍需独立冻结与门禁。
整个过程不禁用Chrome保护、不修改策略或借用用户profile。
v5随后完成heading/code-block/inline-code三个上下文，但链接在键盘编辑后消失，
等待锚点正文超时；仍为1通过、1失败、4未运行，原Job应急清理complete-empty。
新增180.7989641秒，累计7217.575709200134/9000，剩余约1782.42秒。
独立失败审查确认STOP：现有回执没有失败时DOM/选区，不能判定是测试交互还是产品行为。
不弱化锚点断言、不发行v6；后续先另行审查有界、仅诊断的链接状态采集方案。
随后获准的三份诊断均保留`qualification_passed=false`。保持原六项顺序、仅失败后采集的
对照复现了问题：DOM和编辑模型都只剩普通文本`1`，原链接正文整体消失，不是仅标签丢失。
当前测试修复先验证所属editor焦点、链接正文及折叠光标位置，再输入和删除占位字符；
保留完整锚点、零查询及正向对照断言，不增加sleep或强制改选区。32项Node守卫及55项
生命周期检查通过，当时修正版六项浏览器资格尚待执行。诊断后累计7718.079625800135/9000。
修正版v6已在无诊断插桩的source`3de6ea8`上完成全部六项：0失败/错误/跳过，原Job
exit0、normal、complete-empty且无emergency；独立签合仅覆盖这六项及光标修复。
本次full CLI188.6511143秒，累计7906.730740100134/9000。整分支Release Gate、
真实provider、人工体验和历史事件处置没有被这份PASS代替。
不要安装另一份Chrome、恢复用户`LOCALAPPDATA`、复制全部ambient环境或删除一次性marker来重试。
只有新的exact冻结/审批才能再执行；H1、Checkpoint2与整个authoring资格仍然分开。

本 runbook 描述 MDB-2 当前发布链路：Dashboard 进程内 runtime tools、runtime approval、Grafana import、`AiChartPublication` 历史，以及 Workbench 只读历史查看。

旧外部伴随服务、旧 HTTP business API、旧 Grafana CLI precondition、旧 proof id、旧 demo approval prefix、旧 demo publish endpoint 和旧 host-action 消息协议都不是当前操作说明。历史案例若提到这些术语，只能作为旧证据阅读。

Windows 入口已统一到进程内 `serve` 和 SLE 所有权管理。以下真实链路历史回执的候选为 dev11，
解释器与安装身份以 [当前验证指南](../development/reporting-delivery.md) 为准。
[功能回执](../../openspec/changes/embed-ai-base-runtime-in-process/evidence/windows-functional-acceptance-dev10.json)
记录 3332 项、114/114 证据键通过；
[有界 pilot](../../openspec/docs/validation/performance-reports/2026-11-27-2024-dev10-pilot-r2.md)
记录完整采集、零错误、零超限。这些 dev10 证据不自动成为 dev11 验收，也不是整个项目发布。
[dev11 真实链路回执](../../openspec/changes/embed-ai-base-runtime-in-process/evidence/windows-live-acceptance-dev11.json)
记录了限定只读 Jira 与实际 `gpt-5.5` 的执行通过。它只覆盖 1 个符合上限的真实工单；
原选定大工单仍因输入超限被拒绝。人工验收、大输入/真实多日增量、C5、R4/R7、
完整性能及 Linux 资格没有因此关闭。

## Windows 入口

安装和解释器选择以 `docs/development/reporting-delivery.md` 为准。普通本地后端入口只启动
Dashboard，不附带迁移、示例数据或 Grafana 导入；E2E 入口显式管理 Dashboard 与本地
Grafana。两者都拒绝旧启动选项，不回退到另一套 Python。停止按已登记实例及进程身份进行，
记录服务真实退出码；强制、失败和未知退出不算正常停止。完整 stack smoke 读取当前
Workbench 和服务端 workflow form，不再要求已退役的业务 API。

自动回归使用新的 D 盘隔离数据和 synthetic provider/model，不接触现有 8017 或生产数据。
真实 provider/model 端到端执行已有上述限定回执；合成回归仍不能替代它。
2026-11-28 曾授权按[真实链路验收计划](../../openspec/changes/embed-ai-base-runtime-in-process/windows-live-acceptance.md)
执行限定只读 Jira、已配置的真实模型和新的本地隔离实例；该历史授权不自动批准本轮再次执行。
真实凭据只在进程内使用，业务证据不进入 Git；不做 provider 写入、force refresh、调度或
外部发布。涉及 Grafana 时仅使用明确隔离的本地目标；其他来源或部署不能继承本次 PASS。

## 2026-11-28 真实链路已验证（历史）

- 真实来源完整采集后，`metrics.project_summary@3` 输出通过 schema、证据和业务校验，页面为 `draft_ready`。
- 人工备注保存为修订 2；真实 `metrics.report_authoring@1` 候选经 Apply、Save 后成为修订 3，保留 `ai_assisted` 来源。
- 精确修订 3 本地定稿；原生浏览器下载与 Git 中的 HTML 原件逐字节一致。
- 真实模型调用 catalog、workflow、publish 工具；批准前无发布，按钮审批后导入隔离 Grafana。
- 待审批时切换当前范围，没有替换 session/iframe 或原预览；发布仍使用原批准范围。Grafana 返回时间字段及 `[0, 1]`，对应 1 条真实工单。
- 重复保存/聊天请求不产生新修订或新发布；宿主重启后会话、已消费审批、发布和报告 hash 一致，模型 run 数没有增加。
- 错误认证被拒绝后正确认证恢复。各次停止均为 exit 0、未强制；19 个主验收实例和 6 个恢复观察实例均无残留，端口释放。

首次采集到草稿就绪约 106 秒，编辑候选约 12 秒，两次 Save 约 2.8/2.9 秒，
Finalize 约 12.7 秒。这些是单次观察，不是 P95、可靠性统计或完整性能认证。
截图工具未取得 bitmap；DOM、非空画布像素、实际 Grafana 查询和原生下载分别留有证据。

## 较大业务范围的人工试用顺序（需独立实例准入与授权）

1. 使用当前候选和明确隔离的数据库、archive、端口。完成模型 CA、来源 profile 与凭据配置后启动；新增 profile 后重启以重新加载 registry。
2. 执行阶段报告，先确认来源完整、摘要 `accepted`、页面 `draft_ready`。`partial` 或 `ANALYSIS_INPUT_LIMIT` 不能当作通过，也不能截断记录或伪造完整性。
3. 独立运行产生的初始草稿先添加备注并 Save 一次，再选择具体 Summary 等字段打开 AI assist。初始未保存版本可能没有 AI targets；这不是模型连通性失败。
4. 检查实际候选内容，明确 Apply，再 Save。Apply 只修改本地脏内容；Save 与 Finalize 是不同动作。
5. 勾选精确保存修订后 Finalize，重开并下载原文件，核对人工内容、AI 来源和未读正文的范围说明。
6. 图表必须先有覆盖当前范围的真实计算。在已确认的隔离 settings 下使用正常 `sync_jira_scope <scope_id> --coverage-start YYYY-MM-DD --coverage-end YYYY-MM-DD`；本次没有使用 `--full` 或 `--force-refresh`。
7. 在 Workbench 选定 profile/范围，让模型验证图表并调用 `metrics.publish_chart` 创建审批预览。模型仅口头请求确认时，可以明确要求它创建 runtime 审批；聊天文本本身不是批准。
8. 检查目标、系列和范围，再点 Approve。查看发布历史和实际 Grafana 数据，最后正常停止并检查残留。

自动化浏览器应按 origin 处理 HTTP 认证，不要把 Dashboard 的 Basic 头广播给
Grafana。真实 source/model 记录和凭据只保留在受控的本地证据区，不进入 Git。

## 真实链路必验项

1. 从真实 provider 只读采集限定范围，核对身份、字段、成员集合、完整性和当前来源。
2. 从实际页面调用已安装 AIB 和真实模型，取得有效的摘要与编辑候选；不能以模型连通性或固定回复代替。
3. 人工检查事实和业务结果，完成编辑、Save、Finalize 和重开；图表流程须由模型实际调用工具，经显式审批发布到隔离目标。
4. 验证上下文切换、会话保持、重复请求、失败恢复、正常停止及无本次进程残留。
5. 分别记录外部调用耗时和用户端总等待；既有本机性能 PASS 不代表真实模型总耗时合格。

每项结果绑定双方源码、wheel、模型和实际数据范围。自动化浏览器验收与用户亲自试用
分别记录，不互相冒充；未运行或受阻项不标记 PASS。

## 当前契约

| Surface | 当前职责 | 可观察结果 |
| --- | --- | --- |
| `metrics.catalog` | 读取 profile 与 chart recipe catalog | 不泄漏 provider secret/native query |
| `metrics.chart_workflow` | 校验 chart intent、render config、数据和发布目标 readiness | 返回 `draft_validated` 或 typed blocker，例如 `needs_metric_recipe` |
| `metrics.publish_chart` preview | 生成 Dashboard-owned preview bytes，并绑定 `preview_digest` | readiness 不满足时不创建 approval |
| `metrics.publish_chart` handler | 只消费 runtime approval 绑定的 preview bytes | 写入 `AiChartPublication`，保存 runtime `approval_id` 与 `tool_call_id` |
| `/api/ai-publish-history/` | JSON-only read API | 只读 `AiChartPublication`，不列旧 audit 推导记录 |
| Workbench publication history | 只读 UI 历史 | `details[data-workbench-publication-history]` 内显示发布记录 |

Workbench 稳定选择器：

- 打开历史控件：`details[data-workbench-publication-history] > summary`
- 历史刷新区域：`[data-workbench-publication-history-region]`
- 单条 approval id：`[data-approval-id="<approval_id>"] code[title="<approval_id>"]`

`Refresh` 是局部 htmx 刷新，使用 `hx-swap="outerHTML ignoreTitle:true"`，不得替换 AI iframe/session，也不得改页面 title。

## 人工验证重点

1. 触发一个 synthetic chart workflow，确认 unsupported series 不被静默改写。
2. 进入 runtime approval 流程，确认 pending approval 期间切换 range 会更新当前 session binding 的新 `ContextRef`；但已经开始的 run/approval 保留其原始 preview/range，批准后发布的仍是该原始 preview。
3. 人工批准后，确认 Grafana import 使用已批准 preview bytes。
4. 打开 Grafana 查询结果，确认 timeseries 至少有一个 time field；当前生成器将 `bucket_start` 声明为 `type: "timestamp"`，`timestampFormat: "2006-01-02"`。
5. 打开 Workbench，展开 `Publication history`，点击 `Refresh`，确认同一 `approval_id` 可见且 AI iframe identity 未变化。
6. 重复同一 `tool_call_id` 且已存在 matching publication row 时读取既有结果；若 Grafana import 成功但数据库确认丢失，可以用同一 approved bytes/uid 和 `overwrite: True` 有界重试。历史中同 uid supersession 最新行标记 latest。

不要断言模型回复的固定英文句子、旧 demo UID、旧 proof id 或旧自动 host action。模型可以用不同措辞解释同一 runtime approval 结果。

## 隔离测试命令

按 `docs/development/reporting-delivery.md` 的 no-dotenv 入口运行显式测试路径。
下面命令仅保留为历史 dev11 发布包示例，不是本轮b1b60f7 ownership packet 的可执行入口。
已消耗的资格包不得重跑；新的测试选择、解释器、profile 与预算应先获得各自准入。

```powershell
$reportingPython = 'D:\AIGC\d11-1128\venv\Scripts\python.exe'
$baseTemp = Join-Path 'D:\AIGC\d11-1128\temp' ('mdb2-publication-browser-' + [guid]::NewGuid().ToString('N'))
& $reportingPython -I -B scripts/validation/run_report_authoring_tests.py ai_host/tests/test_publication_browser_join.py -q --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function --basetemp $baseTemp
```

`pytest` 直接运行不是等价门禁，因为它会遗漏部分模块并加载开发设置。

原发布 packet 的历史证据记录在：

```text
openspec/changes/embed-ai-base-runtime-in-process/evidence/publication-packet-20261117.json
```

该文件记录当时 runtime approval + Grafana + Workbench history 的 synthetic 验证；
它不替代本页顶部的历史 dev10 回执或新的 dev11 真实链路验收，也不证明整个 Dashboard/AIB 项目已关闭。

## 当前安全边界

- 发布身份只来自 runtime `ToolApproval.approval_id`。
- `tool_call_id` 是幂等键；已有 matching publication row 时重复执行读取既有结果。若 import 成功但 App 记录未落库，恢复路径允许再次导入同一 approved bytes/uid，并以 `overwrite: True` 保持 Grafana 目标等价。
- handler 校验 `preview_digest`，digest mismatch 不得调用 Grafana。
- 数据变化导致 preview 失效时不得 import。
- denied/expired approval 不得调用 handler。
- publication history 只读 App-owned `AiChartPublication`。
- Chat 文本、模型输出、旧 audit event、旧 proof id、旧 demo approval prefix 都不是发布授权。

## 故障定位

| 现象 | 当前检查点 |
| --- | --- |
| Workflow not ready | 检查 `publish_readiness.status`、profile binding、provider facts 和 Grafana target |
| Grafana timeseries no data/time field | 检查 generated target columns；`bucket_start` 应是 `timestamp` |
| Workbench history看不到记录 | 检查 `/api/ai-publish-history/` JSON 与 `[data-workbench-publication-history-region]` |
| Refresh 后页面标题变化 | 检查 history refresh 是否保留 `ignoreTitle:true` |
| Stop 返回 `server_thread_alive` | 检查 Waitress active keepalive channels 是否被 drain/close |

## 非目标

- synthetic 自动回归不默认调用真实 provider/model；最终功能交付必须通过上面的真实链路验收。
- 不验证用户数据库或既有 Grafana 服务。
- 不以发布链路证明完整宿主资格或 Linux 部署通过。
- 不声明 9.4、10.2、10.3、10.4 完成。
