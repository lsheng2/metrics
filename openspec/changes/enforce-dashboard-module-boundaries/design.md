# Design

## Context

动机见 proposal.md 的 Why 部分，行为契约见 `specs/module-boundary-gate/spec.md`。以下是影响方案的现状与约束：

- 原型 `check_module_boundaries.py` 来自评审手册 C.2，不在仓库中。它按文件系统遍历扫描，对 AST 导入做分组判定，
  按 `(path, rule, target)` 比对基线。它有五个可以绕过的口子：`--write-baseline`、`--allow-new`、文件改名、
  基线整体替换、配置放宽。
- 现有 `scripts/check_embedded_runtime_boundaries.py` 零容忍地负责六条 runtime 规则：`private_runtime`、
  `base_app_import`、`runtime_owner`、`host_dependency`、`domain_framework`、`loop_runner`。它的 CLI 约定是：
  `--root` 与 `--output` 必填；`--output` 必须是尚不存在的 `.json` 文件；参数错误以退出码 2 结束；结果以退出码 0/1 表示。
- 仓库没有 CI 和 git hook。提交前门禁写在 `AI_CONTRACT.md` §4，由开发者在本地运行。
- 生产代码对 `scripts/` 的依赖共两处：
  - `bug_metrics/app/api/ai_dashboard_composition_rules.py` 先改写 `sys.path`，再导入
    `scripts.grafana_artifact_contract` 与 `scripts.grafana_render_config`；
  - `ui_web/workbench_service_status.py` 从 `scripts.service_lifecycle_engine` 导入 10 个名字。
- Grafana 模块只依赖标准库，dataclass 已是 `frozen=True, slots=True`。它们之间用裸模块名互相导入，这正是需要改写
  `sys.path` 的原因。它们的测试位于 `bug_metrics/tests/test_grafana_*.py`，通过 `spec_from_file_location` 加载 `scripts/` 下的文件。
- `scripts/service_lifecycle_engine/` 共 26 个已跟踪文件（24 个 `.py`），不依赖任何框架。包外有 45 个文件、73 行导入
  引用它，分布在 `scripts/`、`scripts/tests/`、`scripts/validation/`、ai_host 测试、PM 测试和 ui_web。包内只有
  `controlled_stop.py:11-15` 改写 `sys.path`；`scripts/e2e_bug_trend.services.json:20` 按路径运行它。
- `jira_history/models.py:3` 导入 `bug_metrics.models.JiraScopeConfig`，它只在 :11、:39、:54 三个外键里使用。
- `bug_metrics/app/api/` 计算删除影响时读取下游模块的表：`provider_profile_config.py:151-154` 读 provider_sync 的
  四个模型，`scope_config.py:179` 读 `JiraSyncCursor`。provider_sync 与 jira_sync 都允许依赖 bug_metrics，
  反方向不允许；`bug_metrics/app/api/__init__.py` 另经 `provider_sync.app.api` 依赖 provider_sync。

## Goals / Non-Goals

**Goals:**

- 新门禁只负责分组、`allow` 与 `public` 规则和 ratchet。每条规则只有一个门禁作为真相源。
- 五个口子各由一个会失败的验收测试守住（EXP-2 至 EXP-6）。
- 门禁结果确定：同一棵树总是得到同一份报告；报告不含时间戳；问题与违规都排序输出。

**Non-Goals:**

- 不检测动态导入（`importlib`、`spec_from_file_location`）。
- 不设例外有效期上限。
- 门禁不运行 `git fetch`，也不访问网络。

## Decisions

### D1：独立门禁，不并入 runtime 门禁

新建 `scripts/check_module_boundaries.py`，单文件不超过 400 行；必要时把支持代码拆到同级的
`scripts/module_boundaries_support.py`。门禁沿用现有门禁的写法：把仓库根加入 `sys.path`，再导入 `scripts.*`，因为它以 `-I` 运行。
门禁复用 `scripts/runtime_check_support.py` 的输出约定。

- 拒绝的方案：把新规则并入 `check_embedded_runtime_boundaries.py`。原因有两点：零容忍规则和 ratchet 规则的失败语义不同；合并后文件会超过 400 行。

### D2：新配置不重复 runtime 规则

原型配置中的 `forbidden_imports`、`forbidden_calls`、`external_owners`，以及分组的 `external` 字段和
`checks.private_symbol`，在新配置中删除。runtime 门禁仍是这些规则的唯一真相源，例如新建的
`bug_metrics/app/domain/grafana/` 自动受 `domain_framework` 约束。配置中出现未知键时以退出码 2 结束。

- 拒绝的方案：保留原型的全部规则。这样同一条规则会有两个真相源，修改时容易漂移；runtime 规则本来就要求零违规，也不需要 ratchet。

### D3：配置模型

保留的顶层键：`schema_version`（固定为 1）、`roots`、`exclude`、`roles.composition`、`checks.test_edges`、`groups`。
`groups` 是以分组名为键的 JSON 对象；分组名与归属模式沿用原型，包括认领 `scripts/**` 与 `manage.py` 的 `tooling`。

每个分组 MUST 声明 `files`、`tests`、`allow`、`public` 四个字段：
- 原型中缺少 `public` 的 6 个 PM 子组，改为把自己的 `files` 模式写进 `public`，语义不变；
- 带点号的分组 MUST 有对应的父分组；
- `allow` 中的目标 MUST 指向已知分组，或写成 `*`、`x.*` 形式；
- 顶层 `allow` 图 MUST 无环。

继承原型的判定语义：
- glob 转换：`**/` → `(?:.*/)?`，`**` → `.*`，`*` → `[^/]*`；
- 文件归属：最具体的模式胜出，同样具体时报告 `ambiguous_claim`；
- 分组匹配：`*` 只匹配不带点号的分组名，`x.*` 匹配 `x` 与 `x.<任意>`；
- 导入解析：解析到索引中最长的匹配模块；
- 跳过：同分组的边、composition 角色文件的边，以及 `test_edges` 为 false 时测试文件的边；
- 分组比较：两端顶层分组不同时，比较顶层分组；相同时比较子分组；
- 违规判定：来源分组的 `allow` 不允许目标分组时为 `not_allowed`，目标文件不匹配目标分组的 `public` 时为 `not_public`；
- 文件级规则 `unclaimed`、`ambiguous_claim`、`unparseable` 的 target 为空串。

### D4：扫描集合来自 git

扫描集合取 `git ls-files --cached --others --exclude-standard` 中位于 `roots` 之下的 `.py` 文件，去掉匹配
`exclude` 的文件，再去掉已从工作树删除的文件。

- 拒绝的方案：文件系统遍历。它会扫到被忽略的临时文件，结果也与 merge-base 视图不一致。
- 影响：违规数可能与原型的 123 不同。M1 必须报告实际条数并解释差异。

### D5：输入文件与格式

三个输入文件的路径固定，门禁不提供覆盖路径的参数：

| 文件 | 格式 |
|---|---|
| `.github/module-boundaries.json` | 规则配置，不超过 220 行 |
| `.github/module-boundaries.baseline.json` | JSON 数组，每行一个 `{"path","rule","target"}` 对象，按键排序，不含行号；按多重集比较 |
| `.github/module-boundaries.exceptions.json` | JSON 数组，每个条目恰好包含 `path`、`rule`、`target`、`wp`、`reason`、`expires_on`（`YYYY-MM-DD`）；`wp` 与 `reason` 不能为空 |

- 任一文件缺失或格式错误时，以退出码 2 结束。
- 一个未到期的例外覆盖同一键的全部违规。
- `.github/CODEOWNERS` 把这三个文件指派给 `@lsheng2`。
- 拒绝的方案：在基线中保留行号。这会让代码移动行时也改动基线。

### D6：CLI

```
python -I scripts/check_module_boundaries.py --root <repo>
    (--gate --output <new.json> | --write-baseline)
    [--base-ref <ref>] [--rename OLD=NEW ...]
```

- `--base-ref` 默认为 `origin/main`。merge-base 取 `git merge-base HEAD <ref>`，失败时以退出码 2 结束。
  merge-base 上的文件版本用 `git show <sha>:<path>` 读取。
- `--output` 只在 `--gate` 模式下使用，且 MUST 是尚不存在的 `.json` 文件；用于 `--write-baseline` 时以退出码 2 结束。
- `--rename` 可重复使用，校验规则见 spec。登记的改名映射 merge-base 基线条目的 `path` 与 `target`，不改写工作基线。
  开发者用 `--write-baseline --rename` 重写工作基线；推送前的门禁运行要带相同的 `--rename`。
- 拒绝的方案：
  - 用 `git diff -M` 自动识别改名。它依赖相似度启发式，结果不可审；
  - 保留 `--allow-new`、`--update-baseline`、`--affected`、`--config`、`--baseline`、`--report` 参数。

### D7：门禁判定与报告

**判定规则**

| 问题 | 判定条件 |
|---|---|
| `new_violation` | 违规既不在工作基线中，也没有被未到期例外覆盖 |
| `stale_baseline` | 工作基线条目没有对应的违规 |
| `exception_expired` | 例外已到期，每个到期条目报一次 |
| `baseline_widened` | 工作基线条目不在映射后的 merge-base 基线中；merge-base 没有基线时跳过这项检查 |
| `config_relaxed` | 配置放宽项没有被 `rule` 为 `config_relaxed` 的未到期例外覆盖；merge-base 没有配置时跳过这项检查 |

`passed` 等价于问题列表为空。例外按本地日期判定到期：`date.today()` 晚于 `expires_on` 即到期。

**报告格式**

```json
{"schema_version": 1, "passed": false,
 "base": {"ref": "origin/main", "merge_base": "<sha>"},
 "counts": {"checked_files": 0, "violations": 0, "problems": 0},
 "violations": [{"path": "", "line": 0, "rule": "", "target": "", "source_group": "", "target_group": "", "status": "baselined|excepted|new"}],
 "problems": [{"code": "", "path": "", "rule": "", "target": "", "detail": ""}]}
```

**`--write-baseline` 模式**

- 写入的内容是：当前违规减去被未到期例外覆盖的部分，按键排序。
- 结果 MUST 是映射后 merge-base 基线的子多重集；不满足时以退出码 2 结束，并且不改文件。
- merge-base 没有基线时，允许首次建立基线。

### D8：配置放宽项

放宽项的键与判定如下：

| 键 | 何时算放宽 |
|---|---|
| `exclude:<p>`、`composition:<p>` | 新增 |
| `tests:<g>:<p>`、`public:<g>:<p>` | 新增 |
| `files:<g>:<p>` | 新增或删除（归属变化可能把文件移到更宽松的分组） |
| `allow:<g>-><x>` | 新增；merge-base 中同一分组已有相同条目，或已有 `*` 且 `x` 不带点号时，不算 |
| `root:<p>` | 删除 |
| `check:test_edges` | 由 true 改为 false |

- 拒绝的方案：
  - 用 ADR 文件作为另一条豁免途径。ADR 的理由改为写在例外条目的 `wp` 与 `reason` 中，只保留一种可审计的登记方式；
  - 提供可选的 `--diff-config` 参数。配置比较始终执行。

### D9：M2 落点（需在 Checkpoint 1 确认）

**Grafana**

- 6 个模块移入 `bug_metrics/app/domain/grafana/`，去掉 `grafana_` 前缀：`artifact_contract`、`render_config`、
  `evidence_contract`、`provider_chart_contract`、`render_columns`、`render_config_contracts`。
  选择这个位置有三点理由：bug_metrics 是唯一的生产调用方；这些模块的测试已经在 bug_metrics；其他模块也采用 `<module>/app/domain/` 的结构。
- 模块之间的裸名导入改为包内导入；删除 `sys.path` 改写逻辑。
- `grafana_render_config.py` 的 `main()`（:361-377）改为新 CLI `scripts/render_grafana_dashboard.py`；
  `ops/grafana/README.md:16` 同步更新。
- `validate_grafana_artifacts.py` 等脚本从新位置导入。`grafana_e2e_runtime.py` 只被脚本使用，留在 `scripts/`。
- 拒绝的方案：新建顶层 `grafana_contracts/` 包。这会多出一个没有模块归属的 owner，还要新增一项配置放宽。

**service_lifecycle_engine**

- 用 `git mv` 把整个包移到仓库根目录，成为不依赖框架的库包 `service_lifecycle_engine/`。
- 新增分组 `service_lifecycle_engine`：`allow []`，`public ["service_lifecycle_engine/__init__.py"]`，`tests []`。
  新增的 `files` 与 `public` 两项放宽各配一条 `config_relaxed` 例外。
- 删除 `controlled_stop.py:11-15` 的 `sys.path` 改写，包内只用相对导入。新增 `scripts/stop_owned_process.py`：它把仓库根
  加入 `sys.path` 后调用 `service_lifecycle_engine.controlled_stop.main()`。`scripts/e2e_bug_trend.services.json:20`
  的 `stop_command`，以及 `scripts/tests/test_service_lifecycle_controlled_stop.py:36`、`:60` 的路径都改指向它。
- 直接运行的脚本改为把仓库根加入 `sys.path`；45 个文件中的 73 行导入一次性更新。
- 在飞变更 `embed-ai-base-runtime-in-process` 的 `windows-close-dag.json` 被 launcher 测试读取，同步更新路径；该变更的
  evidence 回执保持旧路径。`docs/architecture/local-runtime-instance-isolation.md` 等现行文档同步更新。
- spec 要求它能被下游项目按源码复用；顶层库包最符合这个要求。
- 拒绝的方案：
  - 移入 ui_web：归属错误，这是运维引擎，不是 UI 代码；
  - 在 ui_web 复制一份读取逻辑：会出现两套实现；
  - 拆出只读侧：推迟，不在本变更范围内；
  - `stop_command` 改用 `python -m service_lifecycle_engine.controlled_stop`：结果依赖调用时的工作目录。

**AI_CONTRACT 措辞**

`AI_CONTRACT.md` §2 只写了"模块经 `app/api/` 通信"，但现有配置中 `metrics` 与 `ai_host` 的 `public` 已经不在 `app/api/` 下。M1 在 §2 增加一句：
强制执行的边界图是 `.github/module-boundaries.json`；不依赖框架的库包只公开包根。§4 的提交前门禁中加入本门禁。

### D10：DK2

删除 `jira_history/models.py:3` 的导入，三个外键改为字符串 `"bug_metrics.JiraScopeConfig"`。Django 对外键目标的序列化结果
不变，所以不会产生迁移；EXP-8 用 `makemigrations --check --dry-run` 验证这一点。

### D11：M3 按目标模块分批

M3 拆成 7 个提交，每个提交是一个里程碑，合起来按一个里程碑计预算：

1. ui_web 指向 tasks、project_management、forecast、pull_requests、velocity、bug_metrics 的违规各一个提交，按这个顺序。
   条数以 M1 生成的基线为准，原型的计数依次是 22、10、8、5、4、3。
2. 最后一个提交按 D12 去掉 `bug_metrics/app/api/` 对两个下游 `models.py` 的导入。

每个提交只在目标模块的 `app/api/` 增加 ui_web 需要的公开名字，不改变行为；然后改 ui_web 的导入，并用 `--write-baseline`
收缩基线。

- 拒绝的方案：按 ui_web 文件分批。一个文件常同时引用多个模块，同一个目标模块的公开接口会在多个提交中反复修改。

### D12：删除影响改由下游模块提供计数

r21 §12.4 建议把两条 `models.py` 导入改经对方的 `app/api/`。但 bug_metrics 到 provider_sync、jira_sync 的方向本身
不被允许：改走 `app/api/` 后违规仍在，只是换了键，门禁会把它报告为新增违规。所以改为反转依赖方向：

- `bug_metrics/app/api/` 定义删除影响计数端口与注册入口：给定 scope 或 profile，返回 `{计数名: 条数}`；
- provider_sync 与 jira_sync 在各自的 `app/api/` 中实现这个端口，并在各自的 `AppConfig.ready()` 中注册。下游依赖
  bug_metrics 是允许的方向，而且每个 Django 进程（Web、管理命令、测试）都会执行 `ready()`。

`ScopeDeleteImpact` 与 `ProviderProfileDeleteImpact` 的字段和计数保持不变。删除影响是删除前的安全预览：缺少某项计数的
注册时，查询以错误结束，不返回少算的结果。现有删除影响测试必须仍然通过。`bug_metrics/app/api/__init__.py` 经
`provider_sync.app.api` 的依赖不在本变更范围内。

- 拒绝的方案：
  - 改经对方 `app/api/`：方向仍然违规；
  - 用 `apps.get_model` 动态取模型：门禁看不到，等于绕过；
  - 在 `allow` 中加入反方向：顶层 `allow` 图会出现环；
  - 在 composition 文件中注册：不经过该文件的入口（如部分管理命令）会缺少注册。

## Risks / Trade-offs

- [本地 `origin/main` 过旧时，merge-base 也偏旧，可以重新放宽已修掉的违规] → 报告记录 `base.ref` 与 `merge_base`；`AI_CONTRACT.md` §4 要求运行门禁前先
  fetch；EXP-9 按 first-parent 历史检查基线条目数不增加。
- [owner 推送之前，`origin/main` 没有配置与基线，以默认基准运行会跳过 `baseline_widened` 与 `config_relaxed`] → 每个里程碑的门禁与
  `--write-baseline` 另以 `--base-ref HEAD` 运行，逐提交比较；EXP-9 同样以 `--base-ref HEAD` 运行。
- [动态导入不可见] → 依靠代码评审；EXP-7 禁止生产代码改写 `sys.path`。
- [没有 CI 和分支保护时，CODEOWNERS 不会被强制执行] → owner 审查三个规则文件。远端 CI 是本变更的非目标。
- [收紧配置可能暴露旧违规，而这些违规不能补进基线] → 修掉，或登记有期限的例外。这是有意的约束：首次建立之后，基线只减不增。
- [基线文件有 220 行上限] → 首次建立时约 125 行；基线只减不增。
- [例外没有有效期上限] → 由 CODEOWNERS 审查；以后需要时可以作为收紧单独加入。
- [`config_relaxed` 例外在合入后会一直留到到期] → 到期后门禁报告 `exception_expired`，迫使删除。

## Migration Plan

- 每个里程碑是一个可以单独 `git revert` 的提交。
- DK2 不产生数据迁移。
- 搬迁一次性完成，不留转发模块。
- 归档变更与历史回执中的旧路径保持不变（`AI_CONTRACT.md` §4）。

## Open Questions

无。D9、D11、D12 由评审代 owner 拟定，在 Checkpoint 1 一并确认。
