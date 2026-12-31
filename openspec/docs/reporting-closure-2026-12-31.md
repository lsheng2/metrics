# Reporting Topic 正式关闭记录 — 2026-12-31

## 关闭范围

本次关闭的是 owner 已接受并明确收窄后的 Jira Workbench/reporting 交付，而不是声称原始父级计划的所有能力都已实现。
[Checkpoint2 与范围决定](../changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/selected-delivery-acceptance-2026-12-31.json)
已接受工程候选 `e2f99df564d48b150d1f8ebb96f56d0ff97b2b4e` 及披露限制；
[后续正式关闭授权](../changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/formal-closure-authorization-2026-12-31.json)
另行允许 main 合并、隔离 worktree 中的规格同步、归档和必要收尾提交。

[RF01–RF05](reporting-retained-followups-2026-12-31.md) 保持独立 **OPEN**，HSD/SoC/assistant/scheduler 继续按原决定停放。
没有新增 Finalize、业务数据发布、常驻服务、provider/model 调用或旧请求/预算重置权限。

## 已完成的工程与部署交付

- [PR #1](https://github.com/lsheng2/metrics/pull/1) 已合并到 `lsheng2/metrics` 的 main；merge commit 为
  `25a71987cd9c8fc1698384060813215a762164fc`。合并树与已审 PR 一致，和已接受 e2 相比没有产品代码差异。
- 原工程644、frozen242/compute56、5个 mounted 消费者证据按原范围保留，没有为了归档重新运行整套资格。
- REAL 已选择 e2。owner-amended readonly Job1为227.338s、OLD→target Job2为198.009s；episode起点至最后Job结算426.092s，原600秒不变。
  两个外层Job及两个内层role均 normal/complete-empty，没有将 emergency cleanup 计为正常。
- 原guard下最终核验确认 OLD drain、target profile active_dirty/epoch6、五域/audit0、原config/catalog不变，验证进程均退出。
  新episode没有安装或发布，明确 `NOT_INSTALLED_THIS_EPISODE`；历史正常安装仅作 provenance。
- 合并证明的本地原件 SHA 为 `64732ee05df63548e9e698660f99296e801a71906a647aa76bfbd9ae5839e386`。
  原父 verifier 的过严 PID 等号错误及失败保留；只重跑了修正后的只读 verifier，没有重放服务或伪造未持久化的 prestop membership 观察。

## 规格同步与归档

- 归档位置：[`2026-12-31-add-provider-neutral-project-reporting`](../changes/archive/2026-12-31-add-provider-neutral-project-reporting/)。
- 已同步12个新主规格，保留98条既有 ADDED 要求；没有 MODIFIED/REMOVED/RENAMED 操作，没有改写冻结断言。
  原要求与场景正文按LF规范化后保持一致，仅在新 Purpose 中补用途、范围和有效支持文档引用。
- isolated-entry 的旧资格条款明确限定为独立 qualification，不成为普通 `serve` 的启动前置。
  N5/N6等阶段文字仍是历史或未完成资格，不因同步变为新增通过；完整host资格留在RF02。
- OpenSpec 主规格严格验证为 **33 passed / 0 failed**；全部12个 delta/main 对比均为 already-synced。
- CLI 的47/91计数含 **44个未完成历史/停放/保留标记**。owner已在获知具体数量后
  [明确同意保留警告并归档](../changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/archive-scope-confirmation-2026-12-31.json)，
  没有把这些标记改成已实现，也没有删除独立后续义务。

## 引用与验证边界

- 当前文档引用和一个实际使用的 supplemental fixture 地址已迁到归档位置；fixture内容保持不变。
  6个真实消费者检查 normal/complete-empty，Job SHA `4207f526e557f5c3c7fffda5e9d2fb8fcf804a78ee803fc71f4fc6ac36c71f78`，
  JUnit SHA `f7631e4ce05a8790979bf5d15b4765ed890c822ab8dadc52029cb1aec37d78be`。
- Module-boundary gate通过，`problems=0`；仍有62条既存baseline violations，未改baseline或例外，不宣称零违规。
- 历史 pre-append authoring qualification 脚本及其23-feature/hash断言未修改，不将它恢复成当前回归门。
- 历史文档中的22个外部仓库引用和1个已退役本地适配器引用原样保留为历史局限；没有为修链接读取外部仓库或补造目标。
- PR没有上报的CI checks，本记录不将其称为CI全绿。资格、时间与状态只来自列明的本地/owned证据。

## 发布边界

本记录随归档收尾提交进入 main；精确远端SHA在提交后核对并记录于本地交付回执。
原工作区的治理WIP保留，未被该隔离收尾提交混入。当前topic按上述批准范围关闭；独立后续项不会因归档自动执行。
