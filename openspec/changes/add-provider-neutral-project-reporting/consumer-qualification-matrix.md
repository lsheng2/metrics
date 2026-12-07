# 消费者与资格边界

核对日期：2026-12-07。源码基线：Dashboard `85b81d5`、AIB `6738dc8`。
这是当前消费事实与证据边界，不是第二份执行计划；状态只由 [tasks](tasks.md) 管理。
静态绑定与安装文件检查见 [核对记录](evidence/fast-convergence-inventory.json)。

## 消费矩阵

| 消费路径 | 执行引擎与身份 | 已建立的边界 | 尚未建立的资格 |
| --- | --- | --- | --- |
| Dashboard 产品 | `ai_host` 消费 embedded `ai-base-runtime`；manifest 固定 dev12 / `de8c007` | 所列174个安装文件匹配；G1和人工 ordinary serve 各有独立限定证据；`fullAibQualification=false` | 整体真实工作流、长期运行容量和多 App 资格；不消费 HEAD 的 M13 |
| AIB runtime 源码 | HEAD仍声明 dev12，但 domain schema为v5，包含永久 task key及compaction | 可以静态确认实现变化；私有候选历史证据仍只属于其原资格范围 | 新不可变发布身份、目标消费者接入及迁移资格；不得覆盖已发布dev12 |
| Sample AppPackage | `apps/sample_agent` 声明 runtime dev5 | 有独立 AppPackage 源码和声明 | 本轮未确认实际安装版本、当前制品或端到端资格 |
| RCA AppPackage | `apps/report_creator` 声明 runtime dev5 | 同上；不等于同名旧profile | 同上；不能继承Dashboard证明 |
| Sample/RCA 旧profile | `app-service` / `template_runtime` 自有backend registry | 配置和宿主接线存在；与AppPackage是不同消费链 | 本轮未资格化；不能由同名AppPackage依赖推导实际runtime版本 |
| SoC 旧profile | `app-service` 挂接SoC routes和四阶段pipeline | 不是只有配置；所查extraction/verification仍明确为Phase 2 stub | 空collateral输入、启发式提取及confidence阈值不证明真实LLM/RAG或独立事实验证 |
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

SoC的`verified`来自输入confidence阈值，不是独立来源核验。
在实现独立验证前，只能作为启发式结果解释，不能计入已验证事实或原生AI能力。
这里不评价AIB之外的SoC仓库，也不推断其他SoC路径都没有实现。

中立后端的演进方向是统一Task/Attempt、事件、产物、权限、审计和恢复契约，
不是强制统一Web宿主、进程或所有领域pipeline。本轮不新建远程服务或多租户架构，
也不以公共exports缩面代替消费契约验证。

## 剩余L2的处置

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
