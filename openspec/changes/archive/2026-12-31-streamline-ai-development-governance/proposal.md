# Proposal

## Why

开发合同、角色适配、验证流程与历史资格轨道混在一起，容易让普通治理工作加载无关细则或误选业务门禁。
此前项目层 A 清理已获批准；本次只把保存的项目治理候选迁入当前 reporting 归档后的基线并验证，
供独立审阅和单独的集成决定使用。旧批准不扩大为全局 B、记忆整理、工具更新或产品执行授权。

## What Changes

- 保留一个共享 `AI_CONTRACT.md`，通过根入口与按需索引链接 UI 和特定 Windows 资格规则。
- 按合同、数据、安全或跨项目影响选择 R2；默认单执行者负责实现与相关验证，必要独立审查不取消。
- 精简角色和 R2 skill，保持 `.agents` / `.claude` R2 镜像字节一致。
- 按实际消费者与声明选验证，保留 G2 fail-closed 条件；纯治理静态 PASS 不是 Full Local Gate。
- 在当前基线上保留 reporting closure/归档导航；reporting guide 只迁移两个治理锚点。
- 用本 change 的 proposal/design/tasks 表达当前治理候选，不带入私人清理日记或旧工具执行历史。

## Capabilities

### New Capabilities

无新增产品能力。此变更是治理文档、角色指令及静态入口/镜像测试整理，使用 `skip_specs: true`。
不创建产品 requirement、feature list 或虚构的行为验收 oracle。

### Modified Capabilities

无产品 spec 变更。`repository-test-gates` 的测试入口、警告规则和 Full Local Gate 覆盖/完成条件不变。

## Impact

候选范围限于已选定的 36 个路径：根入口、项目治理/角色/R2 skills、两份开发说明、两份验证说明、
本 OpenSpec change 和 `scripts/tests/test_skill_copies.py`。保存的 39 个源文件中，私人清理日记、
旧 reporting 治理执行历史和旧 reporting tasks 三个路径完全排除，不重建 active reporting change。

Reporting selected delivery 已关闭，见 [closure](../../../docs/reporting-closure-2026-12-31.md)；
[RF01–RF05](../../../docs/reporting-retained-followups-2026-12-31.md) 独立 OPEN，不因治理修改启动。

## Non-goals

- 不修改产品、runtime/profile、冻结验收、feature list、当前 reporting closure 或归档内容。
- 不访问真实 runtime/data，不调用 provider/model，不运行 browser/native/SYN/REAL 或历史 644 sweep。
- 不读取/修改用户级 memory/settings/hooks，不做共享工具安装、配置、模型或其他全局 B 工作。
- 不提交、推送、合并、归档或删除 worktree；候选检查不等于集成批准。
- 不宣称静态检查证明模型效果、性能收益、真实业务或全产品通过。

## Acceptance

1. 小核心与按需引用完整保留安全边界、选择解释器/no-dotenv、host 隔离、L2 禁止及原任务限额。
2. 当前 closure/归档链接有效；reporting guide 只有两个锚点迁移，BKM 历史正文/命令保持不变。
3. G2 仅在必需选定检查 PASS、输入稳定、资源/清理合格且相关未知已解决或保守覆盖后恢复对应余项。
4. 两份 R2 skill 字节一致；限定入口/镜像测试为本候选新执行的 6 例，不借用旧 10/10 结果。
5. 相关 Markdown 链接/片段、包含新增文件的 scoped size/whitespace 及本 change strict 验证如实记录。
6. 提交有界 diff/文件范围和实际结果供上级审阅；集成、人类验收、发布及归档保持未授权状态。
