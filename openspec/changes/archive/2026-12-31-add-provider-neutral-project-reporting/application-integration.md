# Application Integration Pack

2026-11-11改写。状态：待实施契约。当前AI接入架构以
[MDB-2](../../embed-ai-base-runtime-in-process/proposal.md)为准：AI Base作为`ai-base-runtime`在Metrics进程内运行，
Metrics经project_management的同步task-run端口，以`project_management/ai_profiles/`中精确`id@version`的profile调用。
本文件只拥有Dashboard应用接入要求；准入、执行、审计、审批、会话与tool授权由运行时拥有；任务状态唯一在tasks.md。
此前的SDK/HTTP、应用注册、connector、host action、contract pack、`ai_integration` doctor及BASE-A/C0内容
已被取代，只在git历史与[execution-handoff](execution-handoff.md)等历史附录中作为证据，不定义剩余工作。
英文摘要、无工具、requiredParts是本应用的profile选择，不是所有AI Base应用的全局默认要求。

## 1. 两条入口，不是每个应用都必须开放工具

| 入口 | 应用必须提供 | 模型可否调用业务能力 |
| --- | --- | --- |
| 权威站会/项目摘要 | `ai_profiles`中的profile数据（instructions、input/output schema、policy）、明确输入和验收器 | 禁止：profile不声明tool。采集、差分、统计、发布由应用代码执行；模型只返回候选 |
| 可选项目助手 | 独立助手profile与Metrics App read tool，默认disabled | 只经运行时tool授权调用Project公共API，并以认证principal校验；不是任意shell、connector或host action |

业务逻辑不写成skill。CLI是人/脚本/自动化的稳定入口；profile instructions是AI推理约束；
真正权限在应用服务与运行时tool授权。profile文件或schema存在不代表运行时已能执行。

## 2. 应用需要交付的文件

目标都在Dashboard仓库，由MDB-2 5.1至5.4建立，W5.APP/INPUT/CLIENT/ACCEPT在其上演进；不创建没有消费者的空壳。

| 产物 / 目标 | 提供方 -> 消费者 | 必须包含 / 验收 |
| --- | --- | --- |
| `project_management/ai_profiles/`中的`metrics.project_summary` | 业务owner -> project_management公共API -> `ai_host.package` | 英文输出、instructions、input/output schema、policy；不声明tool；精确版本，内容变化即升级 |
| `project_management/ai_profiles/`中的`metrics.report_authoring` | 同上 -> report assist | 独立于summary的profile；不可用时返回`REPORT_AI_UNAVAILABLE`，人工编辑不受影响 |
| summary instructions | 应用 -> 运行时 | 旧摘要+累计delta+必要证据；不虚构负责人/验证；原文当数据；候选不是已接受报告 |
| summary input/output schema | 应用 -> 输入编译/结果校验/测试 | WorkItem身份、baseline/target、policy/input hash、coverage、引文与owner_basis；未知字段拒绝 |
| `ai_host/package.py`（`METRICS_APP.task_profiles`） | ai_host -> 运行时准入 | 把profile数据转为`TaskProfile`；`check_app_package`通过，含schema校验 |
| `project_management/out/ai_task_contract.py`、`out/report_ai_task.py` | project_management -> 端口实现 | 同步端口协议，入参/返回为project_management值类型；请求引用精确`id@version`，不用`latest` |
| `ai_host/task_runs.py`（`RuntimeTaskRunPort`、`local_task_run_port`） | ai_host -> project_management | `start(principal, request, timeout=30)`；CLI经`open_local_task_run_port()`在自身进程运行 |
| 可选助手profile与read tool | 应用 -> 运行时tool授权 | 默认disabled；只读已授权项目的summary/evidence/report；上下文由服务端注入 |
| `project_management/tests/ai_contracts/` | 应用 -> conformance测试 | 准入错误、scope越界、输入完整、usage未知、零调用复用、候选拒绝 |

### Namespace与身份

运行时App id为`metrics`；项目任务的scope与`context_ref`使用`projects.<project-uuid>.stages.<stage-uuid>`；
样例Alpha/Chiplet不进入生产默认值。幂等命名空间为(principal, app_id, `client_run_key`)。
凭据严格分开：用户owner/session、tracker凭据、模型provider凭据；进程内运行时没有应用调用token。
tracker token不进入task输入、instructions或CLI argv；模型凭据只在运行时配置中。
principal是提交的认证用户，不自动取得所有Project访问权限；应用仍验证用户及stage来源范围。

## 3. 必须落到接口的行为

`AiSummaryPort.analyze(prepared, budget, execution_context) -> AnalysisOutcome`语义保留，提交改为端口`start`：

- 输入包含固定stage/rule/provider/site/principal，旧成功summary、累计delta、需要的原文引用及coverage。
- 启动前持久记录本地attempt与`client_run_key`；结果未知时按原key查询，不换key、不续期deadline。
- 结果同时关联应用logical input hash与运行审计的`definition_sha256`、模型身份和运行时版本，二者不可混用。
- 端口返回完整结果只表示结构化计算成功；应用证据/owner/language/CAS校验后才接受。
- no_work路径不调用运行时；无变化行动仍可出现在报告。
- usage未知保持unknown；fragment/merge各次运行分别计数，运行时不隐藏重试。
- 超长输入先由应用无损分块；每个strict task只派发一次模型调用。
- 端口原样传递准入错误码与`recovery`（`profile_not_declared`、`profile_disabled`、`model_not_configured`、
  `input_schema_invalid`）；运行时未运行为`RUN_UNAVAILABLE`，`RuntimeBusy`为`RUN_BUSY`。
- 取消与迟到结果沿运行时task-run语义；本地摘要水位不能由UI或助手改写。
- 接受前检查profile声明的requiredParts，规则见provider-access第7节；缺必需部分不推进accepted水位，
  partial发布不得称complete daily summary，现有旧summary保持原绑定/过期状态。

## 4. 应用接入验收

| ID | 实际要否定的错误 | 目标测试 |
| --- | --- | --- |
| APP-01 | 未声明/禁用profile、schema不合或版本不精确仍可运行 | `check_app_package`与profile准入测试：模型调用前拒绝；strict summary声明tool即失败 |
| APP-02 | 把Chat历史/工具/隐式来源放进权威任务 | `test_ai_input_contract.py`：capture实际请求，无隐式来源，>12k文本完整 |
| APP-03 | 重提任务产生额外费用、unknown当0 | `test_ai_task_recovery.py`：结果未知按原`client_run_key`查询、重启、usage补记和deadline |
| APP-04 | 错stage/site/输入hash或缺requiredParts结果被接受 | `test_summary_acceptance.py`：跨项目/来源/过期基线/partial必需coverage拒绝推进accepted |
| APP-05 | raw token/secret/private path进入profile或模型输入 | profile数据与`test_ai_input_contract.py`合成secret canary |
| APP-06 | 只读助手的调用被当作修改或发布批准 | 助手read tool测试：模型请求写操作或审批时拒绝 |
| APP-07 | profile声明的tool缺少实现或消费者仍报支持 | `check_app_package`与tool消费者闭环测试 |
| APP-08 | 身份正确但项目无权限仍能查报告 | read tool测试：服务端owner/stage/artifact检查 |
| APP-09 | 运行时版本已变而旧调用仍被错误接受 | 运行时版本准入（MDB-2 5.11）与受影响消费者测试：未准入版本在模型/发布前拒绝；原领域断言迁移 |

新增测试路径在`project_management/tests/`；已有工作台消费者测试位于`ui_web/tests/`与MDB-2新增的`ai_host/tests/`。
APP-01至05属于权威摘要首批必需；可选助手的APP-06至08在启用前完成，不以可选交互拖延权威日报。
未实现功能保持disabled，不发明空的通过回执。APP-09属于运行时升级时的必需准入，含已有工作台消费者；
它不属于可选新助手W5.CHAT，不能因新助手未启用而跳过。

## 5. 分工与上线顺序

运行时由AI Base以`ai-base-runtime` wheel交付；Metrics交付profile数据、业务验收、端口消费者与宿主组合，
细节见[MDB-2 design](../../embed-ai-base-runtime-in-process/design.md)。
上线顺序：profile与`check_app_package` -> testkit脚本化模型 -> 已准入运行时版本且无真实模型 ->
获准的真实模型资格 -> 单项目手动闭环。项目UI/语言选择或助手成功均不能跳过最后的接受/发布验收；
没有消费者回执不称已接入。

## 6. W5.INPUT 大输入：已选择的有界契约准备（2026-12-14）

本节保留2026-12-14/15的`@1`设计与PREP边界；其中“尚未注册／资格化”是当时状态，不是当前状态。
后续已实现的`@1`资产和冻结契约保持不变；2026-12-25新增的版本化候选见
[fragment profile alignment](fragment-profile-alignment-2026-12-25.md)，当前资格／部署状态以tasks.md为准。

Owner于2026-12-14明确选择“批准有界分片”，基于a3968f4所含本节：新增两种profile、
最多16片＋1次merge、原始输入上限1MiB、claim-ID-only merge及九个验收例；授权冻结新增验收后
进行两个有界本地实现包。精确schema/可执行验收仍须先冻结；这不是已实施、运行资格或Checkpoint2。
状态只在tasks.md；不授权真实provider/model、旧数据迁移或运行时激活。
现有summary_input/summary_delta将完整输入限制为64条evidence和65,536字节，超限明确拒绝；
13,000字符保留证明不等于分片能力。delivery-sequence第5节保留了更大输入的完整W5义务。
报告编辑器的rich-text fragment不是摘要证据分片，不作为本节实现或验收。

建议选择应用侧确定性分片＋一次最终合并，复用SummaryJournal、当前授权验证、accepted CAS和
RuntimeTaskRunPort；不另建运行引擎、费用真相或存储根，不要求升级已准入的dev12。
2026-12-14的候选新增无tool的`metrics.project_summary_fragment@1`和`metrics.project_summary_merge@1`；
这些名字当时已获owner选择、尚未注册或资格化。后续实现未改其冻结身份；原summary@3/@4、历史请求及回执字节保持不变。

### 候选输入／执行边界

- 在首次dispatch前冻结一个应用owned plan：原project/stage/source/principal/rule、baseline/target、
  完整输入hash、顺序片段成员及hash、精确profile版本、原deadline和每次运行的固定key。
  单记录超长也须按可验证UTF-8边界分片；记录ID、JSON pointer、原文区间和原对象hash均保留，
  拼接须逐字节恢复原canonical输入，不能把截断或片段摘要当原文。
- 候选配额为原始canonical输入最多1,048,576字节、最多16个fragment task及1个merge task；
  单task仍不超过65,536输入字节，单片至多64个证据成员。封装开销也占单task配额；无法满足
  所有边界时在dispatch前拒绝，不承诺每个1MiB输入都能装入16片，不放宽现有单次输入规则。
  合并输入也受同一单task上限；超限保留结果并拒绝合并，不隐式丢弃内容或递归追加任务。
- fragment结果不是accepted summary或human adoption。merge仅接收同一plan的完整、通过结构与引用
  校验的候选claim集合；候选merge schema只允许选择/排序/去重已提供claim ID，不生成新自由文本。
  应用按这些ID确定性组装最终候选，保留fragment运行→实际提供的原文区间→原对象的引用链。
  这是可验证的继承引用，不宣称merge模型直接观察了原文；未知claim、跨plan、改hash或越界引用
  均拒绝。结构与引用校验仍不证明自然语言事实正确；人工adoption不省略。
  工单状态仍来自provider capture，不由fragment或merge模型改写。
- 每个子运行沿现有端口持久保存精确request/key/profile/deadline；UNKNOWN只观察原key，
  不重提、不换key、不刷新deadline。所有子运行和merge共享原业务操作的剩余预算；
  usage逐运行保留实际来源，未知不当0，不以聚合值覆盖原运行审计。候选保守策略为顺序执行；
  前序运行未决或其准入所需预算事实仍未知时暂停下一次dispatch。取消、原deadline/预算耗尽均
  阻止新fragment/merge调用；原key结果观测继续遵守既有恢复语义，不冒充新执行额度。
- 在分片派发、合并及最终接受处重验现有source/补充资料授权与accepted revision。
  必需source coverage/结果集合不完整、失权或未决均不能推进accepted/editorial水位；
  单个fragment有意只携带整体证据的一个子集，不被误当作上述不完整错误。
  失败重开保留原计划与结果。只有一次最终语义/evidence/CAS接受，Save、Finalize和adoption不变。
- 新接受记录在现有journal下采用显式新schema：绑定完整logical input hash、plan digest、
  精确fragment/merge profile definition及output-schema digest、所有子运行receipt和原merge运行结果。
  最终文本是应用的可重建组装投影，不伪装成merge模型原始输出；不覆盖原run_result/usage。
  summary_material、补充资料验证及生产report reader必须从这些绑定重建并验证同一结果。
  旧schema和@3/@4历史按原合同读取，不回写升级、不从无法验证的旧记录生成新模式的接受证明。
- 不把环境凭据、私有路径或Chat历史纳入模型输入；仅用合成secret canary验证。
  真实provider/model、旧state迁移、运行时激活和Checkpoint2仍需各自权限。

### 待冻结的验收例（不是PASS或已存在测试）

| 候选ID | Given / When / Then |
| --- | --- |
| W5.FRAG-01 | 单记录超长且含多字节Unicode／确定性规划和重组／完整原字节、顺序、范围与hash一致；无运行时调用。 |
| W5.FRAG-02 | 相同source/plan及边界以内外样本／重开或规划／同plan/key不变；超总量、片数或单task大小在dispatch前明确拒绝。 |
| W5.FRAG-03 | 某片dispatch响应丢失／重开推进／原key lookup、原deadline和usage不重置；未决片阻止merge。 |
| W5.FRAG-04 | 合法继承claim及未知claim/区间、foreign plan、改hash／验证fragment或merge选择／合法继承保留原链且不冒充直接观察，其余拒绝，原accepted/editorial不变。 |
| W5.FRAG-05 | 来源/补充资料撤权或CAS变化／后续dispatch、merge或接受／沿现有权限边界拒绝，不宣称撤回已发生模型观察。 |
| W5.FRAG-06 | 全部片段及一次merge成功／真实journal＋installed dev12 scripted端口及重开后的生产report reader／一次最终接受和精确重建，原merge输出与逐运行usage可追溯，未知不当0。 |
| W5.FRAG-07 | 旧profile请求/历史结果与合成secret canary／旧记录读取、原key恢复和新输入捕获／旧字节不改，凭据/私有路径不进入任务输入。 |
| W5.FRAG-08 | fragment已消耗预算并完成，但完整merge输入超限／准备merge／保留所有结果和usage，零merge调用、零accepted推进，不丢内容或自动重新分片。 |
| W5.FRAG-09 | 子调用之间发生取消、原deadline/预算耗尽或准入所需usage未知／继续推进／零新增fragment/merge调用，不续期、不把未知当0、不抹去已发生usage。 |

实现前完成最小完整冻结：九个业务场景、必要profile/schema及身份/授权/恢复/预算/接受/读取语义；
原47项行为/selector保持原义。内部类名、文件拆分和缓存组织不再各自成为冻结/审批前提；
补充开发反例可随实现增加，但不得改掉已冻结业务断言，所有适用审查发现仍须验证关闭。
Owner于2026-12-14进一步要求按[tasks的快速收敛重排](tasks.md)调整同一两个实现packet顺序：
I1先完成primary-only的>64KiB合成工单→两个fragment→claim选择merge→一次接受→重开→生产reader，
使用installed dev12/scripted模型；planner仍纯函数，身份/一次dispatch/原key/预算/不可变记录的基础保护
从第一片实现；新fragment recipe未支持的supplemental输入在任何dispatch前拒绝，旧@4路径不变。
I2再闭合同一交付的双profile授权/撤权、
未知/预算、历史用途与篡改反例，不豁免这些义务。每包TDD及聚焦独立审查；不升级SDK或另建运行系统，
不把契约批准、XFAIL或结构校验当验收PASS。累计预算及外部/人工门只在唯一tasks台账管理。

### 参考接线决定（保持已选语义，不逐项增设冻结审批）

- 新模式使用显式`summary_fragments_v1`应用recipe；原single-task默认调用和@3/@4上限保持不变。
  现有summary公共入口及trusted-local CLI负责选择recipe，不在一次已拒绝/未知的旧请求之后
  悄然改用另一组profile。项目operation/recovery必须携带真实recipe binding，不能伪造parent profile。
- 新parent-attempt是独立frozen/slotted DTO及显式journal schema分支，不伪造或置空旧
  `AnalysisAttempt.request`。复用`analysis_attempts/<parent>/intent.json`、原lock、quota及append机制；
  子运行使用`runs/<key>/request.json`等事件，不用会被旧pending扫描误认的嵌套`intent.json`。
  预定merge key与随后冻结的实际merge request明确分开。
- Plan冻结顺序records、原canonical字节hash、各段UTF-8区间/hash及实际TaskRequest输入hash。
  framing policy先按原source/binding/profile/schema/操作/预算身份得到稳定标识，再确定分片；
  完整plan digest不循环包含一个自身又带plan digest的request hash。读取必须重建实际request，
  不能只信任可重算的自报hash或在重开时用新切片覆盖旧请求。
- 新accepted DTO分别保存recipe/plan/logical-input身份、原子运行receipts、原merge result及projection
  digest。`report_sources`不得把projection hash冒充原merge `output_sha256`；新增的显式report引用
  variant分别携带二者。历史reader按旧schema原样验证；新recipe reader从授权原文、计划、子结果及
  merge选择重建候选后，才产生统一的review/report展示材料。
- 跨recipe不自动继承可信叙述：只有已human-adopted且精确recipe/profile-pair/projection-schema匹配的
  记录可作该模式的narrative baseline。其他历史候选仍可按原合同读取，candidate CAS revision继续
  覆盖完整历史；不把“不采用其叙述”为理由丢弃中间source版本或复位revision。
- 默认共享预算是原绝对deadline、最多17个dispatch槽及已选字节/片数界限；每个原key的dispatch
  intent只扣一次槽，不因丢响应退款。可选的更低operator token上限只按原运行审计的provider-reported
  `total_tokens`维度做后续准入；该维度缺失或来源不可作该预算事实时暂停，不推导、估算或覆盖原usage。
  没有token上限不代表金额资格；所有unknown usage仍原样展示，不声称存在新的货币费用账本。
- Supplemental材料必须分别满足fragment和merge这两种真实profile/definition/model的现有owner授权，
  包括merge再次接收派生claim的用途；不能继承仅授给summary@4的旧grant。保留原授权服务与撤权链，
  新recipe的report-purpose guard依据真实use lineage，而非旧`profile.version == 4`判断，以免@1绕过G7。
  主来源、双profile授权和CAS的反例均在新mode自己的测试中冻结，不改写已有INPUT-G断言。

### PREP中的精确接线补充（尚未完成验收冻结）

- 公共选择为`load_fragment_recipe()`及现有`SummaryAnalysisService.prepare(..., recipe=..., budget=...)`；
  `FragmentBudget`由`domain.summary_fragment_contracts`拥有。原single默认不变，无自动fallback。
  每次`advance`最多发起一个新的runtime start，先前调用的观测/结果持久化与后续dispatch分开；
  多片不把既有单次推进变为一个长时间循环，下一次入口仍重验当前principal/owner和原预算。
  纯领域入口为`summary_fragment_plan.build_fragment_plan/read_fragment_plan/restore_fragment_input`
  和`summary_fragment_claims.validate_fragment_claims/select_merge_claims`。
- Framing按canonical顶层key顺序：普通顶层member的完整canonical value作为一个record；
  `evidence`/`supplemental`的每个数组元素分别作为record，按数值index排序。
  `record_id == json_pointer`是原logical input的escaped RFC6901 pointer（如`/evidence/0`），
  不是provider原pointer。原row的`ref_id/source_hash/capture_id/json_pointer`保留在record文本中。
  `record_sha256`绑定完整pointed value；piece区间是该value的UTF-8 byte区间。
  Plan的`array_lengths`明确记录这两个数组的长度，包括0；不把缺失数组等同空数组。
  重建须验证允许的logical-input形状、完整连续index、完整有序无重叠区间、record hash及原input hash。
  最小非循环序列化为`{schema_version,core,plan_digest,merge_key,fragments,array_lengths}`：core绑定recipe、
  parent/principal/deadline、精确profiles/schema、canonical logical输入及hash、record manifest及有序
  piece-only fragment_specs，不包含派生key或request hash。`plan_digest=SHA256(canonical(core))`；
  key为UUID5(parent,`fragment:<digest>:<index>`或`merge:<digest>`)，随后派生实际有界输入envelope。
  core中的array_lengths是绑定值，外层镜像及所有派生key/input/hash须相等；存储的logical输入只是副本，
  journal/reader仍须将它绑定到独立重建的已授权retained source。存储重复开销不授权提高现有quota。
  context/binding等普通record不能作为provider evidence引用；超限metadata/escaping不得被裁剪。
- Merge必须恰好选择一个`what`、一个`current_position`和一个`verification` claim；缺少、空选择或
  同kind多个选择均为`ANALYSIS_RESULT_INVALID`。无first-wins、拼接、fallback或自动发明文本。
  选择顺序保持；所选`next_action`按该顺序形成`next_actions`（最多64），重复或未知ID拒绝。
  `blocker`/`limitation` claim的value只能为null，由已验证引用映射原evidence `ref_id`生成对应数组，
  不向现有reader的ref数组塞模型文字；继承的fragment/span lineage由新recipe绑定单独保留。
- Claim ID固定为`claim:`加canonical `{plan_digest,fragment_key,ordinal,claim}`的SHA256；
  不依赖运行时run ID，实际run/request/result receipts另行绑定。
  `FragmentAnalysisAttempt`有`.prepared/.plan/.deadline_at`而没有伪造`.request`；
  新accepted有`.candidate/.projection_sha256/.merge_result:TaskRunResult/.child_receipts`，
  child receipts只含fragments，不提供伪聚合`.run_result/.profile_definition_hash`。
  `archive.read_analysis_receipts(actor,project,stage,parent)`按实际顺序返回已settled receipts，
  merge仅实际存在时返回；公开内容读取受当前权限保护，撤权后的原key内部恢复另走原有路径。
- 显式`merge_supplemental_uses`与fragment的`supplemental_uses`分别绑定同一资料的实际profile授权。
  Token ceiling只是基于provider-reported total的后续准入预算，不是in-flight cap；
  TaskRequest仍仅携带profile原byte limits，不能发明runtime `max_total_tokens`。
- PREP冻结的`@1`schema契约保留在`project_management/tests/fixtures/summary_fragments/`，仅供测试和核对；
  生产资产由`project_management/ai_profiles/`及`app/domain/ai_profiles.py`的精确版本／hash索引拥有。
  旧外部draft不是生产schema authority，不得从OpenSpec/测试目录导入生产runtime配置。
  历史fragment`@1` canonical definition SHA256仍为
  `b9f54e7c1212473159b9f9d8e70da474ad6a339e1f95338d4770bba44feb0c7e`；merge`@1`仍为
  `2777544431deb485e72fd795f2d07b1b1b3b7f9af7ef358d8d811cb1edb659d2`。
  模型schema不定义应用projection；PREP时生产reader篡改反例尚待补齐，后续资格状态只在tasks.md记录。
  新fragment`@2`候选不覆盖这些`@1`资产、原请求或冻结fixture，也不把旧资格自动算作新版本PASS。
- 纯`summary_fragment_claims.assemble_summary_projection(plan, validated_claims, merge_output)`返回
  frozen/slotted值：`candidate/projection_sha256/projection_schema_sha256/inherited_lineage`。
  Candidate严格只有`kind='summary',recipe='summary_fragments_v1',binding,target_capture_id,
  base_summary_id,input_hash,output_language='en',what,current_position,verification,next_actions,
  blockers,limitations,evidence`；无伪`profile_revision`。binding/target/baseline来自已验证logical input，
  input_hash是完整logical SHA；projection hash是canonical candidate字节SHA256。
  每个action是原claim.value加该claim引用的evidence ref数组。所有ref数组按所选claim/citation的首次
  出现顺序去重；总evidence取全部所选claims，blockers/limitations各取对应kind。拒绝超限，不截断。
  保留现有16k文本、64actions/refs及action字段约束，并独立拒绝canonical candidate超过65,536字节，
  返回`ANALYSIS_RESULT_INVALID`，不用schema-valid冒充byte准入。
- 生产`project_management/ai_profiles/summary_projection.schema.json`与冻结测试fixture保留同一应用schema身份
  `urn:metrics:summary-fragment-projection:1`，canonical SHA256为
  `7c0f67d1d588c5f54fdae0bb3872de26dbb91c546efc807d6fed019eb1159757`；
  与fragment/merge两份实际模型output-schema digest分开。运行时不得从测试目录加载它。
- `inherited_lineage`是按selectedclaim顺序的tuple，每项恰好含`claim_id,fragment_key,kind,citations`；
  citations保留全部原顺序和重复，不随展示ref去重，每项含`record_id,record_sha256,ref_id,capture_id,
  source_hash,json_pointer,start_byte,end_byte,quote`。record_id是logical pointer；json_pointer是
  provider evidence row的原pointer；区间是完整canonical evidence-row UTF-8字节，不是provider原对象
  的raw byte offsets。record_sha256绑定完整row，source_hash仍绑定row原source object，二者不混淆。
  `/supplemental/N`的grant/capture元数据不可引用；真正supplemental来源行仍从`/evidence/N`映射其
  `supplemental:...` ref_id。实际运行ID由receipts另行绑定，不构造聚合runtime结果。
- 新recipe的canonical candidate及projection digest作为不可变接受材料实际持久化，不是只在读时
  临时派生。Accepted metadata按identity/digest绑定原child journal的request/snapshot/result；
  接受记录中的结果副本不能变成第二份执行真相，不要求把整个public accepted DTO重复内嵌存储。
  review/report读取必须验证原child bindings并重建候选，与持久projection逐字节核对。
  自行重算candidate/merge-output hash不能跳过这一检查；缺失或错接child receipt、request/result
  identity改变、合法但不同的merge选择、plan/span不一致均拒绝，不推进accepted/editorial水位。
- Reader负例通过真实新recipe接受后重开真实journal，先证明review/report在pass-through storage SPI下
  可读，再对实际读到的durable leaf值注入故障并要求hit witness。单条read、batched read及pinned
  read view都经过同一storage wrapper；不猜新event后缀，不修改business reader/verifier。
  原Git head/committed bytes、逐运行事实、接受与adoption/publication水位必须保持不变；
  故障撤除后的干净重开仍读原候选。没有实际命中目标的拒绝不能算该负例通过。
