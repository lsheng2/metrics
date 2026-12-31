# Tasks

## Now / Next / Blockers

Now: 36路径项目治理已完成实施、限定验证、父核验、独立复审和用户接受；10/10任务完成，本目录已按docs-only归档，等待收尾提交/远端核对。
Next: 仅发布已授权的独立项目治理提交并核对远端SHA；不把三份本地历史记录、原始patch、日志或用户级配置带入仓库。
Blockers: 无已知源码/静态验证阻塞；实际发布尚未执行。本地保全与工具操作记录不属于本项目治理发布范围。
Scope: 项目治理候选而非产品交付或用户级工具批次；不访问真实 runtime/data，不整理 memory/settings/hooks。

Reporting selected delivery 已 [关闭并归档](../../../docs/reporting-closure-2026-12-31.md)；
[RF01–RF05](../../../docs/reporting-retained-followups-2026-12-31.md) 独立 OPEN，其他停放项不因此恢复。

## 1. Candidate integration

- [x] 1.1 核对保存源39文件，选择36项目治理路径；完全排除私人日记及旧 reporting history/tasks 三路径。
- [x] 1.2 迁入共享入口、核心/按需规则、角色与 R2 镜像，保留授权、解释器/no-dotenv、host 隔离和 L2 禁止。
- [x] 1.3 保留 closure/归档导航；reporting guide 仅迁移两个锚点，BKM supersession 引用 proposal/design。
- [x] 1.4 重写当前 proposal/design/tasks 范围，不导入旧 reporting 暂停或用户级工具批次。
- [x] 1.5 恢复 G2 fail-closed；限定 release 表/正文的 product/release 声明，保持 Full Local Gate 规范不变。

## 2. Candidate validation

- [x] 2.1 选定解释器隔离运行 `scripts/tests/test_skill_copies.py`：6 passed；使用 `--confcutdir scripts/tests`，不加载根 conftest。
- [x] 2.2 88个相关本地链接/片段及36路径边界检查通过；BKM 历史正文/命令和 reporting 非锚点内容保持不变。
- [x] 2.3 scoped size checked=36、whitespace 和本 change OpenSpec strict 通过；包含6个新增文件，不修改限额/规范。
- [x] 2.4 核对最终36路径 diff，将实际命令/结果及 candidate source/diff hash 保存为本地证据，供上级审阅。

## 3. Decision boundary

- [x] 3.1 父核验36路径/实际JUnit与文档结果，独立复审确认四项修正无阻断；用户实际接受候选并单独授权项目治理提交/合并/归档，排除三份本地历史记录及一切全局配置或runtime工作。

## Authority And Evidence

- 此前项目层 A 清理批准及本次精确36路径实施/验证请求是当前依据；不推断全局 B、记忆或工具工作范围。
- `skip_specs: true`；无产品规格变化，不创建 feature list，不修改任何冻结验收或 reporting closure/归档。
- 保存源只是候选出处，旧10/10或工具批次结果不证明本候选；本次验证必须使用当前输入。
- 实际命令/输出和 hashes 保存在本地保全清单的 governance-candidate-validation 附件。
  该目录是证据附件，不是第二执行 ledger，不进入仓库；本文件保持唯一当前 frontier。
- 初次本地链接检查器将新增标题分隔换行误计入 BKM 历史正文；保留失败/诊断，只修检查器后通过，未改历史正文。
  Git 的 LF/CRLF 提示不影响 whitespace PASS，未修改 Git 配置。
- 本 frontier 的结果更新不改变 pytest 的入口/镜像输入，因此复用本次6例结果；更新后复验文档检查。
  未运行产品、browser/native/SYN/REAL、644 sweep 或 Full Local Gate；无此类通过声明。

## Accepted Scope

用户实际接受“接受并独立合入（推荐）”。受审原候选 source SHA为
`347021e4d3279b82811db63850cc832e2c85469f153fdd524c032b29f4c9fe79`，diff SHA为
`d7ef921f1363b0cff618d9d83ab3f08d62e63194233bd9517013d189d29b83ae`。此后仅接受/归档状态和引用位置变化。
这不是全局B、memory/settings/hooks/MCP、产品/真实runtime或冻结验收变更的授权。
