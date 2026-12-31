# Design

## Context

目标与验收见 [proposal.md](proposal.md)。本次复用此前获准的项目层治理 change，把保存候选迁入
`cc8544a4` 归档后基线；不把旧 reporting 暂停叙述或后来用户级工具批次作为当前执行状态。
本 change 的 [tasks.md](tasks.md) 是唯一当前 frontier；完整旧快照只保存在本地。

## Goals / Non-Goals

- 一个共享合同，按条件加载领域规则；默认单执行者，保留实质独立审查与人类验收。
- 当前 reporting selected delivery 已关闭，RF follow-ups 独立 OPEN；不重建旧 active change。
- 不改变产品规范、冻结 oracle、文件限额、解释器/fixture 隔离、用户暂停或 owned-process 边界。
- 不做用户级 memory、工具、全局 B、真实 runtime/data 或发布操作。

## Decisions

1. **按需拆分，不删除约束。** UI 细则移入 frontend contract；Windows 资格规则移入明确适用范围的
   reference。原来源/预算/期限/解释器约束仍按原任务生效，历史参考不授予新的执行权限。
2. **合并候选，不覆盖归档收尾。** 逐路径核对保存基线与当前基线。保留 `AI_CONTRACT.md` closure 导航；
   repo context 和 Windows reference 指向现有归档。reporting guide 仅改两个迁移锚点，其他字节不动。
   BKM 新增 supersession 引用本 proposal/design，不引用私人日记；历史正文和命令不变。
3. **保留 fail-closed。** G2 必需选定检查 PASS、输入稳定、资源/清理合格及相关未知已解决或保守覆盖，
   才恢复对应余项。这是已有协调判断，不新增批准仪式、hook、注册器或更宽执行权限。
4. **验证服从声明。** Release 表格及正文只约束 product/release 声明。纯治理文档使用声明的静态/镜像
   检查，绝不称 Full Local Gate；`repository-test-gates` 规范（含第45–63行）完全不改。
5. **候选和验证分开。** 36个选定路径以外不改。排除三份私人/旧 reporting 文件，不带入 snapshot、patch
   或工具历史。旧验证不证明新候选；新的命令、输出与 source/diff hash 留在本地 preservation 证据目录。
6. **单一 frontier，独立集成决定。** 本 tasks 只记录本候选当前状态和证据位置，不复制旧工具批次。
   用户已授权实施和限定验证，但未授权 commit/push/merge/archive/worktree 删除。

## Validation

- 串行运行选定解释器的隔离 pytest，仅 `scripts/tests/test_skill_copies.py`，预期6例。
  使用 `-I -B`、`--confcutdir scripts/tests`、禁用 cacheprovider、显式 asyncio fixture scope 和 strict xfail；
  不加载会启动 Django 的根 conftest。
- 检查相关 Markdown 本地链接/片段与迁移目标，验证 R2 mirror bytes、reporting 两个锚点及历史正文保留。
- scoped size/whitespace 包含全部候选新增文件；不提高限制或扩大修改范围以制造 PASS。
- `openspec validate streamline-ai-development-governance --strict`，保留 docs-only `skip_specs: true`。
- 核对 diff allowlist、排除路径、归档/冻结规范未变；本地保存真实失败/限制及最终 source/diff hash。

## Risks / Trade-offs

- 精简误读为放宽安全：核心保留授权、数据、未知提交、所有权和验收，迁移页仍按范围绑定。
- 旧文件覆盖归档路径：按当前文件迁移并检查实际目标，不根据旧 active 路径猜测。
- 静态 PASS 被夸大：只声明候选文档/入口/镜像验证，不推断产品、模型、runtime 或 Full Local Gate。
- 历史正文存在旧命令/外部引用：保留其原样并标记历史，不执行或用本次范围修复无关历史。

## Handoff

完成有界修改和限定验证后向上级返回 diff、文件范围、实际结果与未解决事项。
独立复审与用户集成决定尚未发生；检查结果不使任何 RF、全局批次或发布动作自动恢复。
