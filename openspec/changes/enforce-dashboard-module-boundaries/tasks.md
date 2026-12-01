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

- [ ] 3.1 ui_web→tasks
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
Now: 2.3 已提交；EXP-1..EXP-9 绿（验收 9 passed、1 xfailed，compute_done 9/10），EXP-10 仍为 xfail；基线 120→119；生产代码不再导入 `scripts`、不再改 `sys.path`
Next: 等 owner 释放 M3；3.1 的提交顺手删除 `.github/module-boundaries.exceptions.json` 中 2.3 的两条 `config_relaxed` 例外（2026-12-15 到期）
Blockers: none
Assumptions: 违规先匹配基线、再匹配例外；`--write-baseline` 同样要求三个规则文件都存在（首个基线从 `[]` 写起）；`--root` 须是工作树顶层；`roots` 不能为空；例外的 rule 须是已知规则，基线的 rule 不能是 `config_relaxed`；保留原型的 `?` 通配；1.1 时门禁因缺配置退出 2，所以 1.1 的推送推迟到 1.2 的两遍门禁退出 0 之后；`bug_metrics/app/domain/` 与 `grafana/` 各加一个 `__init__.py`；ai_host 的 publication 测试单独成一个会话运行：同一会话先跑过任一 Django 数据库测试时，其中两个会因未关闭的 sqlite3 连接告警失败，在 `5db5c6c` 上同样复现，与本变更无关；2.3 的两条 `config_relaxed` 例外按预计清理时间设为 2026-12-15 到期；在飞 reporting 变更的 `early-ai-source.json:48` 与 embed 变更 `tasks.md:945` 的已完成条目是历史记录，不是现行文档或回归清单，保留旧路径
Files: scripts/check_module_boundaries.py、scripts/module_boundaries_support.py、scripts/tests/test_check_module_boundaries.py、scripts/tests/test_module_boundaries_acceptance.py、.github/module-boundaries*.json、.github/CODEOWNERS、AI_CONTRACT.md、.github/ai-governance/repo-context.md、jira_history/models.py、bug_metrics/app/domain/grafana/*、bug_metrics/app/api/ai_dashboard_composition_rules.py、bug_metrics/tests/test_grafana_render_config.py、scripts/render_grafana_dashboard.py、scripts/tests/test_render_grafana_dashboard.py、scripts/validate_grafana_artifacts.py、ops/grafana/README.md、openspec/docs/backlog/chart-spec-catalog.md、service_lifecycle_engine/*、scripts/stop_owned_process.py、引用该引擎的 31 个文件（见 2.3 提交）、openspec/changes/enforce-dashboard-module-boundaries/tasks.md

## Decisions

- Checkpoint 1: approved 2026-12-01 (33b2c60)
- 推送：@lsheng2 于 2026-12-01（`6a64a54` 时）长期同意，把本变更门禁全绿的提交以快进方式推送到 `origin/main` 并核对远端 SHA，
  不必逐次请示；强推、改写已推送的历史、打标签与发布仍须另行授权。

## Workflow follow-up

- 人工验收前，请另一厂商的模型评审 spec delta、diff 与测试结果，只报阻断项。
- Checkpoint 2：owner 人工验收，同时确认 M4 的处置。
- 验收后 7 天内运行 `openspec archive enforce-dashboard-module-boundaries --yes`。
