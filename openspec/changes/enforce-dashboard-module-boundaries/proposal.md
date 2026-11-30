# Proposal

## Why

`AI_CONTRACT.md` §2 规定模块之间只经公开的 `app/api/` 边界通信，但没有门禁检查这条规则：现有
`scripts/check_embedded_runtime_boundaries.py` 只查 runtime 嵌入规则。架构评审 r21 §12.4（F17，Medium）
用原型在 `481c82d` 上扫出 123 条违规，其中包括生产代码依赖不属于部署单元的 `scripts/`，以及
`jira_history` 与 `bug_metrics` 之间的模型级循环依赖。原型的 ratchet 还有五个可以绕过的口子，
无法保证违规数只减不增。

## What Changes

- 新增本地门禁 `scripts/check_module_boundaries.py`：按 `.github/module-boundaries.json` 的分组、`allow`
  与 `public` 规则检查跨模块导入，以 `.github/module-boundaries.baseline.json` 作为只减不增的基线。
- 堵住五个口子：
  - 门禁与写基线互斥；
  - 新增违规只能由 `.github/module-boundaries.exceptions.json` 中未到期的条目放行；
  - 文件改名必须用 `--rename OLD=NEW` 显式登记；
  - 工作基线必须是 merge-base 基线（按登记的改名映射后）的子多重集；
  - 配置的任何放宽都必须有未到期的 `config_relaxed` 例外。
- 三个规则文件由 `.github/CODEOWNERS` 指派给 `@lsheng2`；门禁加入 `AI_CONTRACT.md` §4 的提交前门禁。
- 去掉生产代码对 `scripts/` 的依赖：
  - Grafana 契约模块移入 `bug_metrics/app/domain/grafana/`；
  - `scripts/service_lifecycle_engine/` 移为顶层库包 `service_lifecycle_engine/`；
  - 删除生产代码中改写 `sys.path` 的逻辑。
- `jira_history/models.py` 改用字符串外键 `"bug_metrics.JiraScopeConfig"`（DK2），不再导入 `bug_metrics`。
- 分批清理 ui_web 的 52 条违规。`bug_metrics/app/api/provider_profile_config.py:8` 与 `scope_config.py:7`
  分别导入 provider_sync 与 jira_sync 的 `models.py`，方向本身不被允许；这两条改为反转依赖方向，由下游模块注册删除影响计数。
- 所有迁移都是一次性切换。

## Non-goals

- PM 内部子组之间的 28 条违规：等 PM owner 定下子组边界后再处理。
- 远端 CI：仓库目前没有 CI，门禁先作为本地提交前门禁运行。
- owner 释放之前的 ai_host→PM 8 条。
- 转发模块、兼容导入或旧路径别名。
- 修改 runtime 嵌入门禁的零容忍规则。

## Budget

本 Start 会话之后共四个里程碑：

- M1：门禁与 ratchet；
- M2：去掉 `scripts/` 依赖并完成 DK2；
- M3：ui_web 与 `bug_metrics` 的 `models.py` 导入，按目标模块拆成 7 个提交，合计一个里程碑；
- M4：ai_host→PM，须 owner 释放后才开始；释放时先补验收例并重新通过 Checkpoint 1。

连续两个里程碑超支，就停下来重新规划。

## Capabilities

### New Capabilities

- `module-boundary-gate`：模块边界门禁与 ratchet 的契约，覆盖以下内容：
  - 检查范围与规则文件；
  - 违规与问题的判定；
  - 只减不增的基线；
  - 五个口子的封堵；
  - 仓库当前必须满足的边界不变量。

### Modified Capabilities

无。M2 的搬迁不改变 `grafana-render-config`、`grafana-dashboard-parity` 与 `service-lifecycle-engine`
的需求正文，这些需求正文都没有引用 `scripts/` 路径。

## Impact

- 新增文件：
  - 门禁脚本，必要时加一个同级支持模块；
  - 三份 `.github/module-boundaries*.json` 与 `.github/CODEOWNERS`；
  - 验收测试 `scripts/tests/test_module_boundaries_acceptance.py`。
- 搬迁对象：6 个 Grafana 模块与 `scripts/service_lifecycle_engine/` 的 26 个已跟踪文件。引用该引擎的 45 个文件、
  73 行导入，以及 Grafana 模块的引用方、`ops/grafana/README.md` 与 `openspec/docs/backlog/chart-spec-catalog.md` 同步更新；
  `controlled_stop.py` 的命令行入口改为 `scripts/stop_owned_process.py`。归档变更与历史回执
  （如 `publication-packet-20261117.json`）保持不变。
- `jira_history` 的外键改用字符串引用后，`makemigrations --check` 必须仍然报告无变化。
- bug_metrics、provider_sync 与 jira_sync 之间增加删除影响计数端口，删除影响的字段与计数不变。
- 开发流程：提交前多一道门禁；改名、放宽配置和新增例外都要显式登记。
