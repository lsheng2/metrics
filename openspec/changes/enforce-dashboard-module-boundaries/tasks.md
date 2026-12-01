# Tasks

验收例与测试 id 见 `feature_list.json`，验收测试在 `scripts/tests/test_module_boundaries_acceptance.py`。
每个编号任务是一个里程碑，对应一个绿提交；提交尾注为 `OpenSpec-Change: enforce-dashboard-module-boundaries`。

下文的命令约定（`$PY` 为 `docs/development/reporting-delivery.md` 指定的解释器）：

- 验收：`& $PY -I scripts/validation/run_report_authoring_tests.py scripts/tests/test_module_boundaries_acceptance.py
  -q --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function -o xfail_strict=true
  --junitxml=<junit.xml>`，再运行 `& $PY scripts/compute_done.py openspec/changes/enforce-dashboard-module-boundaries/feature_list.json <junit.xml>`；
- 门禁跑两遍，都须退出 0，`--output` 每次用尚不存在的新文件：
  1. `& $PY -I scripts/check_module_boundaries.py --root . --gate --base-ref HEAD --output <new.json>`，即逐提交的 ratchet；
  2. 先 `git fetch origin`，再以默认的 `origin/main` 运行，即推送前检查。`origin/main` 还没有配置与基线时，这一遍会跳过
     `baseline_widened` 与 `config_relaxed`，所以第 1 遍不能省；
- 收尾检查：`npx --no-install openspec validate enforce-dashboard-module-boundaries --strict`、
  `& $PY scripts/check_file_size_limits.py --include-untracked`、`& $PY scripts/check_diff_whitespace.py --include-untracked`。

修复违规的提交同时用 `--write-baseline --base-ref HEAD` 收缩基线，因为 `stale_baseline` 也会让门禁失败。`--rename OLD=NEW`
要列出自所用 merge-base 以来的全部文件搬迁：以 `HEAD` 为基准时只有本提交的搬迁，以 `origin/main` 为基准时还包括尚未推送的提交中的搬迁。

## 1. M1 门禁与 ratchet

- [x] 1.1 先写聚焦测试 `scripts/tests/test_check_module_boundaries.py`，覆盖配置校验、glob、归属、导入解析与报告排序；
  再按 D1–D8 实现 `scripts/check_module_boundaries.py`，单文件不超过 400 行，必要时拆出 `scripts/module_boundaries_support.py`。
  删除 EXP-1..EXP-6 的 xfail 标记。验证：聚焦测试；验收命令中 EXP-1..EXP-6 通过，`compute_done` 报告 6/10。
- [x] 1.2 新增 `.github/module-boundaries.json`（D2、D3）、`[]` 的 `.github/module-boundaries.exceptions.json` 与
  `.github/CODEOWNERS`；用 `--write-baseline` 首次生成 `.github/module-boundaries.baseline.json`，提交说明写明实际条数及其与
  原型 123 条的差异（D4）。`AI_CONTRACT.md` §2、§4 按 D9 末尾"AI_CONTRACT 措辞"一段更新，`.github/ai-governance/repo-context.md` 同步。
  删除 EXP-9 的 xfail 标记。验证：门禁以 `--base-ref HEAD` 对真实仓库退出 0；验收中 EXP-9 通过，`compute_done` 报告 7/10。

## 2. M2 去掉 scripts 依赖与 DK2

- [x] 2.1 DK2（D10）：`jira_history/models.py` 改用字符串外键并删除 `bug_metrics` 导入，收缩基线。删除 EXP-8 的 xfail 标记。
  验证：jira_history 与 bug_metrics 的聚焦测试；门禁；验收中 EXP-8 通过，`compute_done` 报告 8/10。
- [x] 2.2 Grafana（D9）：6 个模块 `git mv` 到 `bug_metrics/app/domain/grafana/` 并改为包内导入；删除
  `ai_dashboard_composition_rules.py` 的 `sys.path` 改写；`main()` 移到 `scripts/render_grafana_dashboard.py`；同步更新
  `bug_metrics/tests/test_grafana_*.py`、引用它们的脚本、`ops/grafana/README.md` 与 `openspec/docs/backlog/chart-spec-catalog.md`。
  验证：bug_metrics 的 Grafana 测试与相关脚本测试；门禁。
- [x] 2.3 service_lifecycle_engine（D9）：`git mv scripts/service_lifecycle_engine service_lifecycle_engine`；删除
  `controlled_stop.py:11-15`，新增 `scripts/stop_owned_process.py`；按 D9 更新导入、`stop_command`、路径测试、
  `windows-close-dag.json` 与现行文档；新增分组和两条 `config_relaxed` 例外。删除 EXP-7 的 xfail 标记。
  验证：`scripts/tests/test_service_lifecycle_*.py`、launcher 测试，以及 ui_web、ai_host、PM 中引用该引擎的测试；门禁；
  验收中 EXP-7 通过，`compute_done` 报告 9/10。

## 3. M3 ui_web 与 bug_metrics 的 models 导入

按 D11 分批：每批只在目标模块的 `app/api/` 增加公开名字，不改变行为，然后改 ui_web 的导入并收缩基线。
每批验证：目标模块与 ui_web 的聚焦测试；门禁；基线中 ui_web 指向该目标模块的条目为 0。

- [x] 3.1 ui_web→tasks
- [x] 3.2.P Node 26.13.1 兼容与测试语言隔离（owner 于 2026-12-01 扩展授权）：验证既有 JQL bundle 并生成新的运行清单，保持版本/哈希/超时/进程隔离检查；核对前端/editor 锁定依赖的安装与构建、Python 依赖一致性；修复 UI 测试之间的语言状态泄漏。单独提交并同步 main 与工作树，不夹带 3.2 的未验证实现，也不改冻结的 EXP。
- [ ] 3.2 ui_web→project_management
- [ ] 3.3 ui_web→forecast
- [ ] 3.4 ui_web→pull_requests
- [ ] 3.5 ui_web→velocity
- [ ] 3.6 ui_web→bug_metrics；之后基线不含 path 以 `ui_web/` 开头的条目
- [ ] 3.7 删除影响计数端口（D12）：去掉 `provider_profile_config.py:8` 与 `scope_config.py:7`。删除 EXP-10 的 xfail 标记。
  验证：bug_metrics、provider_sync 与 jira_sync 的聚焦测试，删除影响的字段与计数不变；门禁；
  验收中 EXP-10 通过，`compute_done` 报告 10/10。

## 4. M4 ai_host→PM（须 owner 释放）

- [ ] 4.1 owner 释放后，先补验收例并重新通过 Checkpoint 1；再经 PM 的 `app/api/` 暴露 ai_host 所需的能力，去掉 r21 §12.4
  列出的 8 条。验证：ai_host 与 PM 的聚焦测试；门禁。到关闭时仍未释放的，把本组移到后续变更。

## Now / Next / Blockers
Now: 3.2.P 代码提交 `d3a4e62` 已快进合入 main；项目 Node 为 26.13.1，npm 为 11.21.3。JQL 资格验证 6 个正向、5 个拒绝案例通过，bundle/许可证字节未改；前端与 editor 的依赖版本未漂移，安装、构建、资源哈希、CSS、152 项对比度和 pip check 均通过。
Next: 核对兼容提交在 main/工作树的同步结果，再恢复 3.2 的 PM 全量、UI 指定全集及其余收尾；每个任务前仍须检查主副本状态与最近提交，重叠即停下协调。
Blockers: Node 版本、语言状态泄漏和 axe 资产缺失均已解除；3.2 尚未完成全部复验，因此仍不能提交其 10 个遗留改动文件；M4 仍未释放。
本轮定向结果：JQL 与两个原 capture 失败用例 `11 passed in 79.86s`；语言/模板/双语 `12 passed in 3.54s`；资格工具、国际化、CSRF、前端与 editor 资源 `28 passed in 16.45s`；原 axe 单项 `1 passed in 11.19s`，均无 skip/deselect。
F17 验收 `9 passed, 1 xfailed in 52.45s`，compute_done 为 `9/10 features done`（退出 1，EXP-10 按计划未完成）；工作树两遍门禁均 checked 1329、violations 87、problems 0。兼容提交不修改基线；97→87 属于仍未提交的 3.2 工作。
Assumptions: 本轮不是 3.2 全量通过或 F17 Close；不改冻结 EXP、历史导入回执、全局 Node、8017 服务或已准入的 Python runtime。Python Playwright 的内嵌 Node 属于其自身依赖，不用来替代 JQL Node；主线已有依赖与锁定版本一致，无需重装。
验证解释器仍为 `D:/AIGC/d11-1128/venv/Scripts/python.exe`，Python 测试入口为 `-I scripts/validation/run_report_authoring_tests.py`；新证据在 `C:/Users/lsheng2/AppData/Local/Temp/dashboard-node26-20261201-163052-638/`（`jql-integration-green.xml`、`language-green.xml`、`component-regression.xml`、`axe-restored.xml`、`f17-acceptance.xml`、两份 boundaries JSON）；原失败/中止证据仍保留在 `f17-m3-codex-20261201-145536-227/`，不计为通过。
JQL 持久资格回执为 `evidence/node-26.13.1-jql-qualification.json`；当前操作说明见 `docs/development/node-toolchain.md`。3.2 全量 PM 和完整 `test_project_*.py`/`test_report_*.py` 集合未在适配后重跑。
主线合入后的隔离复检为 `15 passed in 7.24s`（真实 JQL、语言 POST、历史模板、语言隔离）；JQL 资格复检 6+5 通过，npm check 的 152 项对比度无失败/警告，HEAD 门禁 checked 1329、violations 97、problems 0。证据为同一临时目录的 `main-post-ff.xml`、`main-jql-qualification.json`、`main-boundaries-head.json`。后续文档订正不改变这些已验证代码或输入。
Files: 本兼容提交只含 JQL 运行清单/资格工具/回归、UI 语言夹具/回归、两套 npm 元数据及生成资源元数据、当前文档、本台账和资格回执。原 10 个 3.2 文件补丁前后 SHA256 均为 `23b7da788ab951475ab0234a54fa4b9fe9d02aba193ab71b10e60e9ffb86f6f7`，不暂存进兼容提交。

## Decisions

- Checkpoint 1: approved 2026-12-01 (33b2c60)
- 推送：@lsheng2 于 2026-12-01（`6a64a54` 时）长期同意，把本变更门禁全绿的提交以快进方式推送到 `origin/main` 并核对远端 SHA，
  不必逐次请示；强推、改写已推送的历史、打标签与发布仍须另行授权。
- 2026-12-01 接手复核：`3713aa0` 的 trailer 与删除例外原因齐全，规则相对 `86e8ec4` 无改动，例外为 `[]`，已提交基线 97 条且 ui_web→tasks 为 0；`*/container.py` 与测试边的跳过规则确已存在，未新增放宽项。
- Axe browser test deselected in worktree runs (ignored axe.min.js absent); owner proxy accepted 2026-12-01; rerun before Close.
- 2026-12-01 续接范围为 3.2–3.7；3.7 后停止，M4、跨厂商评审、axe 补跑、人工验收与归档由 owner 安排。本次验证阻断未获新增排除或额外测试修改授权。
- 2026-12-01 owner 在当前会话扩展授权：项目适配 Node 26.13.1（主线与工作树及相关依赖组件），并修复原文件清单之外的测试语言隔离问题；以独立的 3.2.P 兼容提交同步，不把既有 3.2 未验证改动提前发布。冻结的 F17 验收例、M4 与 Close 的权限不变。
- 2026-12-01 正常安装锁定的 frontend 依赖后，原 axe 单项已实际补跑通过；之后不再使用资产缺失的 deselect。Node 26.13.1 的新运行清单经资格工具生成，原 donor 导入记录保留 Node 22.18.0 的历史事实。

## Workflow follow-up

- 人工验收前，请另一厂商的模型评审 spec delta、diff 与测试结果，只报阻断项。
- Checkpoint 2：owner 人工验收，同时确认 M4 的处置。
- 验收后 7 天内运行 `openspec archive enforce-dashboard-module-boundaries --yes`。
