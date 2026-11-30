# Spec Delta

## Purpose

定义 Dashboard 模块边界门禁的契约：模块之间的导入只能沿允许的方向、只能落在对方的公开接口上；违规数只能
通过只减不增的基线、显式登记的改名和会到期的例外来管理，任何绕过都会让门禁失败。

## ADDED Requirements

### Requirement: Gate reports new boundary violations

门禁 SHALL 检查扫描范围内每个 Python 文件的导入：
- 扫描范围是 git 已跟踪文件与未被忽略的未跟踪文件中，位于 `roots` 之下、不匹配 `exclude` 的 `.py` 文件；
- 目标属于其他分组时，来源分组 MUST 在 `allow` 中允许该分组，且目标文件 MUST 匹配该分组的 `public` 模式；
- 没有被基线或未到期例外覆盖的违规 SHALL 报告为 `new_violation`。

门禁 SHALL 把报告写到 `--output` 指定的新 JSON 文件，并列出每个问题的 code、path、rule 与 target。
有问题时退出码 SHALL 为 1，没有问题时 SHALL 为 0。

#### Scenario: New private import fails the gate

- **WHEN** 仓库基线为空，`beta` 允许依赖 `alpha`，`alpha` 只公开 `alpha/api.py`；新文件 `beta/impl.py`
  导入 `alpha.internal` 后运行 `--gate`
- **THEN** 门禁 SHALL 以退出码 1 结束
- **AND** 报告 SHALL 含一条 `new_violation`：path 为 `beta/impl.py`，rule 为 `not_public`，target 为
  `alpha/internal.py`

### Requirement: Invalid invocations exit 2 without side effects

每次调用 MUST 恰好指定 `--gate` 或 `--write-baseline` 中的一个；门禁模式 SHALL NOT 写基线文件。
以下情况 SHALL 以退出码 2 结束，并且 SHALL NOT 修改基线文件、例外文件或配置文件：
- 两个模式同时指定或都未指定；
- 规则文件缺失或格式错误；
- `--output` 指向已存在的路径；
- 无法确定 merge-base。

#### Scenario: Combined gate and write-baseline is refused

- **WHEN** 同时指定 `--gate` 与 `--write-baseline` 运行
- **THEN** 进程 SHALL 以退出码 2 结束
- **AND** 基线文件的字节 SHALL 保持不变

### Requirement: New violations pass only through unexpired exceptions

新增违规只有被例外清单中未到期的条目覆盖时才放行：
- 每个例外条目 MUST 恰好包含 `path`、`rule`、`target`、`wp`、`reason`、`expires_on` 六个字段；
- 条目按 `(path, rule, target)` 匹配；
- 当天日期晚于 `expires_on` 时，条目即为到期。

每个到期条目 SHALL 报告为 `exception_expired`，并且不覆盖任何违规。门禁 SHALL NOT 提供按分组放行新增违规的参数。

#### Scenario: Exception expiry decides whether a new violation passes

- **WHEN** 新增一条违规，然后分别在三种条件下运行门禁：带 `--allow-new beta` 参数；带一条 `expires_on`
  为昨天的覆盖例外；带一条 `expires_on` 为 30 天后的覆盖例外
- **THEN** 带 `--allow-new` 的运行 SHALL 以非零退出码结束
- **AND** 例外已到期的运行 SHALL 以退出码 1 结束，并报告 `exception_expired`
- **AND** 例外未到期的运行 SHALL 以退出码 0 结束

### Requirement: File renames are registered explicitly

文件改名 SHALL 用可重复的 `--rename OLD=NEW` 显式登记，两个参数都是仓库相对的 POSIX 文件路径。
- OLD MUST 存在于 merge-base 且不在工作树中；NEW MUST 不在 merge-base 且存在于工作树中；不满足时 SHALL 以退出码 2 结束。
- 登记的改名 SHALL 同时映射 merge-base 基线条目的 `path` 与 `target`。
- 没有登记的改名 SHALL 表现为一条新增违规加一条过期基线条目。

#### Scenario: Moved file needs a registered rename

- **WHEN** 基线中有违规的文件 `beta/legacy.py` 被 `git mv` 为 `beta/moved.py`
- **THEN** 不带 `--rename` 的门禁 SHALL 报告 path 为 `beta/moved.py` 的 `new_violation`，以及 `stale_baseline`
- **AND** 不带 `--rename` 的 `--write-baseline` SHALL 以退出码 2 结束
- **AND** `--write-baseline --rename beta/legacy.py=beta/moved.py` SHALL 以退出码 0 结束，并把该条目移到
  `beta/moved.py`
- **AND** 之后带相同 `--rename` 的门禁 SHALL 以退出码 0 结束；不带时 SHALL 报告 `baseline_widened`
- **AND** OLD 仍存在于工作树中的 `--rename` SHALL 以退出码 2 结束

### Requirement: Baseline only shrinks

工作基线 SHALL 是 merge-base 基线按已登记改名映射后的子多重集，比较键为 `(path, rule, target)`。
- 门禁 SHALL 把多出的条目报告为 `baseline_widened`，把没有对应违规的条目报告为 `stale_baseline`。
- `--write-baseline` SHALL 只写入当前违规中未被未到期例外覆盖的部分；结果超出映射后的 merge-base 基线时，SHALL 以退出码 2 结束且不修改文件。
- merge-base 没有基线时，允许首次建立基线。

#### Scenario: Widened baseline is rejected

- **WHEN** 新增一条违规，并手工把它加入工作基线后运行门禁
- **THEN** 门禁 SHALL 以退出码 1 结束并报告 `baseline_widened`
- **AND** 基线恢复原样后，对同一新增违规运行 `--write-baseline` SHALL 以退出码 2 结束，且基线文件的字节保持不变

### Requirement: Config relaxation needs an unexpired exception

门禁 SHALL 把工作配置与 merge-base 配置逐项比较。以下变化属于放宽：
- 新增：`exclude` 或 composition 模式、分组的 `tests`/`public` 模式、`allow` 目标；
- 新增或删除：分组的 `files` 模式；
- 删除：`roots` 条目、已开启的检查。

每个放宽项 SHALL 报告为 `config_relaxed`，除非有覆盖它的未到期例外：`rule` 为 `config_relaxed`，`path` 为
`.github/module-boundaries.json`，`target` 为该放宽项的键。收紧配置 SHALL NOT 产生问题。merge-base 没有配置时
跳过这项比较。

#### Scenario: Relaxed config fails without a covering exception

- **WHEN** 工作配置在 `beta` 的 `allow` 中加入 `gamma` 后运行门禁
- **THEN** 门禁 SHALL 以退出码 1 结束，并报告 target 为 `allow:beta->gamma` 的 `config_relaxed`
- **AND** 加入一条覆盖它的未到期 `config_relaxed` 例外后，门禁 SHALL 以退出码 0 结束
- **AND** 只删除一个未被使用的 `allow` 目标时，门禁 SHALL 以退出码 0 结束

### Requirement: Production code does not depend on scripts

生产代码指仓库根目录下除 `scripts/` 以外各目录中的非测试 Python 文件；测试文件指位于 `tests` 目录中、
名为 `test_*.py` 或 `conftest.py` 的文件。生产代码：
- SHALL NOT 导入 `scripts` 包；
- SHALL NOT 以裸模块名导入 `scripts/` 下的模块或包；
- SHALL NOT 修改 `sys.path`。

生产分组中除 composition 角色文件以外的文件新增对 `scripts/` 文件的导入，门禁 SHALL 报告为 `new_violation`；
composition 角色文件由上面三条禁令约束。基线 SHALL NOT 含 target 位于 `scripts/` 的条目。

#### Scenario: Production modules cannot import scripts

- **WHEN** 把仓库的规则配置放进合成仓库，在每个生产分组下各加一个导入 `scripts.helper` 的非 composition 文件，
  然后运行门禁
- **THEN** 每个这样的文件 SHALL 报告一条 target 为 `scripts/helper.py` 的 `new_violation`
- **AND** 在真实仓库中，基线 SHALL 不含 target 以 `scripts/` 开头的条目；生产代码 SHALL 不导入 `scripts`、
  不以裸模块名导入 `scripts/` 下的模块，也不修改 `sys.path`

### Requirement: jira_history references scope config by string

`jira_history/models.py` SHALL NOT 导入 `bug_metrics`；它指向 scope 配置的每个外键 SHALL 使用字符串引用
`"bug_metrics.JiraScopeConfig"`。这项改动 SHALL NOT 产生新的迁移；基线 SHALL NOT 含
`jira_history/models.py` 指向 `bug_metrics/models.py` 的条目。

#### Scenario: Scope config foreign keys use a string reference

- **WHEN** 检查 `jira_history/models.py`，并对 `jira_history` 与 `bug_metrics` 运行 `makemigrations --check --dry-run`
- **THEN** 该文件 SHALL 不导入 `bug_metrics`，并且至少有 3 个外键使用 `"bug_metrics.JiraScopeConfig"`
- **AND** `makemigrations` SHALL 报告没有变化
- **AND** 基线 SHALL 不含 `jira_history/models.py` 指向 `bug_metrics/models.py` 的条目

### Requirement: Repository passes its gate and the baseline never grows

仓库当前状态 SHALL 通过自己的门禁。基线首次建立之后，每次提交修改基线文件时，基线条目数 SHALL NOT 增加。

#### Scenario: Repository passes its gate and baseline never grows

- **WHEN** 以 `--base-ref HEAD` 对真实仓库运行门禁，并按 first-parent 历史读出基线文件的每个已提交版本
- **THEN** 门禁 SHALL 以退出码 0 结束
- **AND** 已提交版本从旧到新排列、再接上工作树版本后，SHALL 至少有一个版本，且条目数 SHALL 不增加

### Requirement: ui_web and bug_metrics api imports stay within boundaries

ui_web 的生产代码 SHALL 只导入其他分组的公开文件；`bug_metrics/app/api/` SHALL NOT 导入
`provider_sync/models.py` 或 `jira_sync/models.py`。基线与例外清单都 SHALL NOT 含 path 以 `ui_web/` 开头的条目，
也 SHALL NOT 含 path 以 `bug_metrics/app/api/` 开头、target 为这两个 `models.py` 之一的条目。

#### Scenario: Cleared module edges stay cleared

- **WHEN** 读取真实仓库的基线与例外清单
- **THEN** 两个文件 SHALL 都不含 path 以 `ui_web/` 开头的条目
- **AND** 两个文件 SHALL 都不含 path 以 `bug_metrics/app/api/` 开头、target 为 `provider_sync/models.py` 或
  `jira_sync/models.py` 的条目
