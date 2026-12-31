# 原文采集归档

当前实现提供阶段级原始材料归档 API，独立评审与执行结果见
[任务清单](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md)。
它不自行连接 Jira/HSD，不调用模型，不代表完整日报已经上线。
归档基础 API 已完成独立评审；[采集网关](provider-capture.md)在后续工作包接线，
其新增来源定义和失败封存接口已随采集工作包独立验收，不代表后续摘要接受或正式部署通过。

## 数据根

必须显式配置 `METRICS_PROJECT_ARCHIVE_ROOT` 为代码仓库以外的本机数据目录。
Git 作者由 `METRICS_PROJECT_ARCHIVE_AUTHOR_NAME` 和
`METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL` 指定；不继承代码仓库或全局 Git 身份。
空根表示未配置，不会回落到当前目录。测试只使用独立临时目录。

每个 Project/Stage 拥有独立的 `archive/.git`、原文 `objects/sha256` 和
`runtime/pending`。没有默认数据 remote、自动备份或定时采集。
根和阶段身份绑定 owner、项目、阶段、规则及 Git 作者；不自动采用未知非空目录。

## 归档流程

公共入口是 `project_management.app.api.capture_archive.CaptureArchiveService`，
配置装配在 `project_management.container.build_capture_archive_service`。
每次操作通过公共 Project API 检查 owner 和阶段；浏览器不能直接传文件路径取原文。

1. `initialize_stage` 初始化独立 Git 历史。
2. `prepare` 固定 capture ID、来源身份、规则、原期限和本次额度。
3. `append_page` 先保存页意图，再保存原始字节与回执。相同页标识的不同字节被拒绝。
4. `append_snapshot` 保存规范化数据、覆盖范围及已归档页引用，产生受控版本链。
5. `finalize` 提交完整或明确部分采集；`finalize_partial` 只封存已有材料，
   可接收已知成员名单，不因详情失败丢掉待处理的范围成员。

范围成员完整不等于每票详情完整。部分详情、拒绝访问、失败页与已取得的原文不会被
转换成“完整空结果”。工单显示key可以变化，来源链按provider、站点、稳定ID、principal和规则区分。
归档记录采集层提供的principal，不替代真实上游身份验证。

## 一致性与读取

补充 linked-item 的[授权、显式采集及证据读取](supplemental-input-grants.md)
使用同一归档中的 `captures/<capture_id>/supplemental.json`，绑定原始选择意图、
grant revision/hash、当前父快照和目标原文页。它不进入主 snapshots、成员或来源链；
普通 `read_snapshot` 不能成为补充证据的替代读取路径。
`SupplementalInputService.read_dependency` 检查当前授权和来源；partial capture 不可读作证据。
未请求依赖的默认 schema-1 清单、required parts 和摘要输入不变，历史对象无需迁移。
撤销/并发/额度的 E4/E5 正式资格仍待下一增量，不代表模型或导出消费者已获得正文资格。

原始字节按SHA256存储；Git commit保存采集清单、快照和引用，工作树只用于人工查看。
提交使用独立index、commit-tree和原HEAD的ref比较。提交候选持久保存，重试不重新生成另一份
业务结果；Git提交、采集回执和工作树状态分别记录。

用户改过的工作树文件不会被覆盖。工作树无法更新时保留Git提交并报告stale；
历史读取使用提交内容，不把手工修改当原始数据。
`read_capture/read_page/read_snapshot` 必须带Project、Stage及capture身份。
列表和来源链使用固定历史HEAD的分页游标，后续提交不会混进原分页结果。

捕获到的A/B/C各版本保留；本模块不选择“上次接受摘要”基线，后续delta/接受模块负责该语义。
归档项目仍允许授权历史读取和封存已经捕获的失败材料，不允许新增采集。

## Git 执行失败诊断

对外仍返回既有的 `ARCHIVE_STORAGE_UNAVAILABLE` 或原额度错误，不把原始
Git stderr、命令参数、输入、路径或环境变量带到 UI。内部错误日志使用
`archive_git_failure` 事件；异常 notes 同时保留同一份脱敏证据，日志写入失败
不能替换原存储错误或把操作变成成功。

证据区分启动失败、进程期限、stdin 写入/关闭、stdout/stderr 读取/关闭、
pipe 线程未退出、非零退出和下一次派发前读预算已耗尽；多个状态可以同时存在。
读取管道报错时不返回截断的成功结果。事件带有命令类别、调用/读视图关联 ID、
原始/剩余预算、owned PID、退出码、管道状态以及启动、等待、进程回收和线程
join 的分段耗时。源码、解释器和所选 Git 二进制用指纹标识，不记录原始路径；
指纹仅在失败时读取，不为每次业务调用额外启动 Git 版本探针。

读视图继续共享原 10 秒预算，原有进程回收和 pipe join 上限不变；这不是
总墙钟时间必在 10 秒内返回的新增承诺。当前启动方式仍未更换。
进程树明确标记 `not_sampled`：worker/conhost 是否存在、版本及具体 OS 等待栈
须由另外的 owned-process 诊断确认，不能从一个失败事件推断。新证据不能反向
补全旧日志丢失的信息，历史风险处置仍需明确授权。

## 容量

额度覆盖根目录、单阶段、单次采集、原文文件、Git、暂存及未结算预留。
默认根50GiB、阶段10GiB、单次256MiB，均是可配置应用额度，不是磁盘空闲要求。
达到额度后拒绝新材料，不截断原文或删除历史。永久不检查磁盘剩余空间。

根预算锁与阶段锁按固定顺序取得，网络请求不能在持锁期间执行。
原采集已记录的额度用于恢复封存；新的额度调整不能续期原采集或清零未决预留。
实际写入失败仍明确失败并保留恢复材料，不推进完整采集、更不能推进摘要或发布状态。

## 当前限制

当前没有 `provider_access capture` 的正式运行入口；W7再装配持久操作和手动触发。
自动调度、迁移旧数据、远端备份、AI接受和报告发布均不是这份归档API的完成声明。
运维启用前须沿用户部署流程初始化真实数据根，不能把临时Git验证当正式部署。
