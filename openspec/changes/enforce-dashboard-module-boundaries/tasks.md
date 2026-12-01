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
- [x] 3.2 ui_web→project_management
- [x] 3.3 ui_web→forecast
- [x] 3.4 ui_web→pull_requests
- [x] 3.5 ui_web→velocity
- [x] 3.6 ui_web→bug_metrics；之后基线不含 path 以 `ui_web/` 开头的条目
- [x] 3.7 删除影响计数端口（D12）：去掉 `provider_profile_config.py:8` 与 `scope_config.py:7`。删除 EXP-10 的 xfail 标记。
  验证：bug_metrics、provider_sync 与 jira_sync 的聚焦测试，删除影响的字段与计数不变；门禁；
  验收中 EXP-10 通过，`compute_done` 报告 10/10。

## 4. M4 ai_host→PM（须 owner 释放）

- [ ] 4.1 owner 释放后，先补验收例并重新通过 Checkpoint 1；再经 PM 的 `app/api/` 暴露 ai_host 所需的能力，去掉 r21 §12.4
  列出的 8 条。验证：ai_host 与 PM 的聚焦测试；门禁。到关闭时仍未释放的，把本组移到后续变更。

## Now / Next / Blockers
Now: 3.7 完成实现与验证；分配的 3.2–3.7 均完成，EXP-1..EXP-10 全绿。D12 由数据 owner 注册删除计数，基线 67→65；ui_web 条目和指定的两条下游 models 条目均为 0，例外仍为 `[]`。3.6 的 `fcd2023` 已快进推送并核实远端。
Next: 本项快进推送并核实远端后停止实现，将 Close 材料交 owner；不执行 M4、外部评审或归档。
Blockers: 分配的 M3 实现无阻断；M4、跨厂商评审、Checkpoint 2 与归档仍由 owner 释放。3.2 首轮会议恢复 400 的未解释风险保留在原提交与 Close follow-up。
真实计数字段/隔离先确认不变，缺注册测试先红后绿；最终 bug_metrics/provider_sync/jira_sync/PM 入口和 UI 定向回归 `281 passed in 89.82s`，无 skip/deselect。覆盖无查询且可重复的 ready 注册、错误注册不覆盖原函数、缺失/不完整/负数/布尔计数拒绝预览与删除。
最终验收 `10 passed in 43.99s`；compute_done 为 `10/10 features done`，退出 0；边界工具单元回归 `55 passed in 31.79s`。EXP-10 先出现 XPASS(strict)，随后仅删除其 xfail 标记，冻结断言和 feature_list 未改。
HEAD 与 fetch 后 origin/main 两遍门禁均 checked 1335、violations 65、problems 0；runtime 边界门禁 checked 1335、violations 0；隔离 Django check 与 npm check（152 项对比度，0 失败/警告）通过。
Assumptions: 不访问真实来源、模型或 8017，不改变输出字段、依赖版本、共享夹具或数据库模型。PM/报告全量证据绑定 3.2 的 `4fa69f8`；本项新增启动注册由 CLI、Django check、PM 入口及 UI 定向集合验证，不将旧全集结果冒充本次重跑。
Docs impact: architecture/api；现行指南 `docs/development/module-boundaries.md` 记录公开值入口、计数 owner、启动注册、失败关闭和门禁操作，repo-context 已链接。无 supersession；spec 待 owner Close/归档。
解释器：`D:/AIGC/d11-1128/venv/Scripts/python.exe`；入口：`-I scripts/validation/run_report_authoring_tests.py`；证据目录：`C:/Users/lsheng2/AppData/Local/Temp/f17-m3-finish-20261201-184903-912/`，本项为 `m37-*`。原失败证据保留不变。
Files: 三个计数 API、两个 AppConfig、两个 bug_metrics 调用方、两组回归、EXP-10 标记、边界基线、现行指南及其索引、本台账。

## Decisions

- Checkpoint 1: approved 2026-12-01 (33b2c60)
- 推送：@lsheng2 于 2026-12-01（`6a64a54` 时）长期同意，把本变更门禁全绿的提交以快进方式推送到 `origin/main` 并核对远端 SHA，
  不必逐次请示；强推、改写已推送的历史、打标签与发布仍须另行授权。
- 2026-12-01 接手复核：`3713aa0` 的 trailer 与删除例外原因齐全，规则相对 `86e8ec4` 无改动，例外为 `[]`，已提交基线 97 条且 ui_web→tasks 为 0；`*/container.py` 与测试边的跳过规则确已存在，未新增放宽项。
- Axe browser test deselected in worktree runs (ignored axe.min.js absent); owner proxy accepted 2026-12-01; rerun before Close.
- 2026-12-01 续接范围为 3.2–3.7；3.7 后停止，M4、跨厂商评审、axe 补跑、人工验收与归档由 owner 安排。本次验证阻断未获新增排除或额外测试修改授权。
- 2026-12-01 owner 在当前会话扩展授权：项目适配 Node 26.13.1（主线与工作树及相关依赖组件），并修复原文件清单之外的测试语言隔离问题；以独立的 3.2.P 兼容提交同步，不把既有 3.2 未验证改动提前发布。冻结的 F17 验收例、M4 与 Close 的权限不变。
- 2026-12-01 正常安装锁定的 frontend 依赖后，原 axe 单项已实际补跑通过；之后不再使用资产缺失的 deselect。Node 26.13.1 的新运行清单经资格工具生成，原 donor 导入记录保留 Node 22.18.0 的历史事实。
- 2026-12-01 owner 明确要求继续直到已分配任务完成；本轮执行交接的 3.2–3.7，逐项绿提交并快进推送。3.7 后交付 Close 材料，不执行未释放的 M4、外部评审或归档。

## Workflow follow-up

- PM 中本轮公开的展示辅助逻辑后续迁入 ui_web，按 3.2 的 owner 裁决作为后续变更处理，不在本次 F17 实现。
- Close 材料保留 3.2 UI 首轮停会恢复 HTTP 400 的原始失败；单项、顺序与同集合复验通过不构成根因解释或修复声明。
- 人工验收前，请另一厂商的模型评审 spec delta、diff 与测试结果，只报阻断项。
- Checkpoint 2：owner 人工验收，同时确认 M4 的处置。
- 验收后 7 天内运行 `openspec archive enforce-dashboard-module-boundaries --yes`。

## Close Inputs

- Spec delta：`specs/module-boundary-gate/spec.md`；完整实现范围用 `git diff --stat 6a64a54..<3.7 提交>`。
- 本次最终证据：`m37-focused.xml`、`m37-acceptance.xml`、`m37-gate-unit.xml`、`m37-head.json`、`m37-origin.json`、`m37-runtime-boundaries.json`；原始摘要与 compute_done 输出见上文。
- 未运行：仓库所有模块的统一全量、3.7 上的完整 PM/报告全集重跑、独立 `qa:browser` 命令及人工巡检、真实 provider/model、Linux/WSL 和现有 8017 服务。自动页面覆盖来自既有布局/操作流程门禁及 3.2 报告浏览器全集，不冒充人工验收。
- Axe 已在 3.2.P 单项和 3.2 的 218 项 UI 全集中实跑；不再列为因资产缺失而跳过。
- 原始 UI 失败：`m32-ui-full.xml` 为 `1 failed, 217 passed in 1457.47s`；停会恢复接口 400，实际 unrecorded 行数 0 而非 14。其后单项、顺序和完整复验均通过，但无根因结论或修复声明。
