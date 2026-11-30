# External Review Disposition

日期：2026-11-29。状态：源码复核与计划补充；产品修复及策略变更尚未授权。
Docs impact：当前资格、运维限制、跨仓库实施顺序。
本文记录判断与建议，不是第二份执行台账，也不是产品签核。
宿主任务由本 change 的 [tasks.md](tasks.md) 管理；业务摘要任务由
[reporting tasks](../add-provider-neutral-project-reporting/tasks.md) 管理；
AIB 公共接口及 testkit 由其 `extract-embeddable-agent-runtime/tasks.md` 管理。

## Evidence And Scope

- 外部输入：owner 提供的 `architecture-review-report.md`，重点为 §10、
  F7、F5、F9 与 `signoff-confirmation-r11.md`。
  报告 SHA256：`b72b8031dd948f1955b12d84a41cb718cc42f3e6121993de82d0c7e09d787326`。
- 本轮源码：Dashboard `ee2f410f4eca83f8aa599c972888065b5995a546`、
  AIB `0108457e4fbcc853821a1670b0219960837e6eb2`。
  相对外部基线 `b66e185` / `0eab0a0`，所核产品路径没有变化。
  AIB 他人的 planning 脚本及 tasks 底部提交归属说明改动保持原样。
- r11 的 Approve 是报告论证的签核，不是代码修复、可靠性、人工验收或发布批准。
  历史成功和后来发现的缺陷可以同时成立；窄范围 PASS 不等于全部功能关闭。
- 本轮不读凭据、不调用真实模型/provider、不操作现有服务或业务归档，
  不改 wheel、KPI、停止预算或幂等记录，不执行 Linux 验证。

## Disposition

| 项目 | 判断 | 当前代码依据与限定 |
| --- | --- | --- |
| F1 schema 投递 | 接受“结构缺口已修、整体部分关闭” | AIB `pydantic_openai.py:139-147` 投递 prompted schema；返回后校验不等于原生约束生成。请求不再缺 schema，但可靠性未测量。 |
| 模式与实际模型 | 接受缺口 | AIB `_internal/app_records.py:286-294` 只有配置的 model，没有输出模式或 provider 回报模型。此前“实际 gpt-5.5”只应表示调用了该配置名的真实网关，而非证明底层模型身份。 |
| F13 等待与接管 | 接受 High | `project_run_worker.py:190-212` 按次数推进；`summary_journal.py:94-115` 将轮询与持久记录预算耦合；`summary_attempts.py:6-28` 没有时间出口。属于活性和结果保全缺陷。 |
| F14 准入与容量 | 接受 High | AIB `domain_store.py:219-233` 对 store 整表检查暴露及条数，`task_runs/store.py:314-332` 压缩不删除 key。Dashboard `summary_analysis.py:103-109` 和 `task_run_observations.py:11-13` 误分部分确定写前拒绝。 |
| F7 内容可信 | 接受 High，扩量前必修 | `summary_validation.py:137-148` 不证明引号外的陈述；`summary_analysis.py:93-98` 自动接受，`summary_journal.py:37-46` 再把 accepted 用作基线。本轮合成反例复现无依据的“验证通过”仍获校验接受。 |
| RCA / Sample dev5 | 接受 | 两个 App 的 `pyproject.toml:11` 仍钉 dev5；testkit `_domain_assertions.py:179-209` 没有 schema 投递断言。资格配对合理，但需要明确升级节点。 |
| 旧 RCA mock 回退 | 接受代码风险，部署条件未核 | `review_agent_service.py:176-198` 在调用异常后生成并记录 mock；`finalize_report:224-245` 未绑定评审内容。实际启用时为条件 P0，不以迁移计划替代修复。 |
| F9 资源授权 | 接受条件 P0 | `ai_host/context_provider.py:11-31` 检查主体但不做逐资源授权；`metrics/auth.py:39` 支持匿名 local_operator。多用户/非回环扩量前补齐，不推翻已批准的单用户回环范围。 |
| P1-9 自动门禁 | 接受本地证据结论 | AIB 当前合同与 workflow 明示未运行 CI；Dashboard 当前树无生效 workflow。本轮未查服务器或组织 CI，不能据此断言所有外部系统都没有门禁。 |
| 评分 | 不作为工程验收量值 | 风险有源码依据，分数、浪费比例与工期没有客观测量。以反例、闭环与交付证据代替主观分数门槛。 |

F13 的 deadline 不是完全无效：它约束 AIB 本地等待、宿主派发和接受；
缺口是已派发后的 Dashboard 观察循环不按它计时。
F13 挡住的是同 stage/source_key 的相关工作项，不是给整个 stage 加锁。
F14 挡住同一 App store 的多个主体及 task/chat，不是已发生跨 App 泄漏。
只有部分停止/恢复路径会把实际未发送的 run 记为 unknown，不能概括为所有未发送请求。

## Accepted Direction With Limits

1. 保留一个 App/runtime/store 的已批准方向。报告 §3.4 也允许长期内嵌；
   不把远程服务、共享 daemon、worker A/B 或多租户重构设为本轮关闭前提。
2. 缺少 native json_schema 不等于 dev11 修复失败。prompted 是明确选择的模式，
   不是 legacy fallback；原生输出留待端点能力和评测，不替代 F7。
3. 接受安全放行原则，但不把全部候选机制一起实现。
   `deadline + grace`、`lookup=None`、取消确认、StopResult 或 owner 授权本身，
   均不能证明旧执行没有发送、上游停止或费用清零。
4. 有行出口建议先认绑定正确的终态快照或 `run_expired`，并满足可信时间边界。
   无行默认阻塞；完整无行恢复优先设计 AIB 原子 key 栅栏，在与准入/认领
   串行的证明点确认未派发且不可再派发。只做有行出口不得宣称全部恢复。
5. 核销和受限例外是不同能力。优先凭可信证据核销；没有证据默认保持未知。
   例外另定主体/store、额度、失效及跨重启原子扣减，并同时约束准入和认领。
   例外不得默认越过仍未终态旧 run 的保护，授权也不能被写成“已结清”。
6. 容量不能等第二个 App：单个长期 Dashboard 也会耗尽条数。当期有容量查询、
   阈值和增容/暂停流程；长期运行承诺前解决可持续的防重放记录生命周期。
   加大 1024 只是争取余量，不是根治；当前无删除出口也不意味着永远不能迁移。
7. F7 先分开确定性事实、`system_validated`、`human_adopted`。无人采纳可展示
   明确标记的派生稿，但不推进可信基线；历史自动 accepted 不改写成人工采纳。
   人工采纳表示人的决策，不是客观事实认证，不能覆盖 provider 的确定性事实。
   不先要求第二个 LLM-judge；未来它也只能是经校准的辅助信号。
8. Copilot 验收使用受支持的可观察边界。SDK schema 参数断言不是 provider wire；
   能受控测 wire 就补齐，否则用版本绑定 SDK 契约和实际结构化 task 资格，
   不为形式对称增加私有抓包或跨层依赖。
9. 大输入不得静默截断。证据选择/分段要版本化并显示覆盖率；现有超限拒绝保留。
   围栏处理、重试或新输出模式由评测决定，不隐式改原结果或增加付费调用。

## Implementation Order

这是待批准顺序，不是执行授权。每个切片先有反例，再修复，不新建重复台账。
公共接口、持久语义与授权变化先补所属 OpenSpec delta 和验收 owner 的
`feature_list.json`。所有待实施节点在三个现有 tasks 中仍未勾选。

| 顺序 | 所属节点 | 最小交付与依赖 |
| --- | --- | --- |
| 0 | 现有三项验收门 | 对齐文档发布、AIB 候选资格、人工验收；历史 receipt 不改写，不为旧 checkbox 重做未受影响的资格。 |
| 1 | AIB `REVIEW.ADMISSION` / Dashboard `REVIEW.HOST` | 显式准入结果与持久分类器；区分写前拒绝、提交未知、认领延后；修正可证明未发送却记暴露的分支。单凭 queued 或无结果不能证明未发送。 |
| 2 | AIB `REVIEW.RECOVERY/DRAIN` / Dashboard `REVIEW.HOST` | 最小核销出口、容量查询、暂停准入及同一栅栏下的未完成工作查询；Dashboard 真正排空。源码联调，不逐个小改动发布 wheel。 |
| 3 | Reporting `SUMMARY.RECOVERY` | 时间等待与记录名额拆开，持久化状态迁移，预留终态/结算出口；原 key 只读查询、不重新 start。本地放行前完成步骤 1 分类；可用性关闭还需步骤 2。无行恢复另依赖 `REVIEW.NO_ROW`。 |
| 4 | Reporting `SUMMARY.TRUST` | 候选、人工采纳、事实与可信基线分离；高后果字段无支持就拒绝/标未核验。可与恢复独立设计，但两方向都通过才扩量。 |
| 5 | AIB `REVIEW.CONFORMANCE` / Dashboard `REVIEW.JOIN` | 共享 testkit 负例和模式/模型 provenance；源码联调 -> 私有 wheel -> 一个最终不可变候选；验证同 stage 恢复、会话、审批、正常停止。 |
| 6 | `LIVE.HUMAN` 与后续资格 | 已知风险受控的隔离实例人工验收；可靠性、容量覆盖率、性能分别报告。Dashboard 里程碑后补验其他 App；Linux 延期。 |

P0-1 对应步骤 3，P0-2 对应步骤 4，P0-3 对应步骤 0/6，
P0-6/P0-7 对应步骤 1/2；P0-4/P0-5 是独立条件门。
F13 的等待设计和宿主分类可以并行，不必等待未来多 App 契约；
只解开本地门又被 AIB 拒绝，不算完整恢复。

## Acceptance Examples To Freeze

- 准入四分支：本地不放行、AIB 权威写前拒绝、已准入但认领延后、获准执行。
  UI、持久观察和后续判断一致。lookup/get 错误、拒绝回包丢失、提交超时仍 unknown；
  不把所有 `repair` 错误一律改成 rejected。
- 等待：零延迟归档加 25 秒替身模型；超过 16 次 running 后成功。
  同一次业务运行内接受仍合格结果，`result` 一次，原 attempt 的 `start` 至多一次。
  时间不依赖磁盘速度，不延长已创建 request 的 deadline。
- 旧账本：16 条 running、第 16 条 unknown、第 16 条未知派发终态、
  第 17 条未决取消；有条件时同 stage 恢复，无条件时零新派发。
  结算空间覆盖已满账本，不手改 Git 或换 stage/store。
- 竞态：边界前/等于边界、墙钟跳前/回拨、跨重启无可信依据、终态/清理延迟、
  无行证明点两侧的迟到准入/认领、主动放弃。`None`、`run_not_found`、
  `idempotency_conflict` 不冒充无执行证明；旧结果只在原截止内、新 capture 前接管。
- AIB 出口：核销一条而仍有其他暴露时门仍关闭；容量等硬限不被绕过。
  无证据且无有效例外仍拒绝；历史审计与旧 key 防重放保留。
  如批准例外，另验额度原子扣减、重启、不越权、认领不再次被挡死。
- 排空：暂停不取消现有工作；task/chat、准入事务、本地清理、未知暴露全覆盖。
  栅栏保持到 stop；正常排空、超时/暴露拒绝例行部署、暂停与提交竞态三例实测。
- F7：无依据、矛盾、过度概括、计划写成完成四类负例；未采纳候选不推进可信
  基线，人工采纳绑定内容和 revision，显示状态不提升信任。有限 fixture 通过
  不等于任意自然语言幻觉已被 100% 检测。

## Owner Decisions

| 决定 | 建议；未批准前不实施 |
| --- | --- |
| 16 次上限 | 允许拆开轮询与持久记录预算，保留有界存储和结算出口；原 deadline、生产停止预算、性能 KPI 不变。不是简单把 16 改大。 |
| 运行中取消 | 不静默禁用/改义；先明示后果。新“放弃结果”独立记录，不表示上游取消/退款；暂时限制 cancel 另行批准。 |
| 容量 | 按 task/chat 新 key 吞吐、窗口和留存定容量/告警值，指定增容或暂停负责人，不猜更大常数。 |
| 排空失败 | 中止例行升级并保留诊断；强停是需明确批准的事故操作。 |
| 核销与例外 | 指定操作人凭可信执行/provider 证据核销；默认不启用无证据例外。需要例外时另定范围、额度、失效及审计，不承诺任意 unknown 都能恢复。 |
| grace / 时钟 | 基于测量和统一时钟策略；不可信时阻塞。有限 grace 不能单独证明终态、清理或远端停止。 |
| 放行依据 | 先有行终态证明，再补 AIB 原子无行 key 栅栏；不同时上时间、实例代际、广义保护三套机制。仅批准第一步时，无行恢复仍未完成。 |
| 放弃是否提前放行 | 默认不允许；已放弃结果不再接受。提前放行的重叠执行/费用风险须独立批准。 |

另需确定：旧 RCA 路由是否实际启用、是否多用户/非回环扩量、
评测模型/数据/费用预算、真实 CI 与 Windows runner。
未知项不阻止保存本次计划，但阻止越过相应实施或扩量门。

## Follow-Up Scope

- P1-1：每 profile 分层探索样本，再按批准预算扩充；报告分母、首轮有效率、
  拒答、业务接受率、耗时、成本和区间。探索集不是认证；不擅定样本数/KPI。
- P1-2/3：区分 requested/reported model 和模式；未回报记 unknown。
  testkit 共享断言后再升级 RCA/Sample，不仅改 pin，也做安装与消费者资格。
- P1-4/5：覆盖率/证据策略、宿主绑定 provenance 随业务 schema 版本验收；
  保留原模型结果，不能补字段掩盖错误。
- P1-6/7：先修等待，再优化 Git 写入；围栏规范化由真实失败数据驱动。
- P1-8：Docker 已知入口风险延期；本轮 Windows 不跑 Linux/container，
  不宣称 Docker 已恢复，也不为本轮关闭扩展另一部署面。
- P1-9：先固定本地可复跑门禁及解释器/依赖/源码/wheel/JUnit 绑定，再核实 CI
  并复用相同测试入口。必须有真实运行及拒绝坏提交证据，不以 YAML 存在代替。
- P2：native schema、DX、语言、执行形态保留，不成为当前恢复的前置。

## Three Independent Gates

1. Dashboard 证据文档发布已完成：`1ebba98` 在实际远端 `b66e185` 中。
   `LIVE.CLOSE.R` 的旧“等待推送授权”已过时；这不是未来产品发布批准。
2. AIB `OUTPUT.WHEEL/LIVE/CLOSE` 仍须核对候选与证据后分别结项。
   可复用 Dashboard receipt，不能自动关闭其他 App/Linux/全产品门。
3. 人工验收仍 pending。截图缺口、内容核对和 owner 结论待补；
   本轮不改历史 receipt，不把代码 push 当人工签字。

## Verification Record

本轮核对当前源码差异、dev11 receipt 与独立 review 的 SHA256 绑定和 16 条断言；
属于完整性复核，不是重跑真实模型。
AIB installed dev11 的 `test_output_schema_delivery.py`：7 passed。
Dashboard `test_summary_acceptance.py` 与两个 runtime join：13 passed。
独立只读 AIB 验证在当前 runtime source 上完成 8 项 task/chat 暴露/容量/认领测试。
解释器均为 `D:/AIGC/d11-1128/venv/Scripts/python.exe`；
Dashboard 使用 no-dotenv runner、显式 asyncio fixture/test loop scope=function。
初次 Dashboard 测试因 loop scope 未配置在收集前失败，设置后上述 13 项通过；
F7 首次直接导入因 Django 未配置失败，改用隔离 no-dotenv 设置后复现。
反例只改合成候选 verification 为无依据的成功陈述，实际
`contract.validate_result` 仍接受；这是缺口证明，不是修复 PASS。
另一独立 Dashboard F13 验证尝试收集 34 项，在 Git journal 用例处等待后中断，
没有整组通过结论；F13 本轮结论来自源码和已有边界测试，不冒充完整复现验收。
本轮未执行全量测试、live LLM、统计可靠性或性能认证。
