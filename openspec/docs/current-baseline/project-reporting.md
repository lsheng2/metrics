# 项目管理与报告

## 当前状态

Dashboard是后续项目管理与报告的产品入口。`project_management`是通用业务模块；
Chiplet不是生产代码中的固定项目。用户可以创建任意命名项目，并为阶段选择Jira scope或HSD-ES profile。

当前代码包含持久项目/阶段目录、本机CLI、经过认证的双语桌面表单、
连接/凭据服务、Jira内部采集与Git归档，以及已跑通合成业务链路的严格摘要接入切片。
各个已经通过的独立评审、实际候选、桌面验证和后续实施状态见
[唯一任务清单](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md)。
采集到HTML下载、显式Git定稿、重启与无变化复用已通过本机合成全栈验证。
富文本日常编辑、有界累计delta和显式AI辅助已通过限定本机合成资格；
已保存报告支持派生Markdown/Excel导出；整周/跨周及未定稿gap操作闭环已通过合成验收。
新精简模板与独立审计附件已实现并完成限定验证；
报告读取与按钮延迟已通过本机限定性能门槛，完整provider覆盖和正式运行仍未完成。
内部合成能力不等于真实来源或真实模型已经上线。

已实现本机 owned historical import 的 preview/apply/list/get/item/read-file 流程；
导入只写独立 `history_imports` 历史命名空间，英文与中文旧摘要均保持
`historical_only`，不改当前采集、accepted summary 或报告。
支持受限 segmented Jira 原始闭包，并拒绝隐藏/混合 item 字节越权与未验证的传递引用；
原生格式的合成来源已通过33项流程/恢复与12项source-bound owner资格，包含 singleton
baseline ticket、delta/source 与 evidence 绑定；原独立复核及P1复核已关闭。
这不代表真实迁移或完整旧格式兼容，旧 empty-ticket 证据仅留作历史。配置及恢复边界见
[历史导入操作说明](../../../docs/development/project-history-import.md)。

Dashboard当前消费的是manifest固定的embedded runtime，而不是AIB仓库HEAD。
Sample/RCA AppPackage与旧SoC/Query profile属于不同执行链，不能互相继承资格。
当前制品身份、多应用能力缺口和剩余native路径边界见
[消费者资格矩阵](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/consumer-qualification-matrix.md)；
该矩阵不表示完整产品或父级验收已经通过。

当前代码的摘要 profile 为 `metrics.project_summary@4`：必须完整读取主工单的字段、评论和历史，
且快照一致。附件正文不供应；关联工单正文仅可由当前独立summary-use consent显式选入一跳，
默认空选择不读取关联正文。主工单的附件/关联元数据仅当与
`BODY_NOT_REQUESTED` 状态及数量一致时，才允许继续分析。不可用、权限丢失、数量不符
或必需部分不完整仍拒绝。应用在报告消息中固定披露该范围，不依赖模型自行声明，
也不把未读正文伪装为已读。旧 v1/v2 请求、接受记录和回执不修改，不提供混合版本历史复用。
本机 `project_inputs list-attachments` / `grant-attachment` / `revoke-attachment`
可列出最新完整主工单采集中的附件元数据，并按精确 attachment ID 管理本地授权。
该授权独立于关联工单及模型 consent；不下载正文，不新增人口成员。
内部服务现支持显式、有界附件 binary custody，复用原 provider lease/session/budgets；
新旧 raw read 入口均检查当前授权，原 request 的未决采集不得自动重下。
本机 `capture-attachment` / `read-attachment-file` 已接入真实默认组合；
Windows 输出固定物理父目录，exclusive/no-overwrite，不采用附件 filename 构造路径。
当前权限贯穿文件发布；普通 raw-page 入口也拒绝跨 capture 的 binary hash 别名。
输出 leaf 的创建句柄持续持有至最终权限检查与清理，rename/delete 复用该句柄，
不使用路径身份检查后再 unlink；失败清理期间父目录仍保持固定。
H1–H6 本机合成资格已通过，仍待 focused parent review；保护、AIB、外部资格与
人工验收是独立门槛，不代表完整主题或真实部署已经完成。
附件正文不进入模型、主工单人口或正文解析。参数、CAS/replay 与当前来源边界见
[补充输入授权](supplemental-input-grants.md#primary-attachment-metadata-authority)。
四类输出引用数组只接受证据 ID 格式；模型不得以说明文字或方括号引用代替 ID。
schema 的格式检查不代替应用对真实引用成员、原文、负责人和来源绑定的校验。

真实模型执行中的 `queued/running` 保持可观察状态，即使派发确定性尚未落定；
应用继续读取同一 run，不重新提交。成功结果仍须派发已确认并通过 schema 与业务校验。
未知终态不能接受，原始期限和输入大小限制保持不变。轮询按原截止时间运行，
不再以持久记录的16条名额限制观察次数；重复观察不重复写入，有界账本另保留
权威终态结算出口。记录已满或查询为空都不允许重新提交。

2026-11-07另完成用户授权的限定真实Jira三日演示：两个会议日实际采集、人工编辑和
本地定稿，中间一天停会。16份既有note及富文本/来源状态完整继承，12个发布原文件
通过读取校验。实际采集日和演示会议日期分开记录；没有启用真实模型或默认live runtime，
不代替完整provider/部署资格。中文图文手册、保密边界与本地成果入口见
[Daily Standup实景手册](../../../docs/onboarding/daily-standup-real-demo.zh.md)。

### 报告读取性能

2026-11-06本机诊断发现：语言切换POST只用0.005秒，返回工作台的GET用39.602秒。
另一轮profile显示169次串行Git进程累计约27.9秒，草稿、定稿与采集列表重复读取并验证
归档。它不是AI翻译耗时，也不能据此推定是代理、安全软件或磁盘故障。

当前实现采用模块内查询/命令分离、请求级固定Git快照、原生批量对象读取和同packet
完整校验复用。草稿与操作记录的本地独立读取最多四个并发任务，Git调用保持串行。
没有跨请求TTL权限缓存、持久索引或AI Base接口修改，原数据Git仍为发布权威。

工作台定稿行只提供实际显示的manifest和commit，不计算隐藏的checkout诊断；
可见采集状态和旧公开publication接口仍按原语义核验工作树。准备、预览、重新准备和
Save成功路径不预加载无关历史；失败页保留原命令、日期、基线和未应用输入。
Save依然不是Finalize，旧页面的缓存不能绕过锁内revision/hash检查。

2026-11-07隔离合成数据的正式20样本：S0工作台p95 2.876s、首请求3.860s，
基线预览p95 2.573s；100份报告、每稿5修订和3票的S1页20为p95 4.105s。
连续20次Save到修订43为p95 1.839s。这是本机限定证据，不是生产SLA。
实际浏览器已验证人工note/颜色/加粗/高亮保存重开、复制、HTML下载和手机布局；
用户授权新建验证空间后，10次真实Ego切换均完整显示目标语言与五个列表，
点击到内容就绪p95为3.101s，达到3.5s门槛；所有样本保留，冻结数据未改变。
本机性能与正式部署资格不同。证据及收口状态见
[交付回执](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/performance-delivery.md)、
[执行计划](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/performance-execution.md)
和[任务](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md)。

### 历史演示与当前验证入口

2026-11-06验收使用真实Django/worker、Git、安装SDK0.2.0a1和Base HTTP，
Jira响应与模型输出均为明确的合成内容。首日三次派发产生三份已接受摘要，
随后六个会议日期均复用；编辑、补全、保存和导出不产生新的模型调用。
模板、逐日颜色/正文、保存冲突、正常重启、跨周seed和未定稿gap均有实际证据，
最终重读七份发布的42个原文件hash一致。详见
[整周交付回执](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/week-delivery.md)。
原单票演示仍作为[历史证据](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/manual-workflow-delivery.json)保留，
不再用旧`.venv`启动迁移后的报告代码。

资格测试服务已正常停止。历史数据根
`D:\AIGC\scrum_dashboard_validation\full-stack\aa2fb399-4557-4342-b725-8de2dab91aba` 中的HTML位于
`evidence/canonical/20261030/report.html`和`evidence/canonical/20261102/report.html`。
这些发布文件保持不变，但旧环境与旧运行清单不能用于验证迁移后的代码。
当前候选由`ai_host/runtime_artifact.json`固定；按
[开发验证指南](../../../docs/development/reporting-delivery.md#served-runtime-join)
新建受控数据目录，经`serve`和loopback假模型运行、重启、只读恢复及正常停止。
当前摘要与报告辅助联调不等于旧整周验收已自动转移到新候选；完整资格仍由MDB-2账本记录。

该验证入口不是正式安装器。
旧项目配置Demo、真实数据库和正式定时任务没有在本轮迁移或启用。
旧模板继续保留原始摘要与详细审计表。新建模板时优先选择“精简每日站会”或
“精简每周站会”，正文使用有效notes与AR，完整审计通过独立附件获取。
报告读取和日常按钮已完成上述限定优化；正式环境仍需部署后验证，不能把本机结果当生产SLA。

## 产品目标与分工

目标是帮助每日站会持续了解指定阶段内的每个工单：问题是什么、最新状态/阻塞、
下一行动与负责人及其来源证据，而不是只提供图表或聊天。
应用负责范围、采集、原文历史、累计delta、候选校验和报告；AI Base负责受控AI计算。
未变化且摘要有效时不调用模型。候选通过系统校验不等于人工采纳：
未采纳叙述不会成为下一次模型输入的可信基线；候选revision仍独立递增并用于CAS。
`read_analysis_trust`验证持久候选及独立采纳记录后返回`system_validated`或`human_adopted`，
不相信模型自报的可信度。`adopt_analysis`要求当前owner、candidate revision/content hash
以及当前capture一致，向原Git归档追加采纳记录，不改写候选；已认证的精确旧采纳重放不写入，
也不会把最新可信基线回退到旧候选。新写入与prepare/accept共用stage写锁，竞争返回已有的
`ARCHIVE_BUSY`。较新的未采纳候选仍推进候选CAS，但不替换最后人工采纳的基线。
历史请求按其原始基线重建、验证与重放，不改写历史字节，也不追认为人工采纳。
`read_analysis_review(actor, project_id, stage_id, summary_id)`提供只读审核投影：
`AnalysisReview`包含候选ID、revision、source key、capture ID、canonical candidate SHA256、
当前信任级别、原候选及原输入证据。先验证owner，再读取并验证历史合同和持久记录；
损坏记录不作为可审核候选返回。返回的候选/证据与存储隔离，读取不产生采纳记录。
提交采纳时使用该投影的revision/hash，不从HTML、用户改写文字或模型原始JSON排版反推摘要。
运行结果中的“审核 AI 摘要”链接打开候选审核页，展示系统校验/人工采纳状态、行动负责人
依据、完整候选和原始证据。读取不采纳；点击“采纳当前确切版本”才提交该版本的revision/hash。
页面与提交均校验owner，POST要求CSRF且拒绝额外/重复业务字段；内容或来源已变更时返回409，
应重新打开当前候选，不自动重试。已采纳后隐藏采纳按钮；精确重放不重复写入。
这是可选审核入口，不给保存/发布增加强制确认，也不把人工采纳变成事实准确的保证。
中英文切换保留审核页，业务输出和证据保留原文；展开完整内容时长文本自动换行。
该界面的合成原生Git及浏览器流程验证不替代owner人工验收，整个恢复/排空联调仍独立待验。
终态运行的未决任务可经`ProjectRunService.recover_attempt`恢复观察，参数包含原operation、
attempt和`expected_revision`。服务先验证owner、revision、任务归属和已派发记录，再由
注入的摘要能力按历史合同观察原key；不重开运行、不创建任务，也不延长原执行期限。
恢复调用仍有独立的30秒外部等待窗口；已有取消意图继续有效。
若运行取消已经持久化、但后续attempt取消写入失败，恢复先补记该取消意图；
补记失败则明确拒绝，不能把缺失的attempt记录当作允许接纳内容的依据。
晚到终态会被持久记录，但过期内容仍拒绝接收；查询为空仍是不确定，不能解除风险。
终态运行条目中的“查询 AI 执行结果”
按钮以owner/CSRF/revision约束的POST调用此能力；只读运行环境隐藏按钮且拒绝调用。
观察结果在原运行历史之外单独展示，明确未知、逾期或未接纳，不把恢复等同于重新运行。
及时完成且通过业务校验的摘要提供审核链接；原运行记录保持不变。
revision是隐藏的并发控制字段，而非让用户编辑的业务输入；每个条目表单不重复生成字段ID。
Profile定义与校验器由共享的`project_management.profiles`能力管理，公开入口为
`app/api/ai_profiles.py`。历史读取按持久化的ID、version、definition hash和
output-schema hash选择不可变定义，不能用当前版本替代。默认注册为summary v4、
authoring v1；不可变summary v3保留给历史读取/重放，不能再派发未claim的v3 intent。
空选择v4输入包含`supplemental: []`，v3原始序列化不变。同一capture上的
v3→显式v4可以推进真实语义revision；旧人工采纳narrative不改标为v4，
新输入重建primary evidence并保留CAS，旧接受记录先按原合同验证再重放。
显式v4服务可注入`supplemental_inputs`并传入零或一个`supplemental_uses`。
当前权限覆盖原始输入与继承基线，而非仅看输出引用；claim/accept在Project→archive
权限边界内检查，模型调用不持有DB事务。只读审核不等于持久化或secondary-AI授权；
报告公共写入口及原始引用材料准入会拒绝补充依赖。summary-only CLI已接入；
普通与本地宿主在factory之前持有receiver binding，实际旧store升级仍须维护证据，
详见[补充输入边界](supplemental-input-grants.md)。
升级须保留已准入版本，不能原地覆盖。未知版本或hash
不匹配明确拒绝；新summary intent与历史读取使用同一支持目录，不依赖进程缓存。
完整业务背景、从旧独立实现转向Dashboard/基座的原因和API需求映射，
见[基座handoff第0节](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/ai-base-review-handoff.md)。
这些是后续交付目标，不扩大上文W1的已实现范围。

## 数据与范围

- Project是用户业务容器；Provider Profile是连接/来源/映射配置，两者不同。
- 一个Project可以有多个Stage；每个Stage保存一份不可变来源定义。
- Jira Stage要求已启用scope与显式profile绑定，不接受相似名称或兼容推断。
- HSD-ES Stage使用自己的saved-query profile，不要求伪造一个Jira scope。
- Stage保存来源endpoint、query/reference和版本hash，不保存profile凭据。
- Dashboard范围编辑后，旧Stage保持不变，查询显示`source_changed`；采用新规则须新建Stage key。
- 来源归档/删除后Stage显示`unavailable`，不会级联删除项目和阶段。
- 这只是本地来源配置快照，不是已完成的成员枚举/评论抓取或运行许可。
- HSD-ES saved query的远端定义仍要在采集阶段按授权复核；本地hash不能证明远端从未变化。

## 本机CLI

从Dashboard根使用本项目`.venv/Scripts/python.exe`。
安装时需要应用新migration；本次开发验证仅使用测试数据库，未迁移用户已有`db.sqlite3`。
正式迁移前应完成正常数据库备份/部署确认，不能将测试库通过当正式数据已升级。

```powershell
$python = Join-Path (Get-Location) '.venv/Scripts/python.exe'
& $python manage.py project_catalog --help
& $python manage.py project_catalog create --key alpha --name "Alpha Project"
& $python manage.py project_catalog list --limit 50 --offset 0
```

`show <project-uuid>`、`archive <project-uuid>`使用create/list返回的UUID。
`add-stage <project-uuid> --key release-1 --name "Release 1" --profile-id <configured-profile>`
创建阶段；Jira额外提供`--scope-id <positive-id>`，HSD-ES不提供scope-id。
这些占位符是操作说明，不是可直接执行的实例。没有预置Chiplet或默认Jira范围。

同key/name重复create返回原项目。Stage的key/name/selection/descriptor完全相同时重复请求返回原阶段；
不同定义返回`STAGE_RULE_IMMUTABLE`。重复archive不产生新审计事件。
归档后仍可查询，不能新增Stage；目前没有编辑Stage、硬删除或恢复归档命令。

success输出JSON：`schema_version=1`、`result`和`error=null`。
业务错误以Django标准`CommandError:`前缀后的安全JSON输出到stderr并非零退出。
参数解析错误沿用Django argparse；数据库/程序内部异常不是业务成功。

## 权限边界

W1 CLI固定使用可信的`local_operator`，不接受`--actor`、token、原始descriptor或HTTP调用。
公共Python API要求传入由可信调用层提供的ProjectActor，并按owner隔离Project。
ProjectActor本身不是认证凭证；浏览器不能提交任意subject。
项目页面使用既有Basic Auth成功验证的账号，默认owner为`basic:<username>`。
未配置或未通过认证的请求不能访问项目页面，即使旧Dashboard页面允许匿名访问。
所有写入保留Django CSRF校验；其他owner的项目返回404，不泄露项目内容。

`METRICS_PROJECT_LOCAL_OPERATOR_USERNAME`默认留空。操作员显式配置某个精确账号名后，
只有该已验证账号映射到`local_operator`并能访问CLI创建的项目；不自动选择首个账号。
更改映射会改变访问关系，但不重写旧项目owner或历史。

创建、查询和归档项目只读本地source配置，不发起Jira/HSD/模型网络调用。
API每次返回来源状态而不自动重新抓取或修改已冻结记录。

## 桌面项目页面

入口为`/projects/`，部署了路径前缀时沿用该前缀。现有Scope Library和Provider Setup
仍负责来源配置；项目页面不创建第二套连接设置，也不自动测试真实上游。

1. 使用已配置的Dashboard账号进入Projects，创建项目key和名称。
2. 在详情页填写阶段key/名称，选择已明确绑定的Jira scope或HSD-ES profile。
3. 预览来源endpoint、查询和定义hash，确认后创建不可变阶段。
4. 来源变化、禁用或删除不会覆盖阶段；详情页显示当前来源状态。
5. 归档需要显式确认；归档后历史阶段仍可读，新增阶段被拒绝。

预览保存在服务器的Django DB session中，绑定owner/project，最多有效600秒。
确认时重新检查来源hash；来源漂移、过期、错误项目或身份均不能创建阶段。
本功能拒绝signed-cookie session等未支持的后端，不把浏览器保存的内容当批准记录。
切换语言不会确认阶段；从确认页返回项目详情时保留有效的服务器端草稿。

English/简体中文来自Django gettext静态资源。语言选择、页面`lang`、表单及来源状态标签
一致；项目名称、阶段key、查询、hash和业务记录不翻译、不重算。
现有其他Dashboard页面尚未宣称全部本地化。LLM翻译仍是未来独立展示层。
阶段工作台已接入报告编辑、显式定稿和手动运行控件；运行按钮需要显式启动的受信runtime。
打开页面不启动采集或模型。

### HTML报告工作台

2026-11-04作者层已用Milkdown替代过渡textarea编辑，报告叙述与备注在正文就地修改，
工单事实保持只读；不要求用户另找编辑器Agent。
富文本、保存恢复、浏览器复制与整周作者工作流已有合成验收；Outlook接收端仍未验证，
接口及交接清单见[编辑器handoff](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/rich-text-editor-handoff.md)。

报告以可复制到邮件正文的HTML为主，提供每日站会和按日横向对比模板。
已有的阶段工作台列出真实归档采集、草稿和定稿记录，可从已保存来源创建草稿，
编辑会议注释和叙述字段，保存后预览、复制或下载。最后由用户明确选择是否定稿
并提交独立数据Git。实际Ego桌面已完成运行、下载和显式定稿；
新作者层和浏览器复制有独立验证；Outlook粘贴不由浏览器证据代替。
旧的项目/阶段配置Demo不会自动升级到这些源码。

列表每页20条并保留采集游标；过多记录明确拒绝，不把截断结果或Git故障显示为空列表。
只有阶段archive目录确实不存在才算尚未建档：显示Run，GET不创建文件。已存在的目录在打开前
未通过路径或身份校验（如空目录或`ARCHIVE_IDENTITY_MISMATCH`）时，`ReportQueryService.workspace()`
返回`REPORT_ARTIFACT_INVALID`：页面以400显示“Report artifact is invalid.”，不显示Run、不创建文件，
也不当作缺失报告或空工作台；存储不可用或不支持读取仍返回`REPORT_STORAGE_UNAVAILABLE`。
保存支持多条注释，未显式删除的旧注释会保留。Copy与Finalize仅作用于精确已保存修订，
有未保存修改时禁用；切换界面语言不会悄悄丢弃或保存这些修改。
定稿确认显示实际注册的数据archive UUID、项目和阶段，不暴露路径或让用户输入remote。
中断定稿使用原命令恢复；已定稿版本只能创建关联新修订，旧版本继续可下载。

模板只决定展示，不改变范围或触发模型。生成的业务内容保持英文，原文和人工注释
按原语言保留并标明来源。人工修改不覆盖Jira事实、已接受摘要或模型原content/hash。
草稿保存不提交最终报告；复制不等于发送邮件或发布，未提交草稿不替代上次正式站会基线。
定稿保留原始快照、模板版本、人工修改和最终HTML字节；再次修改产生新版本，不覆盖旧版。
原始采集与摘要仍按原有规则及时归档，不等人工定稿。不会自动push到remote。

复制目标是带格式的完整正文，而不是HTML源码。App提供编辑控件，导出的邮件HTML
不含编辑脚本/控件，使用独立样式和静态表格。用户已通过2026-11-02截图确认验收目标：
Windows Outlook `1.2026.1020.100`，Client `20261023003.06`，
WebView2 `156.0.4314.50 (Stable)`。版本信息已明确，但实际粘贴验收尚未执行；
不能仅凭截图或Chrome剪贴板成功承诺Outlook格式保真。执行时记录实际版本及HTML撰写模式，
不保存Session ID，也不扩大为所有邮件客户端的测试矩阵。
详细API、存储/恢复和实施边界见
[HTML报告设计](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/html-report-authoring.md)，
测试场景见[HTML报告验收](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/html-report-validation.md)。
已保存报告支持Markdown/Excel派生导出；Excel是文本表格，颜色以HTML/JSON为准。
离线HTML修改回导仍不在当前范围。

#### 最新作者层设计与当前差距

2026-11-03用户进一步确认：只需要所见即所得，不需要Markdown源码模式；
仅输入`#ID`自动补全，无裸ID/URL/快捷键/按钮触发；并要求用户能自由创建报告模板，
由人工或显式AI填写。完整提案见
[Report Authoring V2](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-authoring-v2.md)，
[接口与版本](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-authoring-contracts.md)、
[错误矩阵](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-completion.md)。

当前支持内置daily/weekly模板，以及项目内可视化用户模板库。
业务层管理不可变模板版本、可填槽和受保护数据区；用户不编写Django/Jinja或Markdown源码。
旧`ReportEdit.text`继续按纯文本解释，新作者草稿使用中立富文本fragment。
取消源码UI不取消Markdown导出，HTML仍是邮件主产物。2026-11-03用户已授权在main实施作者层。
schema2 standalone后端已通过专项测试、独立评审及真实临时Git闭环；
模板库人工填写、固定富文本预览和连续性矩阵页面已通过专项HTTP/桌面Chrome及独立评审。
每日准备已接入页面、CLI和原运行器，并完成两天组合验证与限定独立评审；
显式AI填写已通过限定合成资格，详见
[交付回执](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/assist-delivery.md)；完整工作周也已完成独立合成验收。
编辑器现已接入固定Milkdown7.23.0，正文中的叙述/备注可就地编辑，来源事实保持只读。
颜色、高亮、格式链接、任务/表格/代码块、原生撤销和保存重开已通过专项桌面Chrome测试。
网络结果不确定时重试原保存命令，较新的本地输入继续保留；离页/语言切换须明确处理
未保存内容。作者层、`#ID`补全、模板与连续性编辑流程已独立复查，整周JOIN结果见本文开头。
补全只接受正文中明确输入的`#ID`，按Stage的provider和已固定完整成员范围查询；
三种候选为链接ID、加title、再加`@owner`。方向键/Enter、Esc、IME和原生撤销有专项测试。
默认真实读取关闭；生产补全工厂目前接入Jira reader，HSDES正式reader与现场资格仍待补齐。
Jira也必须单独配置经验证的资格。范围外不发上游请求，
权限/身份/时间/额度/旧响应失败不改正文。补全是单票只读，不调用AI或改变来源快照。

Projects -> Report templates提供空白、daily/weekly起始模板、复制、版本保存和归档。
模板设计器可添加固定富文本、填写槽和受控来源块；不能提交任意HTML/CSS或执行代码。
缺少必需来源块的模板可保存为未就绪版本，但不能用于创建报告。
报告固定完整模板快照，后续模板改版/归档不会改动旧报告；归档后禁止新选择。
必填槽可暂时清空保存，但未填完不能Finalize。模板保存失败或版本冲突保留本地内容；
响应丢失重试原请求，保存期间新增的本地内容仍保持未保存状态。

公共`create_authored`可明确选择内置daily/weekly version2或精确用户模板revision/hash，
`save_authored`保存中立富文本、服务端作者时间和revision/hash-CAS。
历史version1模板字节/hash不变，旧草稿首次显式作者保存才升级为version2；
旧保存接口不能把新草稿降回纯文本。空正文和仅颜色修改均保留为修订。
schema2仍使用原六文件定稿和Git writer；恢复前校验完整packet及选中修订hash，
读取历史原文件不重新渲染。后端现在也支持经服务器prepared seed创建的连续日报；
普通浏览器不能上传历史context。补全收据按当前scope proof/身份和唯一引用link验证，
AI收据在Save时核验独立authoring候选，不复用summary结果冒充作者填写。

#### 连续性编辑

用户随后确认的具体报告形态见
[报告连续性架构](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-continuity.md)。
连续性后端已通过三日/跨周临时Git链、重复保存、基线冲突、纠错和周视图专项验证及
独立复查。矩阵页面支持当前日note/AR/常驻备注编辑、手动分组与移行、显式系列/周报选择、
只读历史和关联纠错，并通过合成桌面验证。DAILY按钮已有人工和刷新浏览器链证据，
两天实际生成/编辑/补全继承/颜色/归档/同日重放链、整周及跨周合成验收已通过；
这些合成资格不是正式provider/model或无人值守运行资格。

- 一票一行，AR/AR?独立，日期后的`ww45.1(Fixed):`状态只来自当次Jira/HSDES快照。
  人工/AI叙述不改状态，历史无状态快照时不倒填。
- 模板管理组序/初始顺序，同系列已有票位置稳定、新票追加；状态变化不自动挪行。
- 同周累积notes；继承用户已定稿的有效正文、删除结果、文字颜色、高亮与链接，
  不重放原AI文本。fragment v2保存、服务层继承及浏览器整周保真已有对应证据。
- 换周默认带每票最近一次确认更新、全部未结束AR/未确认建议和常驻备注。
  原日期/状态/格式保留，新周另加新note；完整旧周可读，不把精简展示当成删除。
- Source capture、accepted summary、正式作者报告是三种基线，不能由同一last-run代替。
  只有用户明确Finalize且数据Git确认后，才推进下一日报的editorial baseline。
- 默认通过“生成今日草稿”按钮选择日期、模板和基线。Save只保存，切周/GET只读取。
  前日未定稿先提示处理；明确选择旧正式基线继续时记录gap，不丢原稿。
- 定时准备是W7的延后资格，默认关闭；启用后调用同一准备服务和同日去重，
  不自动定稿、发送或回写工单。停机错过不补造日报。

#### 工单没有变化的一天

源内容是否变化与AI摘要是否可用分别判断。最近正式日报和本次所选采集都有完整观察，
且同一工单的source hash相同时，即使采用`manual_only`、从未生成摘要或旧摘要不可用，
source_state仍为unchanged。新采集属于所选会议日期时显示`No source change`；
重复使用同一capture显示`Source not refreshed; using saved capture`，采集日期与会议
日期不同显示`Source date differs from meeting date`。比较不是实时查询或对未采集时段的承诺。
原始source hash及采集完整性规则不变；摘要跨版本复用仍须通过原来的完整链检查。

例如第二天没有源变化、也没有新人工note时，精简正文为：

```text
ww45.1(In Analysis): Previous human note. AR: @owner follow up.
ww45.2(In Analysis): No source change
```

第二行是系统观察，不是AI或人工note。编辑器显示只读提示和空的今日编辑槽；
中文界面提示为“来源未变化”，正式报告继续输出英文。用户填写并保存后，今日note
替代该观察行；显式保存为空的note也不会恢复已删除的AI内容。旧note、颜色、链接、
原日期和结构化未结束AR保持不变。过期/未刷新/来源不确定提示不能被人工note隐藏。
后来有新接受的摘要可以独立生成初稿，但不冒充工单变化。

首次完整采集尚未填写显示`Initial source; note pending`；源确实变化而尚无新note时
显示`Source changed; note pending`。采集不完整、来源缺失和没有可比基线分别显示
`Source incomplete`、`Source unavailable`、`Source comparison unavailable`。
这三种不确定性即使已有人工note也保留，不得把无法验证写成“没有变化”。

v1/v2作者上下文、旧定稿文件和下载字节不迁移或反写。旧`pending`但有source hash的
观察来自当时“先完整性检查、后摘要读取”的路径，可用于新日报比较；不完整或无hash
的旧观察不可用作相等证明。完整当前观察定稿后，可成为下一次的比较基线。
接口和验证边界见[源观察实施包](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/source-observation.md)。

#### 会议历史和行动项

新生成的作者上下文为v3：当天观察单独授权当前note编辑，历史观察仅用于只读展示和比较。
同周保留各次真实会议，即使某天只有“来源未变化”，也不会从下一天累计正文消失。
跨周保留每票最近观察、最近确认note和未结束AR；当前scope为零票时，会议日期仍存在，
已移出的历史行和待收尾AR继续显示。重新进入scope的票保留原行和上次观察，
不会仅因为中途不在范围内就把旧AI摘要再次变成“今日初稿”。

在每票的“添加行动项”中明确填写AR正文和负责人。负责人可以暂不指定；手写`AR:`或
`@名字`只是普通正文，不会创建任务或发通知。人工AR可改负责人、填解决说明后完成/
取消，并显式重新打开；它独立于普通note跨日跨周保留。源摘要带来的AR保留来源证据，
不能把人工改派冒充原工单负责人。报告中的负责人也不代表已经验证其provider账号。

每票的“会议讨论”可选择未确认、已讨论、未讨论、已确认无新增。生成、保存或定稿
都不自动代表每张票已讨论；次日和刷新后的来源需要新的确认。页面和报告分别显示
来源完整性、AI摘要可用数、当天note数和讨论确认数，不再把无AI摘要等同于未填报告。
来源截止时间始终可见，补录会议日期不改变实际采集时间。

#### 未保存编辑恢复

编辑器在修改后约1.5秒、持续输入最长约10秒尝试写入恢复记录。界面显示成功回执时间
才表示该次内容已被服务器收到；离线、写入失败或回执后继续输入的内容不保证恢复。
恢复记录包含受限的富文本和待提交命令，独立于Save修订及Finalize，不会自动生成日报。
每稿最多四个独立标签页记录、每条1MiB；七天后不再允许直接恢复。

Save前等待本页已发出的恢复写入结束，再尝试保护包含原保存命令的最新恢复记录；
Save期间暂停本页定时恢复写入。恢复写入明确拒绝时仍允许Save，但不提供恢复保证。
恢复响应不明时，当前编辑器实例阻止继续Save并保留输入和原命令；超时不代表服务器
已停止写入。此保护不保证其他标签页或重新挂载后的未知请求已排空。

关闭浏览器或重启PC后，重新打开原稿选择“恢复”。只有服务器修订、来源和模板完全匹配
时才能恢复成未保存编辑，随后仍需显式Save。服务器已经保存了更新修订或已经定稿时，
恢复按钮不可用，可以下载记录手工核对；不会自动把旧内容覆盖回去。
丢失Save响应时保留原命令身份，不自动生成另一个Save。成功Save只清理本次客户端已确认
的恢复记录，不清除其他标签页或较新记录。敏感正文不写浏览器localStorage。

以上功能不修改原v1/v2或已定稿字节，也不增加AI调用。
当前接口、限制和验证见[站会工作流增强](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/standup-user-workflow.md)。

#### 停会与恢复

阶段报告工作台的“会议日历”支持选择一个日期或连续日期范围，标记停会或撤销停会。
日历区分“未记录”“已停会”和“已有报告任务”；没有日报不等于会议已经取消。
日期按系列时区解释，范围包含明确选中的全部日期，不推测哪些日期是工作日。

停会仅记录人工确认的会议安排，不采集工单、不调用AI、不创建空日报或提交数据Git，
也不推进source、accepted summary或editorial基线。撤销停会只恢复生成资格，不补造会议。
已有准备意图、草稿或定稿的日期不能直接覆盖成停会；整个日期范围拒绝，其他日期不变。
未定稿草稿继续通过原来的gap确认处理，不能借停会丢弃人工内容。

恢复时选择真实会议日期及来源，沿用最近一次实际定稿，不要求它是昨天或上周五。
同周保持累计notes；跨一周或多周仍携带最近有效note、未结束AR和启用跨周保留的常驻备注，
原日期、来源状态、删除结果、颜色和链接不变。中间没有会议的日期不产生虚构更新。
最新ticket状态只来自本次明确选择的source capture；长空档不能用旧值冒充新采集。

恢复后的草稿会冻结“Standups skipped”说明，HTML、纯文本、Markdown/Excel和审计文件
都使用同一份快照。后来撤销停会不会反写既有草稿或定稿。整个空周可从会议日历查看，
但生成weekly view仍需选择真实daily publications，不创建虚构的空周报告。

停会记录按命令幂等及日历/系列版本CAS保存；冲突保留输入，需刷新后再提交。
归档读取超时、存储不可用或Git不支持有界读取返回`REPORT_STORAGE_UNAVAILABLE`（503），
不误报为产物损坏；审计链或产物校验失败仍返回400。恢复POST已成功而随后GET失败时，
恢复记录不会回滚：先刷新原日期区间确认状态，API调用方可重放原命令与原载荷。
恢复命令不以前置的全量日历查询作为准入条件，但仍验证权限、归档身份、审计链和CAS；
停会仍在写锁内检查占用。查询期间审计修订变化返回409，创建中的草稿只按已验证的
创建意图保守占用日期，不把未发布记录当成可用报告。不可变文件以不覆盖已有目标的
重命名发布，保持原有硬链接、符号链接及reparse拒绝规则；不自动修复可疑历史文件。
请求阶段、失败证据及回归入口见[会议日历排障](../../../docs/development/report-meeting-diagnostics.md)。
单次最多62天，查询和冻结窗口最多366天，原因最多240字符，每系列最多1,000条变更。
数据库migration `0004_report_meeting_changes`与报告源码一起部署；开发测试仅使用隔离数据库。
接口、并发准入和验收范围见[停会实施包](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/meeting-skips.md)。

#### 手动准备入口

Stage Reports顶部选择报告系列、会议日期和兼容模板版本，先Preview baseline，再选择
Saved capture或Refresh source。采集选项显示UTC截止时间和短ID，来源表保留完整ID与时间。
这些信息通过只读`list_capture_metadata`查询原manifest，旧`list_captures`回执与归档字节不变。
默认Manual only；具备运行和分析能力时可以显式选Changed items。界面禁用不可用的新选择，
服务端在识别已有请求之后检查新工作能力，不因短暂离线阻断既有请求的安全重放。

首次预览不会初始化stage归档。首次明确生成并通过权限、系列、基线和能力校验后，
应用才初始化已配置的数据归档并保留准备意图，再交由原worker采集；没有新的后台队列。
同一会议再次生成返回原工作和实际选择，不创建第二次采集/推理；不同选择明确列为未应用。
未定稿的前序草稿有可打开的链接，必须先定稿或逐项确认跳过，原稿不会被删除。

准备详情显示当前运行/草稿修订、原始及替换关系。对非finalizing且已结束的准备，可以显式
重建为另一个候选；旧人工文字、空值、颜色和链接按已核验规则继承，不匹配内容会提示核对，
不能默认为无损成功。重建仍受该准备绑定的系列策略及兼容模板限制，不自动改绑策略。
已定稿报告只允许关联纠错，不能把历史纠错说成新来源刷新；从已发布页面进入该操作。
定稿同时检查已保存的revision、准备内容绑定、当前有效准备和正式baseline；
刷新准备的内容hash与完整存档hash分别核验，不要求这两个不同含义的值相等。
已被替代的草稿仍保留可读，但不能冒充当前准备完成定稿。

CLI使用同一准备服务。`project_run preview`返回系列策略hash和正式baseline引用，
`prepare`要求显式`--expected-series-policy-hash`，非初始基线还要提供其publication ID、
manifest hash和commit。`--source-mode saved_capture --analysis-mode manual_only`不依赖
嵌入运行时；`--source-mode refresh --execute-local`使用已配置的同一worker同步执行。
`reprepare`要求原准备ID及精确operation/draft修订。`start/status/cancel/resume`保持原格式；
CLI身份仍为可信`local_operator`，不允许通过参数伪造浏览器用户。

```powershell
$reportingPython = 'D:\AIGC\temp\aib2-lanes\dashboard-stream-cleanup-20261117-01\venv\Scripts\python.exe'
& $reportingPython manage.py project_run preview $ProjectId $StageId --series-id $SeriesId --meeting-date 2026-10-26 --template-id $TemplateId --template-revision 1 --template-revision-hash $TemplateHash
```

以上运行命令只用于已明确配置的环境，不是测试入口；开发验证必须使用
[隔离、no-dotenv验证方式](../../../docs/development/reporting-delivery.md)。
上例是显式会议日期，不会改变系统时钟、工单时间或执行deadline；来源截止时间独立记录，
不能把当前采集冒充该历史日期的真实来源。本轮验证只使用隔离合成数据，没有执行生产数据库
迁移、正式调度、真实来源/付费模型调用或发送。

用户编辑和`#ID`补全属于草稿富文本界面。HTML预览尚可回草稿修改；
最终HTML是静态只读归档，纠错创建关联新草稿，不原地覆盖。
Markdown/plain不承担颜色恢复，Excel按受验证能力导出；JSON/HTML保留完整格式。
格式/历史/保存不完整时明确失败，不能用静默降纯文本制造成功。

#### 下载和导出

**精简正文与完整审计。** 模板库的“精简每日站会 / Concise daily standup”和
“精简每周站会 / Concise weekly standup”是新建报告的首选。
每张票一行，正文列为Ticket、Updates、AR；Updates按原日期累计有效人工/已接受内容，
状态前缀来自provider，未结束AR与常驻备注保留，显式空白不恢复原AI句子。
简短coverage仍显示partial/pending和已知限制，不因精简隐藏未处理票。
用户可添加固定内容或填写槽；编辑器Save会保留精简呈现版本。

旧模板不自动升级，旧HTML不重新渲染。新模板使用schema2的
`presentation_profile="standup/1"`和`template-document/2`；
未设置profile的旧版本继续使用`template-document/1`及原hash规则。
切换报告系列默认模板须显式保存新系列策略版本，不能只改本地模板选择。

定稿页面的导出菜单增加“完整审计附件（ZIP）”。它包含该次定稿的六个原始文件、
可读`audit.html`和`audit-manifest.json`校验清单。附件独立于精简正文，不调用模型、
来源、Save或Finalize，不修改Git历史；同一原稿重复下载的字节稳定。
正文HTML/plain/Markdown/Excel和复制仍基于保存/定稿版本。草稿不提供审计ZIP，
因为尚未形成不可变publication；有未保存修改时仍禁止复制/定稿与草稿导出。
附件缺失、损坏、无权限或超过32 MiB上限会明确失败，不返回截断包。

实现接口和版本边界见[呈现设计](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/standup-presentation.md)，
实际资格与限制见[呈现交付](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/presentation-delivery.md)。

HTML和纯文本下载读取已保存修订；已发布报告读取原六文件中的原始字节。
新的“导出”控件提供Markdown和Excel文本表格。它们是有明确来源hash及
`report-derived/1`版本的派生文件，不添加或改写旧publication，也不调用模型或刷新工单。
已发布导出只转换已验证的原HTML，不调用新模板renderer重建历史。

Markdown保留工单行、链接、文字格式及单元格内逐日换行，不承诺颜色/高亮。
Excel保留表格行列、单元格换行、完整报告文字和Links清单；单元格单一链接可点击。
Excel首版不保留富文本颜色/高亮/混合字形，Information页和导出描述明确标注，
不能用它恢复原编辑器内容。公式形状的文字保持字符串，数字型ticket ID不变成数值。

源HTML最多16MiB，派生文件最多32MiB，最多64表、100000单元格/文本行。
Excel单元格超过32767个UTF-16单元或包含XML非法控制字符时拒绝，绝不截断。
Markdown嵌套表及不支持结构明确失败；原HTML仍可下载。
未保存、保存中或保存结果未确认时新导出控件不可用，成功保存后使用确认的修订。
这不改变原HTML下载的回退用途。库缺失只影响新导出，手工编辑和原下载继续可用。

实际接口和资格见[导出合同](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/export-execution.md)
及[交付回执](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/export-delivery.md)。
浏览器Clipboard API的HTML/纯文本读回已验证，不等于Outlook接收端已通过。

已完成的端到端验收覆盖人工增删/着色/补全、保存重开、定稿和新周继承；
独立ASSIST样例覆盖AI候选采纳、人工改动和翌日来源保留。
完整RA67合成工作周每天source内容固定、人工note/颜色不同，已保留每日截图、
原报告/hash与调用计数。确切范围见本文开头和整周交付回执，不代表真实来源已经上线。
合成开发验证不启用正式调度、读取新真实工单或调用付费模型。

“不在scope”的默认含义是“不在该报告pinned capture的完整成员快照中”；
缺少完整性证明时提示未确认而不是范围外，不查询全站来区分错ID和别的项目工单。
已知成员上游404统一提示不存在或当前账号无权访问，owner未指派只禁用第三种格式。
新查询不修改来源快照；最新字段附独立观察时间。Jira由Stage scope/profile路由，
HSDES直接由Stage的saved-query profile路由，不伪造Jira scope。

AI填写是单独的候选操作，不是模板渲染或生成报告的默认副作用。
手工编辑不依赖嵌入运行时；候选先审阅再保存，继续沿原显式定稿/Git/权限边界。
应用自有`metrics.report_authoring@1`与`metrics.project_summary@4`使用同一宿主的
typed task-run端口，但分别验证自己的输入、输出与接受规则；合成资格不是正式模型资格。
当前接线与限定证据见[开发验证指南](../../../docs/development/reporting-delivery.md#assist-validation)；
[ASSIST合同](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/assist-execution.md)保留业务接受规则的历史依据。
原模板设计器backlog只提升为受控block/slot模板库；任意脚本/CSS/像素布局引擎仍非本次范围。

#### 显式AI辅助

先保存草稿并选择当前可编辑正文，再打开AI assist，填写要求并显式Generate。
浮窗显示候选，Apply只做一次可撤销的本地替换；Save才接受来源，Finalize才推进正式日报基线。
此按钮与`#ID`只读补全是不同操作；编辑、模板、补全、保存和渲染不请求模型。
模板`ai_optional`槽、当前日note及允许的叙述/备注目标可申请候选；
历史note、固定来源数据、源状态、行序和AR跟踪状态不可由AI改写。

- 生成期间改文字、颜色或选择位置会使旧候选不可覆盖当前目标。原文不会因失败而丢失。
- 未保存的修改必须先保存；AI不可用或profile缺失时，手工编辑和保存仍可使用。
- 关闭浮窗/刷新页面不取消运行。重开可以读取原候选或按原key查询未确认请求，不自动重新生成。
- Reject / cancel先记录本地拒绝；晚到结果不能应用。未确认远端结束时仍显示原请求状态。
- 到原期限或观察次数上限，停止自动观察，不重置key、deadline或费用。
  未确认执行结束前不建立竞争请求；仍可继续手工编辑。
- Apply后尚未保存就手改时，临时AI凭证被清除，按人工内容保存。已保存的AI内容再被人工修改，
  则保留其AI来源引用并标注人工修改；归档和翌日继承使用最终有效富文本，不重放原候选。

`manage.py serve`经候选准入后托管嵌入运行时。服务端配置
`METRICS_AI_MODEL_BASE_URL`、`METRICS_AI_MODEL_NAME`与`METRICS_AI_MODEL_API_KEY`，
并启用`METRICS_PROJECT_RUN_ENABLED`，由现有组合根安装项目运行时。
`build_report_assist_service`取得该运行时的task-run端口与主体解析器，
加载应用自有`metrics.report_authoring@1`；不接受另一个客户端工厂或旧后端授权记录。
浏览器不能提交endpoint、token或profile。未配置模型、运行时不可用或authoring档案
缺失/损坏时不能生成AI候选，手工草稿编辑与保存仍可使用。

### 内部报告数据读取

报告源查询已完成专项验证与独立代码评审；其范围和证据记录在当前任务入口。
内部入口是`project_management.app.api.reports.ReportSourceReader`及
`CaptureArchiveService.read_report_material`，只读取固定Git提交中的完整成员范围、
当前事实和经过重新核验的已接受摘要，不创建草稿或发起模型调用。
详情/摘要未齐的成员保留为pending；不完整成员枚举拒绝生成貌似完整的清单。
来源hash与coverage分开检查，原摘要时间和RunResult hash保持不变。

目前该查询只支持最新capture的初始报告投影；跨天基线、历史publication选择由后续
报告/增量接口逐步接入，不能把初始投影当作完整多日增量。
该读取接口已用于上文的合成全栈验收，不代表多日或真实来源资格。
精确边界与来源见[源码查询实施包](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/html-source-packet.md)。

内部`ReportRenderer`现已提供`daily-standup/1`与`weekly-timeline/1`模板、
独立HTML正文/文件和纯文本输出。源字段、人工编辑显示和模板依赖哈希已通过专项与
独立评审，渲染不调用Jira/模型或写Git。周视图只展示传入的已验证日期资料，
不会制造历史；资料缺失有明确状态。模板已接入编辑页面和定稿流程，
合成单日下载/定稿已验收，实际Outlook粘贴仍待编辑器联调。

内部`ReportDraftService`现提供create/get/save/render：草稿存在独立数据目录的runtime，
每次保存保留修订和服务端作者/时间，命令重放保持原修订；重复/过期窗口不能覆盖新编辑。
保存不提交Git，渲染携带实际revision_hash。中断修订可从完整意图恢复，历史修订会验证
原命令/哈希链。该服务已通过专项与独立评审，并已接入用户编辑页面；
新采集/分析的手动运行入口已通过合成服务闭环，富文本前端独立交付。

内部定稿接口现已支持`finalize_and_commit`、`resume_finalization`、
`get_publication`和`read_artifact(format="html"|"plain_text")`。
显式定稿先保留完整六文件字节及原命令/修订绑定，再通过原有stage Git写入器提交；
查询失败不当作“未提交”，旧窗口修订与来源变化拒绝，提交恢复不重新渲染或调用模型。
原稿、各次人工修订和最终文件保留，公开下载仅返回HTML/纯文本原字节。
这些API和对应Web路由已通过专项、独立复查及合成浏览器下载/定稿验证；
它们不代表Outlook或真实模型资格。

### 内部取消接口

`SummaryAnalysisService.cancel`先将取消意图写入原attempt归档，再查询原key或取消
已核验的原run。尚未派发时不创建运行时任务。取消意图与派发/接受共享原有写锁，
能阻止新派发和迟到结果接受；已经接受的历史摘要不被撤销。
正常观察上限仍为16，取消有独立保留槽，控制网络调用共用10秒预算。
远端停止无法确认时保持unknown，不假称退款或进程已经停止，也不换新key重派。
保存的取消回执绑定独立核验的run ID，不能以响应自身的ID作为校验依据。
采集支持逐页检查取消并保留已捕获的部分原文。以上为内部服务能力，
不代表网页运行入口、原生崩溃恢复或真实后端取消资格已经完成。

### 内部手动运行器

`project_management.app.api.project_runs`提供`ProjectRunService`和
`ProjectRunWorker`。MDB-2 正在将调用方迁入进程内运行时；已有测试只证明其记录的
切片，不代表 Dashboard 页面、AI pane 与审批发布的联合验收已完成。

一次手动运行以 schema 3 保存原请求、项目/阶段/操作者、宿主主体、精确任务档案、
截止时间和采集预算。旧 active operation 格式被拒绝，不做兼容读取或就地迁移。
同一命令重放使用原操作，不重新分配capture/attempt或延长期限。事件日志在独立
数据目录的`runtime/operations`中，完整准入记录hash与逐次事件链分别核验。
状态文件缺失可只读投影，损坏记录、非法状态变化和过期推理明确拒绝。
实际archive配额始终有效；状态事件、投影和active标记先做联合准入。

Worker调用既有采集、分析和草稿服务。无变化来源复用原接受摘要；未覆盖成员保持pending，
不因缺数据判为关闭，也不因模型unknown换新key重试。取消与分析准备/派发/接受共享
归档写锁下的检查，取消经同步任务端口并共享剩余控制预算。提交结果不确定时只用
原请求 lookup，不以再次 start 代替查询。恢复保留逐票的attempt及
已接受摘要；终态只能重放，不能继续增加修订。

摘要 Worker 对 queued/running 的观察按原操作与原 attempt 中较早的 deadline 结束，
不以固定轮询次数替代时间预算；每次等待最多一秒，并检查取消。单次执行同时使用
单调时钟上限，墙钟后退不能延长已建立的等待预算。重复的相同 snapshot 不再重复写入
观察账本；原始请求、key 和 deadline 不变，不改变编辑器 AI authoring 的独立观察策略。
同一个剩余预算函数传入摘要service，在每次start/lookup/get/result前重新计算；
宿主端口使用剩余值与原30秒调用上限的较小值。等待超时保留unknown，不等于执行终态，
也不授权再次start。结果返回后仍检查观察预算和原执行期限，再进入接受栅栏。
独立恢复观察使用单次30秒预算，允许在执行期限之后保存终态证据，但不能接受过期内容；
取消保留原10秒控制上限，并受调用者传入的更短观察预算限制。这里限定的是Runtime I/O
等待，不承诺所有本地Git读取、记账和函数返回都具有硬实时截止保证。
已有16/17条的历史账本保留原字节，并可追加一个独立、不可变的权威终态结算记录。
重复结算不写入；过期或capture已变化时可保存执行终态，但不能接受该内容。
历史观察通过同一Git head批量读取，不延长取消控制预算。满账本仍按原key查询；
找不到运行记录或未取得权威终态时保持unknown/未决，不新增观察记录，也不重新派发。
重复或已达持久化预算的非终态观察只反馈本次状态，原始持久证据保留；
这不意味着风险解除，终态结算仍必须有权威证明。
运行只产生明确版本的草稿，不自动定稿、发送邮件、push或启用定时。

### 显式宿主

`manage.py serve --host 127.0.0.1 --port <port>`组合 Django 与单个嵌入式运行时，
在项目运行功能启用时注入同步 task-run 端口并启动一个串行 worker。
普通`runserver`、模块导入和页面GET都不会启动它。原生运行结束会输出结构化
`project_runtime_stopped`记录；启动/服务/清理失败、worker未退出或有未决工作均返回非零。
`project_run`提供status以及显式本地执行的start/cancel/resume命令，复用同一套业务服务。

启动恢复先有界读取持久操作，再按执行锁和原修订处理；它不会自动重派推理。
新建阶段的页面可在尚无archive时显示Run，而不通过GET创建目录或Git。
状态轮询更新状态、逐票结果、草稿链接及取消/恢复控件，终态停止轮询。
运行状态页使用本地专用脚本，不依赖旧页面仅有的HTMX fallback自动解释定时属性。
每次仅一个只读请求；读取失败保留最后观察值并显示不可用提示，不自动重交任务。
原运行产出的修订链接与最新编辑器分开；较新的定稿不会把旧草稿误标为final。

默认`METRICS_PROJECT_RUN_ENABLED=false`。组合根显式注入 task-run 端口与宿主主体解析器，
不再通过旧工厂设置或 execution mode 选择后端。本地 CLI 在显式执行期间持有独立
运行时上下文；清理失败输出错误 JSON 后以 3 退出。功能开关和凭据配置都不等于
真实 provider/model 的验收授权。浏览历史运行不依赖 AI 可用，也不创建 provider 客户端。
可重复的合成启动/停止命令与实际结果见本文开头的已验证演示。

部署需要既有Django session表和project_management migration。本次只迁移专属合成测试库，
未升级用户已有数据库；正式数据备份、部署和手动报告仍属于后续步骤。

## 当前模块

### 固定列表审批与采集

`project_management.app.api.provider_lists`提供显式组装的工作簿检查、审批预览、
确认与已存列表读取接口。固定列表通过下述本机CLI审批，再使用既有provider lease与archive采集；
没有列表上传页面、新后台任务或独立采集运行时。CLI是显式应用装配入口，
文件helper仍受普通模块依赖检查。合成验证不授予真实provider/model或生产数据操作权限。

审批绑定原始工作簿字节、解析策略、原始行及完整有序身份。离线数字ID不伪造
已验证principal或显示key；Jira key通过既有B resolver解析。应用还核对B回执的
profile/provider/endpoint与原始安全配置，拒绝同URL认证配置切换造成的错绑定。
HSD在线仍在凭据访问前拒绝，既有解析器和provider校验权威不重复实现。

默认B装配位于`container.py`，业务服务通过注入端口使用它；没有增加PM到
provider实现的反向依赖。列表、Stage、audit和revision使用同一ORM事务，
metadata/population读取不加载工作簿BLOB。已有存储selection的JSON布局保持不变；
这不表示所有CLI/HTTP序列化字节都不变。已确认命令在项目归档、工作簿或配置丢失后，
仍可无来源IO地返回原Stage，不新增revision/audit；冲突命令和其他owner/project仍被拒绝。
审计失败和提交时配置漂移会回滚；独立连接的等价/冲突确认最终保留一个不可变winner，
不会遗留孤立list、额外audit或revision。此证明限于共享测试库，不代表文件持久化或崩溃恢复。
目录解析使用`resolve(actor, project_id, selection)`，固定列表分支读取已验证的owner绑定
metadata，不使用调用方提供的hash或当前registry代替已批准内容。descriptor只保存list ID、
approval/population hash与count，可承载500个长ID而不把成员列表塞进query。
工作簿BLOB损坏只阻止原文件取回；approval超限、重算hash的篡改或Stage关联损坏会被拒绝，
项目详情仅将该Stage标记为`unavailable`，健康Stage仍可读取。
`current`只表示列表完整，不代表provider已获准访问。

来源能力由公共纯函数`project_management.app.api.supports_capture_query_kind`判断：
`jql`、`saved_query`、`frozen_work_items`为支持的kind，未知类型不支持。
kind支持是必要条件，不是provider资格或权限。固定Jira使用既有per-ID GET和实际
LIGHT_FIELDS记录，不进行search/JQL扩展。HSD或缺少adapter在凭据前返回
`PART_CONTRACT_UNQUALIFIED`，不会用虚假的False工作台能力替代实际准入。
原owner reader提供完整population并验证Stage/项目/hash关联，不接受调用方成员列表。
同一provider/endpoint/stable-ID只出现于真实marker或显式missing之一；显示key不是身份权威。
403/404可记录missing，其他错误保留原拒绝；ID错误或缺少updated为`PROVIDER_RECORD_INVALID`。
离线审批的principal=None保持不可变；首次已验证采集使用既有`source_resolution/first.json`
绑定，后续principal/source不一致在归档写入前拒绝。配置检查沿用原resolver及owner registry-loader，
不切换到全局默认配置或其他凭据。完成时重读metadata/profile并在同一session、deadline和预算内
重复principal与全部轻量marker；漂移、missing/denied或耗尽预算均不能完成。

coverage complete/count N表示完整批准population，而非所有当前数据完整。
缺失或详情额度不足以`CAPTURE_DETAILS_PENDING`封存partial，保留完整membership、
有效快照和原始失败证据，不伪造删除/关闭/缺失快照。worker仍在partial receipt处停止：
`RUN_CAPTURE_UNCERTAIN`，无model dispatch或draft-ready。仅固定列表的
`CAPTURE_DETAILS_PENDING`允许当前完整一致且未变化的item在验证原accepted material后返回
`no_work`；缺失item不能借用旧快照，变化/无baseline的item不能新分析，最终绑定失败
（例如`SOURCE_UNSTABLE`、`PRINCIPAL_CHANGED`）不能借此复用。dispatch/accept仍要求完整来源。

运行提交/恢复、refresh、summary、completion和assist保留各操作自己的准入，
不以共享写入入口一刀切禁用本地功能。普通取消保留原attempt/request/principal/profile/key：
原调用预算耗尽时持久化`cancel_requested`与timeout观察，不等于已取消。
只有观察到settled canceled快照才报告canceled；后续同attempt恢复使用独立观察预算，
不会续期原调用或task deadline，也不会再次start。
archive初始化、series/policy配置和历史读取仍可用；没有可用capture时，
saved-capture/manual请求仍返回`REPORT_SOURCE_CHANGED`，不会伪造采集结果。

工作台从已验证owner的Stage取得`source_capture_supported`、`refresh_supported`、
`ai_supported`，与运行时是否就绪分开显示。固定列表三个kind事实为True，
不区分provider资格；实际操作仍受owner、CSRF、运行时及provider准入约束。
表单错误回显保留能力事实和已选source/analysis值，不将输入错误变成来源不支持。
动态/JQL来源保留原有refresh与AI选择行为。
普通表单经CSRF解析后复用`request.POST`，避免重读multipart流；64KiB请求限制仍保留。

旧C5“所有固定列表拒绝”的阶段合同已由2026-12-08批准的D继承替代，
只退休批准表中三个完整测试函数；C1–C4/shared support/SUMMARY保持不变。
旧C5浏览器证据不代表新候选资格。本轮后端与合成HTTP已验证；新候选I3浏览器和单次
独立delta review仍待完成。真实provider/model、用户数据库迁移及全产品人工验收仍单独授权。

#### 本机列表CLI

`project_lists`固定使用受信任的`local_operator`身份，复用公共列表服务，
不接受actor、descriptor、URL或token参数。输入只接受普通本地文件；
拒绝UNC、设备、Windows网络映射盘、reparse叶子及祖先、超限文件和
检查/打开/读取间的对象替换或变更。文件字节上限为512KiB。

```powershell
& $python manage.py project_lists inspect --project-id $ProjectId --profile-id $ProfileId --file $Workbook
& $python manage.py project_lists preview --project-id $ProjectId --profile-id $ProfileId --file $Workbook --sheet Scope --column B --first-row 2
& $python manage.py project_lists confirm-stage --project-id $ProjectId --profile-id $ProfileId --file $Workbook --sheet Scope --column B --first-row 2 --key release --name Release --source-sha256 $SourceHash --approval-hash $ApprovalHash
```

确认使用preview返回的source和approval hash；修改文件或解析选择后须重新preview。
Jira key需要显式`--online-resolve --deadline-at <UTC ISO8601>`；
离线数字ID不读取凭据。在线解析沿用一个provider预算/session。
`--max-requests`、`--max-download-bytes`、`--max-response-bytes`、
`--max-items`只能降低受信任构造参数的限制，零、负数或提高限制均拒绝。
默认分别为256、256MiB、16MiB、500；items同时约束成员和解析器条目数，
既有100 details限制不变。降低items会进入审批投影，preview与新确认应一致。

精确确认重放先由服务核对owner及原定义，不读取当前文件或配置；
项目归档、文件/配置丢失、已过期在线deadline不会阻止重放，
但命令语法仍须有效。重放返回原Stage，不新增列表、revision或audit。
输出为`schema_version:1`的result/error JSON；错误不回显路径、凭据或provider原文。
本机确认不是来源访问、固定成员采集、模型调用或日常运行的授权。

`0005_project_frozen_list`只在隔离合成测试库中迁移，未迁移用户数据库。
精确接口与实施边界见[列表审批契约](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/provider-list-approval.md)。

| 位置 | 职责 |
| --- | --- |
| `project_management/app/api` | 公共Project API |
| `app/domain` | 通用DTO、校验、项目操作与来源漂移判断 |
| `app/spi` | source catalog和repository协议 |
| `out/dashboard_scope_catalog.py` | 消费现有bug_metrics公共API，翻译Jira/HSD来源定义 |
| `out/orm_repository.py` | owner过滤、事务、唯一键和原子审计 |
| `models.py`、`models_provider_lists.py`、`migrations` | Project、Stage、Audit、不可变列表，外部来源无级联外键 |
| `management/commands/project_catalog.py` | 真实本机调用入口 |
| `ui_web/project_access.py` | 已验证HTTP身份到ProjectActor映射 |
| `ui_web/facades/project_management.py`及项目views/forms | 只调用公共Project API的桌面工作流 |
| `ui_web/templates/projects`、`ui_web/locale` | 双语界面与可分发的静态gettext资源 |

本地Stage不是AI Base workspace/chat session。后续strict Task API与交互Chat分开；
AI候选由业务接受服务校验证据/owner/英文后再发布，不能把模型成功当报告成功。

## 验证与限制

W1测试覆盖 arbitrary projects、owner隔离、归档、同key幂等、source漂移、HSD/Jira选择、
secret canary、写失败、CLI及来源删除后的历史读取。测试数据为合成例子，不读取企业工单。
最终执行结果和未决门禁以tasks中的当前入口为准。
W2验证包含CSRF、owner隔离、预览失效、错误输入、locale和专属测试库守卫。
Ego桌面验证保留在本地`.tmp/project-reporting-w2/browser/`，不将合成UI结果当真实来源或报告资格。
相关方案见[design](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/design.md)和
[capability delta](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/specs/project-reporting/spec.md)。

## 接入状态与演进资料

统一 `provider_access` 的诊断入口和内部采集API已经实现；
默认生产配置中的capture/operation仍未启用，专属演示runtime只运行合成白名单。
当前边界见[Provider采集](provider-capture.md)和[Git归档](capture-archives.md)。
首次完整输入、无变化复用及有界累计delta已贯通，完整大输入/来源能力与正式资格仍未完成。
连接解析与本机`provider_credentials`采用代码已实现，完整门禁状态见任务清单；
操作与限制见[Provider连接与凭据](provider-credentials.md)，尚未采用用户真实凭据。
当前运行时接入以 [MDB-2 设计](../../changes/embed-ai-base-runtime-in-process/design.md)
和[开发验证指南](../../../docs/development/reporting-delivery.md)为准。
以下资料用于追溯此前的接入设计与迁移讨论，不代表当前接口或完成状态：

- [应用AI接入包](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/application-integration.md)：哪些CLI/prompt/schema必须有，哪些skill/connector只是可选交互。
- [Provider访问与凭据](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/provider-access.md)：复用Dashboard设置、显式站点绑定和受保护旧PAT采用，默认不复制token。
- [旧实现移植清单](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/migration-catalog.md)：MIG-01至19的来源、目标、测试及不能直接搬的依赖。
- [叶任务与验收](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/integration-execution.md)：W3-W7的API消费者、依赖、拒绝路径和原生资格。
- [基座公共增强请求](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/ai-base-enhancement-request.md)：历史能力请求、消费者影响与回归门槛讨论。
- [API演进与迁移记录](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/ai-api-evolution.md)：用户批准的API-EVO-01、breaking change记录格式及逐应用迁移要求。
- [AI Base review与增强handoff](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/ai-base-review-handoff.md)：项目背景、日常流程、转向原因、业务到API映射，以及提示词、其他应用影响和返回产物。
- [历史设计冻结回执与接入材料](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/ai-base-review-response.md)：保留FZ-01与BASE-A交付时的设计和schema证据，不作为当前嵌入运行时的配置或接口依据。

Dashboard 通过 `ai_host` 在自身进程内托管一个 AIB runtime，使用同源 AI pane
和 App-owned 同步 task-run 端口。候选 wheel 的精确版本、来源和 SHA256 由
[`ai_host/runtime_artifact.json`](../../../ai_host/runtime_artifact.json)固定并在使用前校验。
摘要和报告辅助分别引用 `metrics.project_summary@4` 与 `metrics.report_authoring@1`；
schema、instructions 和定义摘要由 `project_management/ai_profiles` 的应用档案提供。
这些应用策略不会变成其他 App 的默认策略。

Project run 的 schema-v3 请求记录保存原始主体、精确档案及定义摘要、配置模型身份和
运行时版本。缺少实际运行身份时拒绝 AI 准入，不以占位身份或旧接口继续执行。
历史业务发布保留原始字节；不支持的 active wire 格式明确报错，不静默转换。
当前开发环境与复验命令见[验证指南](../../../docs/development/reporting-delivery.md)。
候选消费通过不等于真实 provider/model 或全部部署姿态已经取得资格。

UI、worker 和 CLI 复用 ProviderAccessService，不直连 Jira 数据库，也不在认证失败后
尝试另一个 token。验证组合使用专用 provider 夹具与确定性模型，通过真实 `serve`
完成请求；旧架构的历史结果只保留在相应 change 的证据中。

## 严格摘要切片

内部入口为 `project_management.app.api.summary_analysis.SummaryAnalysisService`。
`prepare`只读获准归档并持久化原始attempt；`advance`通过同步 task-run 端口推进观察，
不会在丢回包后自动换 key 或再次提交。输入、派发声明、观察及 accepted summary 共用原有
Git归档、锁和空间占用配额，不另建一份attempt数据库。

当前切片支持首次完整输入、100版本/64证据/65536字节以内的累计delta与无变化复用。
累计输入从最后人工采纳摘要到目标采集保留中间版本；没有采纳时从完整来源链开始，
新增后删除或变更后恢复也不丢失；
接受版本递增，报告读取重新核验同一输入与前序接受记录。原始source hash不包含coverage，
所以每个保留版本都须另查完整性；partial/access-lost或中间A→B→A不能算无变化。
超长/超限多版本/未支持附件与依赖不会静默裁剪；完整索引、导入及大输入仍属后续W4/W5工作。
旧已接受尝试不阻断新输入；未决提交保留原key/deadline/预算，已验证终态才允许不同输入。
此前 HTTP 接入的有界增量证据保留在
[delta-core](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/delta-core.md)，不作为当前接口说明。
当前联合验证使用真实应用目录/归档、安装的 runtime 候选和确定性模型，
覆盖单次执行、重复观察及恢复后的复用；真实模型解读质量仍需单独资格。

接受前校验 runtime 原 snapshot/result 的主体、run、期限、精确 profile 及 hash，
再核对引用、引文、未确认负责人和源版本CAS。模型不生成本地input_hash，平台原content/hash
不改写。review-1的blockers/limitations是引用ID；历史字段值只作上下文，不能单独证明
当前明确下一负责人。当前基本文字检查也不等于已完成真实模型语言/内容质量资格。

联合验证使用显式的独立D盘数据根；代码、来源Git、模型运行库和验证回执分离。
W5.JOIN时期的`project_summary_join.py`已于2026-11-10删除；其`--resume-source`只复用尚无attempt的
合成采集检查点，从未代表原生Run冷恢复。当前联合资格验证使用`project_full_stack.py`，见
[验证指南](../../../docs/development/reporting-delivery.md)。
精确接口、源码移植范围、资格边界及历史命令见
[W5.JOIN实施包](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/early-ai-integration.md)。
手动Run按钮现已消费该切片并通过合成验证；定时任务、真实凭据采用及自动发布未启用。
