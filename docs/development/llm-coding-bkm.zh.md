# 大模型编码 BKM：从五层流程到“终点 · 护栏 · 节拍”

## 当前入口（2026-12-31）

本页以下保留此前流程演进与机器状态记录，**不是当前执行协议**。当前规则以
[AI_CONTRACT](../../AI_CONTRACT.md)、[按需索引](../../.github/ai-governance/README.md) 和
[R2 skill](../../.agents/skills/r2-change-loop/SKILL.md) 为准；
[治理 proposal](../../openspec/changes/archive/2026-12-31-streamline-ai-development-governance/proposal.md) 与
[design](../../openspec/changes/archive/2026-12-31-streamline-ai-development-governance/design.md) 说明当前项目层候选范围。

- R2由实际合同/数据/安全/跨项目影响决定，不因跨会话或多Agent自动升级。
- 默认一个执行者闭环；角色是按需视角，不是固定交接链。
- docs/tooling的 `skip_specs: true` 不制造产品spec或feature oracle；产品冻结验收仍保留。
- 中途 aggregate `OPEN` 是进度；最终close才要求完整验收。证据按输入有效性复用。
- 只能撤销自己的delta；下文的整文件restore示例不能用于混有既有修改的文件。
- 不按固定context百分比强制交接；当前frontier短写，历史按需查。
- 模型/插件/客户端的历史可用性和安装命令需要重新核验；本次未修改全局设置或运行模型试点。

## 历史流程记录（以下内容保留为背景）

> - **读者**：人。agent 不需要加载本文。agent 遵守的规则在 [`AI_CONTRACT.md`](../../AI_CONTRACT.md)（Dashboard）、AIB 的 `docs/common/AI-Agent-Contract.md`、各入口文件和 [`r2-change-loop`](../../.agents/skills/r2-change-loop/SKILL.md) skill 中。本文与它们不一致时，以它们为准，并修正本文。
> - **范围**：Dashboard（本仓库）与 AIB（`D:\AIGC\Report_creater_agent`，中立 AI 后端 / SDK）。两个仓库用同一套流程，差异见 §4.6 和 §6。
> - **状态**：2026-11-30。新流程已在两个仓库和三类工具（Copilot CLI、Codex CLI / Desktop、Claude Code）中落地；2–4 周的试点还没有开始（§8、§9）。
> - **为什么有这份文档**：此前仓库里没有面向人的大模型编码流程说明。规则散在契约、skill、复盘和维护者本机的研究记录里。本文把它们串起来：旧流程和它的问题、新流程、预期改进、多 agent 并存、迁移到其他机器，以及下一步。

## 0 一页摘要

- **旧流程**是五层叠加：Superpowers 插件 → 全部 7 个 OpenSpec skill → DAG `plan.json` → 角色节点 → “连续两次干净通过”的评审循环。每一层都是对一次真实失败的补丁，合起来规定的是“怎么走”。
- **代价**（基线窗口 10-31..11-27 的实测）：
  - Codex 550 个会话读 skill 共 6828 万字符，其中 `lsheng2-coding-review` 占 58%；
  - 一个 `tasks.md` 涨到 1200 行、174 KB；
  - 新增行中文档占 24% / 46%（Dashboard / AIB），纯文档提交占 41% / 66%；
  - fix 提交有 73% / 63% 同时改了 `openspec/`；
  - AIB 有 90 个 Superpowers 文档，评审循环 9 轮 7 次 FAIL；
  - 关键缺陷 F1 仍然漏过。
- **新流程**只规定三件事，不规定路径：
  - **终点**：验收测试 id，由 `scripts/compute_done.py` 判定，再加人工验收；
  - **护栏**：lane 分级、机械门禁、停止条件、一个生产写者；
  - **节拍**：一个里程碑 = 一个绿色提交；`tasks.md` 的 Now / Next / Blockers 是唯一的会话状态。
- **lane**：R0（bug fix）、R1（模块内小改）、R2（公共契约、数据、安全、跨仓库、跨会话）、spike。只有 R2 走 OpenSpec change 和 `r2-change-loop`。
- **怎样开始**：先定 lane，再按 §4.11 的模板写提示词。R2 仍然用 OpenSpec：`r2-change-loop` 先起草 change 和标为预期失败的验收测试，停在检查点 1 等人批准，批准后才执行。没有另建启动 skill。
- **并行**：人工批准 `tasks.md` 中的 `## Parallel split` 表，契约测试先行，一个 agent 一个 worktree，逐个合并。新工作不再用 DAG。
- **多 agent 并存**：Copilot CLI、Codex CLI / Desktop、Claude Code 都适用，因为流程在仓库文件和 git 里，不在工具状态里。但有三类状态是**每台机器**的：skill 与插件的可见性（Codex 的 skill 隐藏和插件开关、Claude 的用户级 skill 链接）、各工具对目录的信任、个人指令文件（§6、§7）。
- **预期**：skill 读取量降到基线的 50% 以下，修复率不升，不出现第二套计划，change 按时 archive（§8）。
- **下一步**：重新加载 Codex Desktop → `preflight` READY → 2–4 周的试点 → 按结果推广或回滚（§9）。

## 1 背景

### 1.1 文档地图

| 文档 | 作用 | 谁读 |
| --- | --- | --- |
| [`AI_CONTRACT.md`](../../AI_CONTRACT.md) | Dashboard 唯一的开发契约：lane、产品边界、方法规则、安全 | 所有 agent、人 |
| `AGENTS.md`、`CLAUDE.md`、`.github/copilot-instructions.md` | 三类工具的入口，路由到契约（Copilot 入口还带有摘要，§6.4） | 各自的工具 |
| AIB `docs/common/AI-Agent-Contract.md` | AIB 的契约（AIB 的 `AGENTS.md` 指向它） | AIB 中的 agent、人 |
| [`.agents/skills/r2-change-loop/SKILL.md`](../../.agents/skills/r2-change-loop/SKILL.md) | R2 的起草与执行循环 | agent |
| [`.github/skills/README.md`](../../.github/skills/README.md) | skill 放在哪个目录、各工具如何隐藏 skill | 维护者 |
| [`.github/ai-governance/`](../../.github/ai-governance/README.md) | 本地 BKM 小文件：上下文加载、shell、收尾验证、注释 | agent 按需 |
| [`.github/custom-agents.md`](../../.github/custom-agents.md)、`.github/agents/*.agent.md` | 4 个可选角色（两个仓库各一套） | Copilot |
| [`lsheng2-coding-review` 复盘](../../openspec/docs/historical/lsheng2-coding-review-postmortem.zh.md) | 旧评审循环为什么难收敛 | 人 |
| 本文 | 面向人的总览 | 人 |

### 1.2 术语

| 术语 | 含义 |
| --- | --- |
| lane | 工作分级：R0、R1、R2、spike（§4.2）。先定 lane，再决定要写什么 |
| change | `openspec/changes/<id>/` 下的一个 OpenSpec 变更：proposal、delta specs、`tasks.md`；R2 还有 `feature_list.json` |
| ledger | 记录执行状态的文件。新流程只有一个：change 的 `tasks.md`（Now / Next / Blockers） |
| 第二套计划 | `tasks.md` 之外的计划或进度文件，例如 `plan.md`、`docs/superpowers/**`、`.superpowers/**` 下的计划 |
| 门禁（gate） | 能机械判定通过与否的检查：测试、`openspec validate --strict`、size / whitespace 检查、git 钩子、change 自带的检查脚本 |
| skill | 按需加载的指令包（`SKILL.md`）。工具平时只看到名字和描述，用到时才读全文 |
| plugin | 打包 skill、hook、agent 的扩展，按用户或仓库启用。Superpowers 是一个 plugin |
| `feature_list.json` | R2 change 的验收清单：每个验收 id 对应一个 spec scenario 和若干验收测试 id。归验收负责人，没有状态字段 |
| `compute_done.py` | `scripts/compute_done.py`：读 `feature_list.json` 和 JUnit XML，全部验收测试通过时退出 0 |
| 预期失败标记 | 起草时验收测试先标为预期失败：pytest 用非 strict 的 `xfail`，其他测试框架用 skip。trunk 保持绿色，JUnit 记为 skipped，`compute_done.py` 判为未完成。哪个里程碑让测试变绿，就由它删掉标记 |
| trailer | 提交消息末尾的 `OpenSpec-Change: <id>` 行。各 change 共用一个 trunk，工具按它把提交归属到 change |
| 检查点 1 / 2 | 1：人工批准 proposal、验收示例和验收测试（一次性授权），agent 在 `tasks.md` > Decisions 记一行 `Checkpoint 1: approved <date> (<sha>)`；2：人工验收 |
| 跨厂商评审 | 人工验收前，请另一个厂商的模型评审，只报阻断问题 |
| DAG 计划 | 旧流程的 `plan.json`：节点、依赖、`owner_paths`、REPLAN。新工作不再使用 |
| 里程碑 | `tasks.md` 中一个可验证的增量，对应一个绿色提交 |

### 1.3 证据与编号

- 数字来自基线窗口 10-31..11-27 的实测，除非另有说明。
- 下文的 `<paper>` 和 `<pilot>` 指维护者本机 Copilot CLI 会话目录 `~/.copilot/session-state/<session>/files/` 下的 `paper/` 与 `pilot/`，**不在仓库中**：
  - `<paper>/frontier-llm-engineering-paper.md`：论文《规定终点，而非路径》，含外部调研、分析和方法框架；
  - `<paper>/toolchain-decision.md`：工具链决策备忘；
  - `<pilot>/pilot-record.md`：试点记录（判据、日历、口径、基线、回滚）；
  - `<pilot>/research-addendum.md`：调研附录。D1–D24 是决策，R1–R36 是残留问题；本文的 D、R 编号都指它。
- 论文 §3.2 的五条诊断在论文里也编号为 D1–D5，与附录的 D 编号冲突，本文称为“诊断 1–5”。

## 2 旧流程

### 2.1 五层叠加

| 层 | 组件 | 做什么 | 产物 |
| --- | --- | --- | --- |
| 1 | Superpowers 插件 | SessionStart hook 每个会话注入 `using-superpowers`，把任务导向 brainstorming → writing-plans → executing-plans → subagent-driven-development | `docs/superpowers/**`、`.superpowers/**` |
| 2 | 全部 7 个 OpenSpec skill | 路由 `openspec`、propose、explore、apply、update、sync、archive | `openspec/changes/<id>/` 下的 proposal、design、specs、`tasks.md` |
| 3 | DAG 计划 | `lsheng2-dag-based-planning`：节点、依赖、`owner_paths`、REPLAN；`check-planning.ps1` 和 `test-planning.ps1` 校验 | `plan.json`、`w*-replan.*`、节点表 |
| 4 | 角色节点 | `lsheng2-multiagent-creation` 和 4 个角色 agent 按 `PLAN.R`、`W*.N*`、`W*.VA`、`W*.R`、`W*.REPLAN`、`CLOSE.R` 分工 | 每个节点的 handoff 和证据 |
| 5 | 评审循环 | `lsheng2-coding-review` 的精确通过：连续两次干净通过才算完成 | 评审记录、多轮修复 |

一个 R2 change 在旧流程中的典型路径（示意）：

```text
SessionStart 注入 → brainstorming → writing-plans（docs/superpowers/plans/*.md）
→ openspec propose（proposal / design / specs / tasks.md）
→ DAG plan.json（节点、owner_paths）→ check-planning.ps1
→ PLAN.R 评审 → W1.N1… 实现 → W1.VA 验证 → W1.R 评审 → W1.REPLAN → …
→ coding-review 精确通过循环（连续 2 次干净）→ CLOSE.R
```

### 2.2 为什么会长成这样

- 每一层都对应一次真实的失败：
  - 会话之间丢上下文 → `tasks.md` 越写越长，按日期堆叙事段；
  - 并行 agent 互相覆盖 → DAG 和 `owner_paths`；
  - 评审漏问题 → 精确通过循环；
  - 评审难收敛 → [复盘](../../openspec/docs/historical/lsheng2-coding-review-postmortem.zh.md)提出再加一个 “Preflight Review Planning Pass”。
- 这些补丁有一个共同点：都在规定“怎么走”（步骤、文件、角色、轮次），而不是“走到哪里算完”。每加一层，模型写第一行代码之前要读的流程文字更多，产出的过程文档也更多。
- 复盘本身就是例子：评审 9 轮，7 次 FAIL、2 次 PASS，累计 P1=5、P2=6、P3=1，同一类问题（新增 authority 只覆盖了部分 producer / consumer 路径）一轮一轮串行冒出来。复盘也指出真正起作用的是 gate / 脚本层：它机械地拦住了假 PASS 和没有闭环的 finding。

### 2.3 有效、保留的做法

- fix 必带测试：10-01 以来的 fix 提交，Dashboard 40/40，AIB 14/16。
- 机械门禁：size / whitespace 检查、design system 与 i18n 测试门禁、`openspec validate`。
- 止损规则：两次等价失败就换假设；60 分钟复盘（`AI_CONTRACT.md` §5）。
- 一个生产写者；模块之间只通过 `app/api/` 公共 API 通信。
- `openspec/specs/` 作为持久的行为契约。

## 3 旧流程的问题

| # | 问题 | 证据 | 后果 |
| --- | --- | --- | --- |
| P1 | ledger 膨胀成执行日志 | Dashboard `embed-ai-base-runtime-in-process/tasks.md`：1200 行、174 KB，只有 95 行是 checkbox（73 行已勾选），一个月被 94 个提交改写，最长一行 4647 字符；加上 1014 行的 `design.md`，约 7–9 万 token | 每个会话先读历史；行数门禁挡不住体积，agent 一直在“往门禁里挤” |
| P2 | 每个会话都为 ledger 付费 | 契约要求读唯一的 `tasks.md`；AIB `extract-embeddable-agent-runtime` 的 `tasks.md` 565 行加 `design.md` 2683 行 | 写代码前就花掉大量上下文，注意力被历史稀释 |
| P3 | 文档占比过高 | 新增行中文档占比 0.242 / 0.458，纯文档提交占比 0.413 / 0.659（Dashboard / AIB）；`openspec/` 为 481 个文件 5.09 MB / 392 个文件 5.63 MB；AIB extract change 目录 4.2 MB、254 个文件，含 191 KB 的 `checks.py` | 工作量主要花在描述工作上；spec 目录成了不受代码门禁约束的“第二代码库” |
| P4 | 修 bug 也在写过程文档 | fix 提交同时改 `openspec/`：Dashboard 29/40（73%），AIB 10/16（63%）；其中真正改 `specs/` 的只有 1 次 | 修复变慢，真相（specs）却没有更新 |
| P5 | 第二套计划 | AIB 有 90 个 Superpowers 文档；`.superpowers/` 本地沙箱 6.7 GB、约 38 万个文件 | 两套计划互相矛盾，不知道以哪个为准 |
| P6 | 副本和适配层漂移 | 同一个 DAG skill 在 Dashboard 有 4 个入库目录；`sync_agent_adapters.py` 会重建已退役的转发 adapter（R6）；drawio 在 Codex 中出现两次（R7） | 三类工具看到的规则不一样 |
| P7 | oracle 放错位置 | 架构评审的 F1：OpenAI-compatible 线路没有发送 `output_schema`。多轮 qualification 和 174 KB 的 ledger 都没发现，因为验收从未断言出站请求体 | 文档写得再多，也替代不了放对位置的测试 |
| P8 | 范围吸收 | DAG 节点 W3.UI 先后扩展 4 次，涉及 65 个路径 | 节点失去边界，计划形同虚设 |
| P9 | 评审循环难收敛 | coding-review 精确通过：9 轮中 7 次 FAIL | 评审成了主要成本 |
| P10 | skill 读取量过大 | Codex 550 个会话读 skill 6828 万字符：`lsheng2-coding-review` 3986 万（58%），DAG skill 518 万 | 上下文被流程占满 |
| P11 | change 不收尾 | Dashboard 有 8 个 change 任务全部完成却没有 archive，其中 3 个逾期 | `openspec/specs/` 落后于代码 |

论文 §3.2 把这些归为五条诊断：

1. spec 变成了执行日志（P1）；
2. 每个会话都在为 ledger 付费（P2）；
3. bug fix 被过程拖累（P4）；
4. 证据和代码混进了 spec 目录（P3）；
5. 重流程没有拦住关键缺陷（P7）。

**根因**：旧流程规定的是路径，不是终点。“完成”由文档和评审结论判定，而不是由可执行的验收判定。于是每次失败都只能再加一层路径规定，而每一层又消耗上下文、产生新文档、带来新的漂移。

## 4 新流程：终点 · 护栏 · 节拍

新流程来自论文 §6。它只规定三样东西。路径，也就是实施步骤、文件修改顺序和中间产物格式，由模型在 plan 中提出；人在检查点 1 只审方向、边界和验收。理由见论文 §4–§5：对 GPT-6 / Opus 5.5 这一代模型，规划路径已经不是瓶颈；长程执行出错，主要是因为终点不可执行、验收放错了位置、上下文被历史占满。固定路径的流程文字反而和模型自己的规划争抢上下文。

### 4.1 三要素

| 要素 | 规定什么 | 在两个仓库中的载体 | 反模式 |
| --- | --- | --- | --- |
| **终点** | 怎样才算做完 | R2：`feature_list.json` 列出的验收测试 id，由 `scripts/compute_done.py` 在新生成的 JUnit 上判定，再加检查点 2 的人工验收。R1：每个验收例子对应的测试。R0：先红后绿的复现测试 | 用 prose 宣布“已完成”；在 ledger 里打勾；用评审结论代替测试 |
| **护栏** | 什么不能破坏 | lane 规则；机械门禁（§4.6）；`app/api/` 公共边界；验收测试和 `feature_list.json` 只归验收负责人；停止条件；一个生产写者 | 在常驻文件里堆 MUST 规则；用更多评审轮次代替门禁 |
| **节拍** | 怎样向前推进 | 一个里程碑 = 一个可验证增量 = 一个绿色提交；`tasks.md` 的 Now / Next / Blockers 不超过 15 行，覆盖写；历史留在 git；R2 提交带 trailer | 追加式 ledger；全部写完再测 |

论文 §6.5 的三种分离：
- **常驻与按需分离**：入口文件只是地图，告诉模型去哪里找；领域细则和方法放进按需加载的 skill。
- **生成与判定分离**：agent 不判定自己已完成，也不修改自己的验收测试。
- **状态与真相分离**：Now / Next 短命、覆盖写；`openspec/specs/` 只在验收后由 archive 更新；历史交给 git。

### 4.2 lane 分级

先定 lane，再决定写什么。

| lane | 什么时候用 | 必需产物 | 人工检查点 | 完成定义 |
| --- | --- | --- | --- | --- |
| R0 bug fix | 恢复既定行为 | 先红的测试；修复；提交正文写明症状、根因、修复和测试 id。不开 OpenSpec change | 评审，可以由另一家的模型完成 | 复现测试先红后绿；同类调用点已检查 |
| R1 小改 | 在一个模块（AIB 还包括一个 profile）内新增或调整行为 | 一页 brief，含验收例子，写在 PR 描述或提交正文。只有 `openspec/specs/` 的行为改变时，才开一个最小的 change | 评审 | 每个验收例子都有测试且通过；改了 spec 的，spec 已同步 |
| R2 | 满足下表任一条 | OpenSpec change：proposal、delta specs、`tasks.md`、`feature_list.json` 和验收测试；用 `r2-change-loop` 起草和执行 | 检查点 1：批准 proposal、验收例子和验收测试；检查点 2：验收 | `compute_done.py` 退出 0；人工验收；7 天内 archive |
| spike | 可行性未知 | 时间盒；结论不超过 1 页 | 读结论 | 结论回到 lane 选择 |

R2 的触发条件，满足任一条即可：

| 条件 | Dashboard（`AI_CONTRACT.md` §1） | AIB（契约 Change Lanes 一节） |
| --- | --- | --- |
| 公共契约 | 任一模块的 `app/api/`，或 AI Base 契约 | 公共 HTTP API；SDK（`packages/application-sdk*`、`packages/task-run-contract`）；共享的 `template_runtime` 契约 |
| 数据 | 数据迁移，或 durable 数据语义变化 | 持久化 schema 迁移，或 durable 数据语义变化 |
| 安全 | 安全、凭据、权限 | 安全、凭据、权限、执行授权 |
| 跨仓库 | 任何跨仓库工作 | 跨仓库（Dashboard 或 SoC 仓库） |
| 规模 | 预计超过一个会话或一个 agent | 同左 |

两条硬规则：
- **OpenSpec change folder 存在，当且仅当 durable 行为契约发生变化。** Dashboard 契约原文如此；AIB 通过“R0 不开 change、R1 只在 spec 行为变化时开 change”体现。这一条比任何篇幅上限都更能控制文档量。
- **授权一次给足。** 范围和预算在检查点 1 一次批准，执行中途不再用 markdown 逐项记录授权。

篇幅上限是论文 §6.2 的推荐值：proposal ≤1 页；design ≤300 行，只写决策、接口、不变量和被否决的备选；`tasks.md` ≤150 行，整体覆盖写；ADR、spike 结论和 R1 brief 都 ≤1 页。这些上限**目前没有门禁**：Dashboard 的 size 门禁对所有 Markdown 只限 1200 行，AIB 没有 size 门禁。超过上限本身不算失败，但通常说明 change 该拆分了，或者 `tasks.md` 又开始记历史。

R0 提交正文（示例，按 F1 改写，不是实际提交）。AIB 的 `commit-msg` 钩子要求 Why / What / Validation 三段，下面的写法同时满足两个仓库的 R0 规则：

```text
fix(runtime): send output schema to models

Why: OpenAI-compatible apps got free text instead of the declared JSON.
Root cause: pydantic_openai.py never sent BackendRequest.output_schema.

What: when output_schema is set, append the output contract and the
JSON Schema to the instructions; the Copilot path is unchanged.
Similar call sites checked: <paths>.

Validation: packages/runtime/tests/test_output_schema_delivery.py fails
before the fix and passes after; <focused command>.
```

R1 brief 模板（论文附录 B）：

```text
# <Change title>
Why: <user-visible problem, 2-3 sentences>
What: <behavior after the change>
Non-goals: <...>
Constraints / invariants: <module boundary, API contract, i18n, design system...>
Acceptance examples:
- Given ... When ... Then ...   -> test: <node id>
Risks / rollback: <...>
```

### 4.3 R2 路径

```text
需求 → 定 lane：R2（说出触发条件；说不出就是 R0 / R1）
→ 验收例子或非目标说不清：先用 grilling 逼问，不编造验收
→ r2-change-loop「Start a change」（一个会话，不写产品代码）：
    openspec new change → 按 openspec status 给的顺序写 proposal（含 Non-goals、Budget）、
    delta specs（一个验收例子一个 scenario）、需要时才写的 design、
    tasks.md（Milestones、Now / Next / Blockers、空的 Decisions）
  → feature_list.json 和验收测试，测试先标为预期失败
  → validate --strict、门禁、验收测试全部 xfailed / skipped → 提交（带 trailer）→ 停下
→ 检查点 1：人批准验收例子及其测试 id、非目标、里程碑和预算，一次给足；
  agent 在 Decisions 记一行 Checkpoint 1: approved <date> (<sha>) 并提交
→ 开场 → 里程碑循环（一个里程碑一个绿色提交，让测试变绿的里程碑删掉它的标记）→ 交接 → 下一个会话 …
→ strict xfail 下 compute_done.py 退出 0；验收测试相对批准时的版本只删了标记
→ 一次跨厂商评审，只报阻断问题
→ 检查点 2：人工验收 → openspec archive（7 天内，delta 合入 openspec/specs/）→ 删除过程文件
```

`feature_list.json` 归验收负责人，没有状态字段，状态由 `compute_done.py` 计算。执行的 agent 不修改它，也不修改它列出的测试；唯一的例外是删掉本里程碑让它变绿的那个测试的预期失败标记。

**验收测试先写，先标为预期失败。** 验收测试是 R2 的 oracle：执行前写好，经人批准，然后冻结。如果只批准 proposal 就开工，验收测试只能由执行的 agent 边做边写，生成与判定又合到了一起。先写测试还能提早暴露问题：写不出测试，说明接口还没定，应该在 design 中定下来，或者拆分 change。标记方式在本机用 pytest 8.4.2 和 `compute_done.py` 验证过：
- 非 strict 的 `xfail` 测试失败时，JUnit 记为 `<skipped type="pytest.xfail">`，`compute_done.py` 判为未完成，测试运行仍是绿的，trunk 保持绿色；
- 执行和收尾时加 `-o xfail_strict=true`：等待中的 xfail 照旧记为 skipped；标记还在而测试已经通过（XPASS）则变成失败，提醒删掉标记；
- 尚不存在的代码在测试函数体内 import：函数体内的 ImportError 算作 xfail，模块级 import 失败会让整个文件收集出错；
- 其他测试框架用 skip。不能用把预期失败报告成通过的标记（例如 vitest 的 `test.fails`），否则 `compute_done.py` 会把还没实现的行为判为完成。

OpenSpec 的 7 个 skill 只保留 3 个，另外 4 个由别的机制代替：

| 隐藏的 skill | 由什么代替 |
| --- | --- |
| `openspec`（路由） | 契约中的 lane 规则 |
| `openspec-apply-change` | `r2-change-loop` |
| `openspec-explore` | grilling，或 spike |
| `openspec-update-change` | 直接编辑 change 的文件，再跑 `openspec validate "<id>" --strict` |

保留的是 `openspec-propose`、`openspec-archive-change`、`openspec-sync-specs`，加上新写的 `r2-change-loop`。`openspec-propose` 只用于 R1 需要的最小 change；R2 由 `r2-change-loop` 起草和执行，它直接调用 `openspec` CLI，不依赖其他 skill。

### 4.4 会话节拍

每个会话的开场：

```powershell
git status --short
git log --oneline -20
git --no-replace-objects log --oneline --no-notes --basic-regexp --encoding=UTF-8 --grep "^OpenSpec-Change: <id>$"
openspec instructions apply --change "<id>" --json
# then read tasks.md > Now / Next / Blockers and run the focused smoke check the contract names
```

- `tasks.md` > Decisions 里还没有 `Checkpoint 1: approved` 行，说明 change 还没批准：先完成「Start a change」。
- 不是自己改的文件不要动。
- trailer 查询要整条复制：这些参数保证 git 配置和 replace ref 都不会改变匹配结果。
- smoke 开场就是红的，先报告，不要在红的基础上开工。

里程碑循环（`r2-change-loop` 原文的缩写）：
1. 取 `tasks.md` 中下一个没勾的里程碑。它跨了不止一个模块边界或不止一个验收 id，就先拆分。
2. 自己新增的行为先写失败的 focused 测试。验收测试和 `feature_list.json` 不能改，唯一的例外是删掉本里程碑让它变绿的测试的预期失败标记（以及只为标记服务的 import）。
3. 做让测试变绿的最小改动。
4. 验证行为：先跑 focused 测试，再用 strict xfail（pytest `-o xfail_strict=true`）跑验收测试（`--junitxml`）和 `compute_done.py`，看哪些验收 id 还没通过。标记还在而测试已经通过，会报 XPASS(strict) 失败：删掉标记。
5. 变绿后把状态写进要提交的文件：勾选里程碑，更新与它同步的状态，覆盖写 Now / Next / Blockers。然后对最终的文件树跑 `openspec validate --strict`、change 自带的检查和仓库的提交前门禁。
6. 全绿：代码和状态一起提交。提交消息写明里程碑和测试 id，以 `OpenSpec-Change: <id>` 结尾。
7. 变红：继续修复，从第 4 步重新验证。同一个假设最多失败两次，然后进入恢复：只还原自己改过的文件（`git restore -- <files>`），回到上一个绿色提交，换假设或把里程碑拆小。

交接时机：上下文用到约 60%、会话结束或被卡住。覆盖写 `tasks.md` 的这一节，不超过 15 行：

```text
## Now / Next / Blockers
Now: <milestone> committed; <ids> green, <ids> red (<reason>)
Next: <one concrete next step>
Blockers: <blocker, or "none">
Assumptions: <decisions taken alone; list each one in the PR>
Files: <files touched this session>
```

- 持久的决定写进 `tasks.md` > Decisions（一行，带提交 sha），或写进 ADR / `design.md`。历史留在 git，不写进 `tasks.md`。
- 每个会话结束时都给出 `done` / `not done` / `blockers` 三行，没有阻塞就写 `none`。

停下来问人的条件：
- 验收标准或验收测试需要修改（人批准后，再记一行新的 `Checkpoint 1: approved`）；
- 需要改 plan 范围之外的公共契约；
- 连续两个里程碑超时，或批准的预算用完；
- 需要不可逆或破坏性的操作：执行数据迁移、force push、删除别人的工作、写外部系统。

### 4.5 并行

默认一个 agent 按顺序跑里程碑。需要并行时，先由人批准 `tasks.md` 中的 `## Parallel split` 表，每个包一行（示例）：

```markdown
## Parallel split
| Package | Owns (paths) | Needs (frozen interface) | Contract tests |
| --- | --- | --- | --- |
| P1 report-api | `project_management/app/api/**` | M1 `ReportFacade` | `project_management/tests/test_report_api_contract.py` |
| P2 report-ui | `ui_web/templates/reports/**` | M1 `ReportFacade` | `ui_web/tests/test_report_views.py` |
```

1. 先把冻结共享接口的契约测试提交到 trunk，并且是绿的。
2. 每个 agent 一个 worktree，只跑自己那一行。它只改本行拥有的路径和自己在 `tasks.md` 中的里程碑行（每个包的里程碑放在各自的小标题下，合并时勾选不冲突），会话结束时给出 `done` / `not done` / `blockers`，不覆盖写 Now / Next / Blockers。
3. 一次合并一个包。以合并后的文件树上跑的第 5 步检查和验收测试为准；负责合并的会话再覆盖写 Now / Next / Blockers。

不再用 DAG、角色节点和每个 agent 一份的 ledger。worktree 的两个注意事项（详见 §6.4）：
- Copilot CLI 要对每个 worktree 单独信任一次，否则仓库级设置不生效。worktree 的分支还要包含引入这些设置的提交（Dashboard `db46569`，AIB `da113f4`）。
- Codex 的 skill 隐藏按绝对路径配置，只覆盖两个主检出（R20）。在 worktree 中使用 Codex，要先为这个 worktree 的路径补上配置；试点期间干脆不在 worktree 中用 Codex。

### 4.6 trailer 与门禁

| 检查 | Dashboard | AIB |
| --- | --- | --- |
| R2 提交的 trailer `OpenSpec-Change: <id>` | 契约要求；没有钩子，靠自觉和评审 | `commit-msg` 钩子（`scripts/commit_msg_lint.py`）强制 |
| 提交消息格式 | 没有强制 | 同一个钩子：头部 `type(scope): summary` 不超过 50 字符，type 在白名单内；有正文就必须有 Why / What / Validation；`OpenSpec-Change` 行拼写准确并指向存在的 change；拒绝任何 `trailer.*` git 配置 |
| 秘密 | 没有钩子；契约规定秘密只放 `.env` 或部署环境变量 | `pre-commit` 钩子拦截 `.env.local` 和 token 变量名 |
| size / whitespace | `python scripts/check_file_size_limits.py --include-untracked`、`python scripts/check_diff_whitespace.py --include-untracked`，提交前手动跑 | 没有 |
| OpenSpec | `openspec validate "<id>" --strict` | 同左 |
| 完成 | `scripts/compute_done.py` | 同左 |
| change 自带的检查 | 有的 change 有，例如 embed 的边界检查脚本 | 例如 `extract-embeddable-agent-runtime` 的检查脚本 |
| CI | 没有 | 没有。`.github/workflows/app-service-checks.yml` 是为将来保留的，当前 remote 上不运行 |

- AIB 的钩子要在每个克隆中启用一次：`pwsh scripts/setup-hooks.ps1`，它把本仓库的 `core.hooksPath` 设为 `.githooks`。`git commit --no-verify` 可以绕过钩子，所以钩子是护栏，不是证明。
- 加 trailer 的写法：`git commit --trailer "OpenSpec-Change: <id>"`，同时正文仍要有三段。AIB 的钩子拒绝任何 `trailer.*` 配置，可以用 `git config --show-origin --get-regexp "^trailer\."` 自查。
- **两个仓库都没有 CI。** 本地门禁就是门禁；计划里写的“CI gate”都按本地门禁理解；不能把 CI 当作证据。`compute_done.py` 在本地运行，把命令和结果摘要写进 PR 或提交。

### 4.7 评审与收尾

评审只在 R2、安全和契约变更时做跨厂商复核；R0 / R1 只做一次普通评审，不做多轮签核。
- **输入**：spec delta、diff 和测试结果。不给作者的推理过程，避免继承它的思路。
- **要求**：评审者自己重跑 focused 测试，只报阻断问题，每条附证据（文件、行号、失败场景）。
- **模型**：与作者不同厂商。Codex 的子 agent 规定用 `gpt-5.5` / `xhigh`，与 Codex 同属一家，所以 Codex 写的代码要到另一个工具里评审。Copilot CLI 的 rubber-duck 目前绑定的 `gpt-5.5` 在 Copilot 中不可用（R27），改用 `code-review` agent 并显式指定模型，例如 `gpt-6.2-sol`；遇到 422 就换另一家，例如 `gemini-4-neon`。评审没有返回结果不算通过。
- 修掉阻断问题，其余记为 PR 中的后续事项。

收尾：
1. `compute_done.py` 在 strict xfail 下新生成的 JUnit 上退出 0，命令和结果摘要写进 PR 或提交；`git diff <最后一行 Checkpoint 1 中的 sha> -- <feature_list.json> <验收测试文件>` 只删除了预期失败标记和只为它们服务的 import。
2. 人工验收（检查点 2）。
3. `openspec archive "<id>" --yes` 把 delta 合入 `openspec/specs/`。验收后 7 天内完成；`openspec list --json` 能列出任务全部完成但还没 archive 的 change。
4. 删除只为过程服务的临时文件，除非契约要求把它们留作证据。

### 4.8 skill 与插件现状

| 类别 | skill / 插件 | 状态 | Copilot CLI | Codex CLI / Desktop | Claude Code |
| --- | --- | --- | --- | --- | --- |
| OpenSpec / R2 | `openspec-propose`、`openspec-archive-change`、`openspec-sync-specs`、`r2-change-loop` | 保留 | 仓库 `.agents/skills/` | 仓库 `.agents/skills/` | 仓库 `.claude/skills/`（字节相同的副本，`scripts/tests/test_skill_copies.py` 检查） |
| 由 lane 代替 | `openspec`、`openspec-apply-change`、`openspec-explore`、`openspec-update-change` | 隐藏 | 仓库 `.github/copilot/settings.json` 的 `disabledSkills` | 用户级 `~/.codex/config.toml`：每个检出、每个 skill 一张 `[[skills.config]]`，按绝对路径设 `enabled = false` | 仓库 `.claude/settings.json` 的 `skillOverrides` 设为 `"off"` |
| 方法 | `test-driven-development`、`systematic-debugging`、`verification-before-completion`、`receiving-code-review`（obra/superpowers v7.0.2），`grilling`（mattpocock/skills v1.3.2） | 保留，按需加载 | `~/.agents/skills` | `~/.agents/skills` | `~/.claude/skills` 下指向 `~/.agents/skills` 的 junction |
| 流程层插件 | Superpowers | 两个仓库中关闭 | 仓库设置 `enabledPlugins` 设为 false；用户级仍开着（R21） | 用户级关闭，对所有仓库生效 | 仓库设置 `enabledPlugins` 设为 false；用户级仍开着（R21） |
| DAG | `lsheng2-dag-based-planning`、`lsheng2-multiagent-creation` | 只能显式调用，只给 §4.9 的 change 用 | 用户级 `disabledSkills` | skill 自带的 `agents/openai.yaml`：`policy.allow_implicit_invocation: false` | 不链接 |
| 评审 | `lsheng2-coding-review`（已精简） | 可选 | 用户级 `disabledSkills` 隐藏 | 可见 | junction，可见 |
| 角色（仅 Dashboard） | 4 个角色 adapter、`lsheng2-agent-router` | 见右 | 隐藏，改用 `.github/agents/*.agent.md` 自定义 agent | 可见（R24，有意保留：Codex 没有自定义 agent，只能靠 adapter 使用 4 个角色） | 不可见（Claude Code 不读 `.agents/`） |

`lsheng2-coding-review` 只在 Copilot 中隐藏，三个工具不一致（D6、R14），试点结束后统一。

### 4.9 进行中的 DAG change

下面 5 个 change 都是试点前按 DAG 计划开始的（节点表、`plan.json` 或 replan 文件）。任务进度取自 11-30 的 `openspec list --json`：

| 仓库 | change | 任务 | DAG 痕迹（示例） |
| --- | --- | --- | --- |
| Dashboard | `embed-ai-base-runtime-in-process` | 78/98 | 引用 DAG profile；`windows-dev5-install-replan.json` |
| Dashboard | `add-provider-neutral-project-reporting` | 86/127 | 引用 DAG profile |
| AIB | `extract-embeddable-agent-runtime` | 21/45 | `plan.json`、`w1-replan.*`、`w2-replan.*` |
| AIB | `upgrade-agent-backend-stack` | 19/29 | `W1.N*` 节点；`evidence/plan-preflight.json` |
| AIB | `cache-immutable-runtime-assets` | 6/8 | `PLAN.R`、`CACHE.IMPL` 节点表 |

- 它们可以按原计划做完。DAG skill 只能显式调用，或者按路径直接读。
- 每个 change 在下一个里程碑之前，按 `r2-change-loop`「Start a change」第 4–6 步为剩下的工作补上 `feature_list.json`、验收测试和批准记录（D10），之后用 `r2-change-loop` 的完成判定。截至 11-30，5 个都还没有。
- 执行说明里指向 writing-plans、executing-plans 或 “Superpowers TDD” 的，改指 `r2-change-loop`（D10）。
- 它们自己新增的 plan、replan 文件不算第二套计划；试点期间新开的 change 出现这类文件，判为 FAIL。
- 两个仓库中的旧 overlay（`.github/skills/lsheng2-dag-based-planning/templates/project-profile.md`、`.github/skills/lsheng2-coding/review-rules/dag-plan-doc-review.md`）和 AIB 的 `.superpowers/sdd` 保留到这些 change 全部 archive。`sync_agent_adapters.py` 不要运行，它会重建已删除的 adapter（R6）。

### 4.10 给前沿模型的使用要点

摘自论文 §6.6：
- **指令越少越准越好。** 新一代模型对 `AGENTS.md` 和 skill 里的指令更敏感。每次换模型和每个季度做一次指令审计，删除冲突、过时和重复的规则。
- **给结果契约，不给步骤脚本。** 写明目标、成功标准（测试 id）、允许的副作用、证据规则和停止条件。不需要人参与的决定，允许模型做可逆的合理假设，但要写进 Assumptions。
- **effort 分档。** 日常 R0 / R1 用 `medium`；R2 的 plan、跨厂商评审和疑难调试用 `high` 或 `xhigh`；`max` 只在实测有收益时用。
- **完成由外部判定。** 只有文字的收尾是报告，不是证明。
- **验证按风险校准。** R0 的复现测试必须保留；可逆、低影响的文案或样式改动，不写镜像实现的测试。
- **大窗口不等于可以塞满。** 上下文留给代码和测试输出，不留给历史 ledger。

### 4.11 怎样启动：提示词

以前开始一个长程功能或复杂修复，习惯是“先建一个 OpenSpec change”。现在第一步是**先定 lane**：
- **R2 仍然用 OpenSpec。** 区别在于起草由 `r2-change-loop` 的「Start a change」完成：它在写 proposal 的同时写好 `feature_list.json` 和验收测试，停在检查点 1，人批准后才执行。`openspec-propose` 不知道 `feature_list.json`、验收测试和批准记录，所以只留给 R1 的最小 change。
- **R0 / R1 不需要启动流程。** 一句写明终点的提示词就够了，规则在常驻的契约里；R1 只在 `openspec/specs/` 的行为改变时开一个最小的 change。
- **复杂修复先按 R0 做**：用 `systematic-debugging` 写复现测试、找根因。根因落在公共契约、数据、安全或跨仓库上，或者明显要跨会话，再升级为 R2。可行性未知时先做 spike（结论不超过 1 页）。
- **提示词给终点，不给路径**：目标与原因、验收例子、不做的事、约束和预算。步骤和文件修改顺序由模型提出。

为什么不另建一个启动 skill：
- lane 判定已经写在每个工具都常驻加载的契约里，R0 / R1 不需要 skill；
- 新 skill 会和 `openspec-propose`、`r2-change-loop` 重叠，又要在 3 个工具 × 2 个仓库中注册和隐藏，还会增加 skill 读取量（C1）；
- 起草放进 `r2-change-loop` 后，R2 从请求到 archive 只用一个 skill、一份 `tasks.md`。

| 场景 | 提示词 |
| --- | --- |
| R0 bug fix | 修 bug（R0）：<现象>。复现：<步骤>；期望：<行为>。先写失败的复现测试、找到根因再修；提交正文写明症状、根因、修复和测试 id。 |
| R1 小改 | R1：<目标>（模块：<模块>）。验收例子：Given … When … Then …；不做：<…>。 |
| lane 不确定 | <需求>。先按契约判定 lane 并说明理由；R0 / R1 直接做，R2 就起草 change，停在检查点 1。 |
| 需求还模糊 | 先用 grilling 逼问我，直到验收例子和不做的事都清楚，再起草 R2 change。 |
| 启动 R2 | /r2-change-loop 启动一个 R2 change：<目标与原因>。用户和场景：<…>；验收例子（3–10 条）：<…>；不做：<…>；约束和预算：<…>。 |
| 批准 | 批准 <id>。或者：批准 <id>，只改：<确切修改>。 |
| 继续执行 | 继续 <id>（r2-change-loop）。 |
| 并行 | 在这个 worktree 里只做 <id> 的 Parallel split 中的 P2。 |
| 收尾 | 收尾 <id>：跑 compute_done，给我验收清单。验收后：<id> 验收通过，archive。 |

- 显式调用 skill：Copilot CLI 和 Claude Code 用 `/r2-change-loop`；Codex CLI 用 `$r2-change-loop` 或 `/skills`；Codex Desktop 的调用方式没有验证过。通用写法是用自然语言点名：“用 r2-change-loop 启动 …”。
- 批准只能由人给出。只列出确切修改的批准，只覆盖应用这些修改的那个提交；其他修改要重新给人看。
- “继续”不需要复述上下文：agent 从 `tasks.md` 的 Now / Next / Blockers 和 trailer 查询接着做，换哪个工具都一样。

## 5 新旧对比与预期改进

| 方面 | 旧流程 | 新流程 | 预期改进 |
| --- | --- | --- | --- |
| 入口与路由 | SessionStart 注入 Superpowers；`openspec` 路由 skill；很多工作被导向 brainstorming 和完整的 change | 先定 lane，只有 R2 开 change | R0 / R1 不再产生 OpenSpec 文档；fix 提交改 `openspec/` 的比例下降 |
| 启动 | 先建一个 OpenSpec change 再实施；验收测试在实施中由执行的 agent 自己写 | 先定 lane；R2 由 `r2-change-loop` 起草 change 和预期失败的验收测试，停在检查点 1，批准后冻结 | 终点在执行前定下并经人批准，agent 不能边做边改终点；R0 / R1 不再为了开工写 OpenSpec 文档 |
| 计划 | Superpowers plan、OpenSpec `tasks.md`、DAG `plan.json` 三份并存 | R2 的 `tasks.md` 是唯一计划（Milestones、Now / Next / Blockers、Decisions）；路径由模型提出 | 不再出现第二套计划（C3） |
| 会话状态 | 追加式 ledger，按日期写叙事 | Now / Next / Blockers 不超过 15 行，覆盖写；历史在 git | 开场读取从数万 token 降到几百字 |
| 完成判定 | prose、ledger 勾选、评审结论 | `compute_done.py` + 新生成的 JUnit + 人工验收 | “完成”可以复现；验收放到真实边界，F1 这类漏洞更早暴露 |
| 并行 | DAG 节点、`owner_paths`、角色节点、每个节点一份 handoff | 人工批准的 Parallel split 表、契约测试先行、一个 agent 一个 worktree、逐个合并 | 没有节点文档；冲突由测试和合并后的检查发现 |
| 评审 | 精确通过循环（连续两次干净） | R2 一次跨厂商评审，只报阻断问题；机械检查交给门禁 | 评审轮次和成本下降 |
| 文档 | design、`tasks.md` 无限增长；证据和脚本进 spec 目录 | change folder 只在 durable 契约变化时存在；推荐篇幅上限；archive 时 truth sync | 文档行占比和纯文档提交占比下降（信号：≤0.15、≤0.20） |
| skill 加载 | 7 个 OpenSpec skill、Superpowers、DAG、coding-review 都可以隐式触发 | 流程类 skill 只保留 4 个 R2 skill、4 个方法 skill 和 grilling；其余流程类 skill 隐藏或只能显式调用 | skill 读取量不超过基线的 50%（C1） |
| 失败处理 | 再加一层流程或一轮评审 | 同一假设最多失败两次 → 回到绿色提交 → 换假设或拆小；停止条件 | 不在错误的基础上叠加修改 |
| 收尾 | 8 个 change 做完却没有 archive | 验收后 7 天内 archive；`openspec list --json` 可查 | `openspec/specs/` 与代码同步（C4） |
| 工具一致性 | 副本、adapter、插件让各工具看到不同的规则 | 规则在仓库文件和 git 中；三类工具按 §6 配成同一个 skill 面 | 换工具不换流程 |
| 换会话、换工具 | 交接靠读长 ledger | 15 行交接 + trailer 查询 | 任何工具都能从 Now / Next 接手 |

不变的是 §2.3 列出的做法：fix 必带测试、机械门禁、止损规则、一个生产写者、`app/api/` 边界。表中的“预期改进”都是待试点验证的假设，判据和局限见 §8。

## 6 多 agent 并存：Copilot CLI、Codex、Claude Code

### 6.1 结论

- **适用。** 流程的三要素都在仓库文件和 git 里：契约、lane、`tasks.md`、`feature_list.json`、`compute_done.py`、trailer、门禁脚本和钩子。任何能读文件、跑命令、提交 git 的 agent 都能执行它。交接也与工具无关：用 Copilot 开始的 change，下一个会话可以在 Codex 或 Claude Code 中从 Now / Next / Blockers 和 trailer 查询接着做。
- **假设**：“Cortex”指 Codex Desktop，“cordex cli”指 Codex CLI。如果指的是其他工具，按 §6.6 的清单接入。VS Code 中的 Copilot Chat 没有验证过。
- **不能随仓库同步的是三类每台机器上的状态**，要在每台机器上配置（§6.3、§7）：
  1. skill 和插件的可见性：Codex 只能在用户级配置中按绝对路径隐藏 skill；Claude Code 的方法 skill 要链接到 `~/.claude/skills`；各工具用户级的插件开关。
  2. 信任：Copilot CLI 只有在信任目录后才应用仓库设置；Codex 的信任只影响审批和沙箱。
  3. 个人指令文件：`~/.copilot/copilot-instructions.md`、`~/.codex/AGENTS.md`、`~/.claude/CLAUDE.md` 互相独立。
- **可以同时开多个工具**，但同一个检出同一时间只能有一个 agent 写。并行写按 §4.5 用 worktree。

### 6.2 工具矩阵

本机版本：Copilot CLI 1.0.117、Codex CLI 0.172.0（Desktop 与它共用 `~/.codex`）、Claude Code 2.1.332。

| 项 | Copilot CLI | Codex CLI / Desktop | Claude Code |
| --- | --- | --- | --- |
| 仓库入口 | `.github/copilot-instructions.md`、`.github/instructions/`、`AGENTS.md`、`CLAUDE.md`、`.claude/CLAUDE.md`、`.claude/rules/` | `AGENTS.md`（合计上限 32 KiB） | `CLAUDE.md`；目录及其上级都没有 `CLAUDE.md`、`.claude/CLAUDE.md`、`CLAUDE.local.md` 时才读 `AGENTS.md` |
| 本仓库实际生效的入口 | Dashboard：三个入口都加载，都指向 `AI_CONTRACT.md`；AIB：`.github/copilot-instructions.md` 和 `AGENTS.md`，都指向 AIB 契约 | `AGENTS.md` → 契约 | Dashboard：`CLAUDE.md`；AIB：`AGENTS.md`（回退） |
| 个人指令 | `~/.copilot/copilot-instructions.md`、`~/.copilot/instructions/` | `~/.codex/AGENTS.md` | `~/.claude/CLAUDE.md`（本机还没有） |
| 仓库 skill | `.github/skills` → `.agents/skills` → `.claude/skills` | `.agents/skills` | `.claude/skills` |
| 用户 skill | `~/.copilot/skills`、`~/.agents/skills`（`COPILOT_HOME` 指向别处时不读后者） | `~/.agents/skills`、`~/.codex/skills` | `~/.claude/skills` |
| 同名 skill | 先找到的生效，仓库先于个人 | 不去重，两份都列出（R7） | 企业 > 个人 > 项目 |
| 隐藏 skill | `disabledSkills`：用户 `~/.copilot/settings.json`，或已信任仓库的 `.github/copilot/settings.json`，任一处列出即关闭 | 只能在 `~/.codex/config.toml` 中按 `SKILL.md` 绝对路径写 `[[skills.config]]`、`enabled = false`；项目 `.codex/config.toml` 中的这类配置即使信任也被忽略 | `.claude/settings.json` 的 `skillOverrides`（对插件带来的 skill 无效） |
| 只能显式调用 | skill frontmatter `disable-model-invocation: true`。两个 DAG skill 没有用它，而是在用户级 `disabledSkills` 中完全关闭 | skill 自带 `agents/openai.yaml`：`policy.allow_implicit_invocation: false`（两个 DAG skill 用的就是它） | frontmatter `disable-model-invocation: true`，或 `skillOverrides` 设为 `"user-invocable-only"`。两个 DAG skill 不链接 |
| 显式调用 skill | `/<name>` | CLI：`$<name>`，或用 `/skills` 选择；Desktop：未验证，用自然语言点名 | `/<name>` |
| 关闭插件 | `enabledPlugins`：用户级、仓库 `.github/copilot/settings.json`，也读仓库 `.claude/settings.json` | 本机写在用户级 `~/.codex/config.toml`：`[plugins."<name>"] enabled = false`，对所有仓库生效 | `enabledPlugins`：用户级或仓库 `.claude/settings.json` |
| 信任 | 交互启动时询问：选 No 直接退出；选 “Yes, and remember this folder” 记入 `~/.copilot/config.json` 的 `trustedFolders`；子目录继承。只有信任后仓库 `.github/copilot/settings.json` 才生效；`-p` 在未信任目录中运行时还跳过工作区 MCP 和仓库钩子 | 未信任时忽略项目 `.codex/` 层（配置、钩子、规则），并影响审批和沙箱。两个仓库都没有 `.codex/`，所以对本流程没有影响（Dashboard 在 Codex 中未设为信任，R19） | 首次在目录中启动时确认 |
| 默认 shell（Windows） | PowerShell | PowerShell | Git Bash，没有时用 PowerShell |
| 会话日志 | `~/.copilot/session-state/<id>/events.jsonl` | `~/.codex/sessions`，闲置约 7 天后压缩为 `.jsonl.zst` | `~/.claude/projects/`，30 天后删除 |
| 自检 | `copilot instruction list`、`copilot skill list --json`、`/skills list`、`/env` | `codex --no-daemon debug prompt-input`、`codex plugin list`；Desktop 看新线程的 skill 列表 | `/context all`、`/memory`、`/plugin`、`/skill-doctor`、`/doctor prompt-audit` |
| 子 agent 与跨厂商评审 | 子 agent 可以指定其他厂商的模型；用 `code-review` agent 并显式指定模型（R27） | 契约规定子 agent 用 `gpt-5.5` / `xhigh`，与主会话同一家 | 只用 Claude 模型 |

### 6.3 各工具怎样配成同一个流程

**Copilot CLI**
- 仓库里已有：`.github/copilot-instructions.md` 路由到契约；`.github/copilot/settings.json` 隐藏 4 个被代替的 OpenSpec skill（Dashboard 还隐藏 4 个角色 adapter 和 `lsheng2-agent-router`）并关闭 Superpowers；`.agents/skills/` 中的 R2 skill。
- 每台机器：信任两个仓库目录和每个 worktree；用户级 `disabledSkills` 列出两个 DAG skill（本机还列了 `lsheng2-coding-review` 和 `lsheng2-ui-design`）；方法 skill 放在 `~/.agents/skills`。
- 验证：在每个检出中跑 `copilot skill list --json` 和 `copilot instruction list`。

**Codex CLI 与 Codex Desktop**
- 仓库里已有：`AGENTS.md` 路由到契约；`.agents/skills/` 中的 R2 skill。
- 每台机器：`~/.codex/config.toml` 中关闭 Superpowers 插件，并为每个检出的 4 个被代替的 OpenSpec skill 各写一张 `[[skills.config]]`（本机两个检出共 8 张）；两个 DAG skill 的 `agents/openai.yaml` 随它们自己的 git 仓库同步；改完配置后 Desktop 要按 §6.4 第 5 条重新加载。
- 验证：在检出目录中跑 `codex --no-daemon debug prompt-input`，skill 列表中没有 4 个被隐藏的 skill，也没有 `superpowers:`。

**Claude Code**
- 仓库里已有：Dashboard 的 `CLAUDE.md`（AIB 没有，回退读 `AGENTS.md`）；`.claude/settings.json` 关闭 Superpowers，并用 `skillOverrides` 关闭 4 个被代替的 OpenSpec skill；`.claude/skills/` 中 R2 skill 的字节相同副本。
- 每台机器：在 `~/.claude/skills` 下为 6 个 skill 建 junction 或符号链接（4 个方法 skill、grilling、`lsheng2-coding-review`），不链接两个 DAG skill；按需处理用户级插件（R21、R22）。
- 验证：在每个检出中运行 `/context all` 和 `/skill-doctor`，确认读到了契约、看不到 Superpowers 的流程 skill。

### 6.4 注意事项

1. **契约是唯一来源。** 入口文件只做路由。改规则就改契约，再检查入口文件里的摘要是否需要跟着改。
2. **Copilot 会读所有入口。** 它读 `.github/copilot-instructions.md`、`AGENTS.md`、`CLAUDE.md`，以及 `.claude/` 下的 skill、agent、规则和 `settings.json` 中的插件开关与钩子，但不读 `~/.claude/*`，也不应用 Claude 的 `skillOverrides`（所以 Dashboard 的 Copilot 设置要单独列出 4 个 OpenSpec skill）。几个入口的内容不能互相矛盾。Dashboard 的 `AGENTS.md`、`CLAUDE.md` 只有十几行，只做路由；`.github/copilot-instructions.md` 还带有仓库事实和实施规则的摘要，改契约时要一起检查。
3. **Claude 回退读 `AGENTS.md` 很脆弱。** AIB 目录或任何上级目录中只要出现 `CLAUDE.md`、`.claude/CLAUDE.md` 或 `CLAUDE.local.md`，Claude Code 就不再读 `AGENTS.md`。所以 AIB 不加 `CLAUDE.md`，也不要在 `D:\AIGC` 这样的上级目录放一个。个人的 `~/.claude/CLAUDE.md` 不影响回退。另一个办法是在 `/config` 中把 Project instructions 设为 `claude-md-and-agents-md`。
4. **Codex 的 skill 配置按“机器 × 检出”生效。** 项目 `.codex/config.toml` 中的 `[[skills.config]]` 会被忽略，只能在 `~/.codex/config.toml` 中按绝对路径写。换目录、新建 worktree、换机器都要补写（R20）。
5. **Codex Desktop 会沿用旧配置。** app-server 守护进程和旧线程都保留启动时的 skill 列表和描述。改完配置或仓库 skill 的描述（例如 11-30 给 `r2-change-loop` 加入「Start a change」）：完全退出 Desktop（包括托盘）→ `codex app-server daemon restart` → 新建线程。Codex CLI 也可能连到同一个守护进程，自检时加 `--no-daemon`。Desktop 运行时会改写 `config.toml`，要在它退出后再编辑。
6. **信任按工具、按目录。** Copilot 只在信任的目录中应用仓库的 `disabledSkills` 和 `enabledPlugins`。交互模式中选 “Yes” 只信任本次会话，下次还会再问。用 `-p` 在未信任的目录中运行时，会看到被隐藏的 skill 和 Superpowers，工作区 MCP 和 Copilot 钩子也不加载（git 钩子不受影响）。每个 worktree 都要信任一次；也可以信任一个包含所有 worktree 的上级目录，但它下面的所有仓库都会被信任。
7. **`~/.agents/skills` 是共用目录。** Copilot 和 Codex 都读它，Claude 通过 junction 读其中一部分。改一个 skill，三个工具同时受影响。外部 skill 的版本锁定记在 `~/.agents/.skill-lock.json`。
8. **同名 skill 的优先级各不相同。** Copilot 仓库优先，Claude 个人优先，Codex 不去重。不要在个人目录放仓库 skill 的副本：在 Claude 中它会盖过仓库版本，在 Codex 中会出现两份。
9. **Superpowers 只在两个仓库中关闭。** Codex 在用户级关闭，对所有仓库生效；Copilot 和 Claude Code 在仓库级关闭，其他仓库中仍会加载 Superpowers（R21）。Claude Code 用户级除 Superpowers 外还开着 22 个插件（R22），它们带来的 skill 和 hook 也会进入试点仓库的会话。
10. **个人指令文件不同步。** 本机 Copilot 的个人文件写语言和风格偏好，Codex 的写检索工具和子 agent 模型规定，Claude 没有个人文件。个人文件只放语言、风格这类偏好，流程规则一律放仓库契约。`lsheng2-coding-review` 只在 Copilot 中隐藏（R14）。
11. **shell 不同。** Copilot 和 Codex 默认 PowerShell，Claude Code 默认 Git Bash。契约和 skill 中的命令要么两种 shell 都能运行，要么写明 shell（见 `.github/ai-governance/shell-execution-policy.md`）。
12. **自动更新会在中途改变行为。** Copilot CLI 默认自动下载新版本，会话开始时还会更新自动更新市场中的插件；需要冻结时在 `~/.copilot/settings.json` 中设 `"autoUpdate": false`，或设环境变量 `COPILOT_AUTO_UPDATE=false`。Codex Desktop 和 Claude Code 也可能自动更新。试点期间工具版本有变化时，记进试点记录的事件日志。
13. **跨厂商评审要换模型或换工具。** Codex 的子 agent 与主会话同一家，Claude Code 只有 Claude 模型。跨厂商评审在 Copilot CLI 中选另一家的模型，或者换一个工具来做。
14. **一个生产写者。** 同一个检出同一时间只让一个 agent 写。提交只暂存自己的文件（`git add -- <paths>` 或 `git commit -- <paths>`），不用 `git add -A`、`git stash`、`git reset`。
15. **强制力不同。** AIB 的钩子是硬约束（`--no-verify` 仍能绕过）；Dashboard 的 trailer 和门禁靠自觉；`CLAUDE.md` 等指令文件只是上下文，不是强制。真要强制，用钩子、Claude 的 `permissions.deny` 或测试。
16. **AIB 拒绝 `trailer.*` 配置。** 任何工具或个人 gitconfig 设了 `trailer.*`，AIB 的提交都会被钩子拒绝。用 `git config --show-origin --get-regexp "^trailer\."` 找出来源。
17. **会话日志的位置和保留期不同**（§6.2）。试点的 C1 只统计 Codex 和 Copilot；Claude Code 的会话不计入 C1，但它的提交和文档计入 C2、C3。
18. **Codex 的 skill 列表有预算**：约为上下文窗口的 2%，窗口未知时为 8000 字符。可见的 skill 太多，描述会被截断，模型可能找不到需要的 skill。这也是要隐藏重复和流程类 skill 的原因。
19. **DAG skill 只能显式使用。** 进行中的 DAG change 需要它时，在 Codex 中点名这个 skill；在 Copilot 和 Claude Code 中按路径读 `~/.agents/skills/<name>/SKILL.md`，因为 Copilot 在用户级关闭了它们，Claude Code 没有链接它们。这两个 skill 会在 5 个进行中的 change archive 后退役（§9），所以没有再为 Copilot 和 Claude Code 改用 frontmatter 的 `disable-model-invocation`。
20. **Codex 的角色 adapter 也会被 Copilot 扫到。** Dashboard 的 `.agents/skills/` 中有 4 个给 Codex 用的角色 adapter 和 `lsheng2-agent-router`，Copilot 也扫描这个目录，所以 Dashboard 的 Copilot 设置关闭了它们。AIB 没有这些 adapter。

### 6.5 配置片段

以下路径以本机为例，换机器时替换检出路径。

Codex `~/.codex/config.toml`（在 Codex Desktop 退出后编辑）：

```toml
[plugins."superpowers@openai-api-curated"]
enabled = false

# One table per hidden skill per checkout: 4 skills x 2 checkouts = 8 tables on this machine.
[[skills.config]]
path = 'D:\AIGC\scrum_dashboard\.agents\skills\openspec\SKILL.md'
enabled = false
```

为一个检出补齐 4 张表。PowerShell 7（`utf8NoBOM` 需要 pwsh 7）：

```powershell
$repo = 'D:\AIGC\scrum_dashboard'   # the checkout or worktree to add
$cfg = "$HOME\.codex\config.toml"; $text = Get-Content -Raw $cfg
foreach ($s in 'openspec', 'openspec-apply-change', 'openspec-explore', 'openspec-update-change') {
  $p = Join-Path $repo ".agents\skills\$s\SKILL.md"
  if ($text -notmatch [regex]::Escape("path = '$p'")) {
    Add-Content -Path $cfg -Encoding utf8NoBOM -Value "`n[[skills.config]]`npath = '$p'`nenabled = false"
  }
}
```

bash（Linux）：

```bash
repo=$(realpath ~/src/scrum_dashboard)   # the checkout or worktree to add
cfg=~/.codex/config.toml
for s in openspec openspec-apply-change openspec-explore openspec-update-change; do
  p="$repo/.agents/skills/$s/SKILL.md"
  grep -qF "path = '$p'" "$cfg" || printf "\n[[skills.config]]\npath = '%s'\nenabled = false\n" "$p" >> "$cfg"
done
```

Claude Code 的 skill 链接（已有的链接不动）：

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
foreach ($n in 'grilling', 'receiving-code-review', 'systematic-debugging', 'test-driven-development', 'verification-before-completion', 'lsheng2-coding-review') {
  $link = "$HOME\.claude\skills\$n"
  if (-not (Test-Path $link)) { New-Item -ItemType Junction -Path $link -Target "$HOME\.agents\skills\$n" | Out-Null }
}
```

```bash
mkdir -p ~/.claude/skills
for n in grilling receiving-code-review systematic-debugging test-driven-development verification-before-completion lsheng2-coding-review; do
  ln -sfn ~/.agents/skills/$n ~/.claude/skills/$n
done
```

Copilot CLI 用户设置 `~/.copilot/settings.json` 中的相关片段（示例；要与本机一致，再加上 `lsheng2-coding-review` 和 `lsheng2-ui-design`，直到 R14 统一）：

```json
{
  "disabledSkills": ["lsheng2-dag-based-planning", "lsheng2-multiagent-creation"]
}
```

自检（在每个检出中运行）：

```powershell
copilot instruction list
copilot skill list --json
codex --no-daemon debug prompt-input
codex plugin list
openspec --version
git config --show-origin --get-regexp "^trailer\."   # AIB: must print nothing
```

本机还可以跑 `python "<pilot>\tools\pilot_metrics.py" preflight`。它检查 Codex 的插件开关、每个检出（包括 Orca worktree）在三个工具中看到的 skill 集、Claude Code 的链接、固定版本的个人 skill、OpenSpec 与 Node 的版本，以及 Codex Desktop 是否在最后一次配置变更后重新加载过。

### 6.6 接入新工具的清单

接入另一个 agent 工具（包括 VS Code 中的 Copilot Chat）之前，逐条确认：
1. 它读哪些入口文件？保证它最终读到契约；必要时在它的入口文件中加一行指向契约。
2. 它从哪些目录发现 skill？要能看到 4 个 R2 skill 和方法 skill，看不到 4 个被代替的 OpenSpec skill、两个 DAG skill 和 Superpowers。
3. 它怎样隐藏 skill、关闭插件？是仓库级还是用户级？需不需要信任目录？
4. 它的默认 shell 是什么？契约中的命令能不能直接运行？
5. 它能不能运行测试、`openspec` 和 `compute_done.py`，并按规则提交（trailer、三段正文、只暂存自己的文件）？
6. 它的子 agent 是哪家的模型？跨厂商评审在哪里做？
7. 会话日志在哪里？要不要纳入试点统计？
8. 为它写一条自检命令，补进 §6.5 和 §7.4。

## 7 迁移到另一台机器（Windows 或 Linux）

### 7.1 仓库带走什么，机器要补什么

| 类别 | 随仓库（clone 即有） | 每台机器要配 |
| --- | --- | --- |
| 规则 | 契约、入口文件、`r2-change-loop`、`.github/ai-governance/` | 个人指令文件（只放偏好） |
| skill | `.agents/skills/`（R2 skill、OpenSpec skill；Dashboard 还有角色 adapter 等）、`.claude/skills/` 中的副本、`.github/skills/`（个人 skill 的项目 overlay，没有 `SKILL.md`；Dashboard 还有 `drawio`） | `~/.agents/skills/` 中的方法 skill、grilling 和自有 skill，以及记录来源和版本的 `~/.agents/.skill-lock.json`；`~/.claude/skills` 下的链接 |
| skill 与插件开关 | `.github/copilot/settings.json`、`.claude/settings.json` | Codex：`~/.codex/config.toml` 中的插件开关和每个检出的 `[[skills.config]]`；Copilot：用户级 `disabledSkills` |
| 信任 | — | Copilot、Claude Code 对每个检出和 worktree 的信任 |
| 门禁 | `scripts/` 中的检查脚本、AIB 的 `.githooks/`、Dashboard 的 `.github/file-size-limits.json` | AIB 的 `core.hooksPath`（每个 clone 设一次） |
| 运行环境 | 依赖清单：Dashboard `requirements.txt`；AIB 各包的 `pyproject.toml`、`services/app-service/requirements/` 下按平台和 Python 版本分开的文件；前端的 `package.json`。Dashboard 的 `.env.example` | 工具、解释器、venv；`.env`、`.env.local` 中的密钥 |
| 状态 | OpenSpec change 和 specs、`tasks.md`、`feature_list.json`、git 历史 | codebase-memory 索引；会话日志（不迁移） |

### 7.2 步骤

1. **装工具。** git（≥2.45，R35）、PowerShell 7、Node.js（OpenSpec 2.2.0 要求 ≥22.20，本机 26.13.1）、Python（AIB 的 `packages/runtime` 和 `apps/*` 要求 ≥3.13，本机 AIB venv 是 3.14；Dashboard 已准入的 runtime 要求 ≥3.13，本机报表环境是 3.13）、OpenSpec 2.2.0（`npm i -g @fission-ai/openspec@2.2.0`），以及要用的 agent 工具。agent 工具按官方文档安装（例如 `npm i -g @github/copilot`、`npm i -g @openai/codex`；Claude Code 用官方安装脚本或 npm 包 `@anthropic-ai/claude-code`），然后跑 `--version` 记下版本。
2. **clone 仓库，准备密钥。** 路径可以与本机不同，后面的 Codex 配置用实际路径。Dashboard 从 `.env.example` 复制出 `.env`；AIB 按需建 `services/app-service/.env.local`。密钥不进仓库、文档和聊天记录。
3. **换行。** 两个仓库的 `.gitattributes` 只处理个别文件，其余靠 `core.autocrlf`：Windows 保持 Git for Windows 默认的 `true`，Linux 不设或设为 `input`。不要为了消除差异去改 `.gitattributes`。
4. **AIB 钩子。** 在每个 AIB clone 中运行 `git config --local core.hooksPath .githooks`（Windows 也可以 `pwsh scripts/setup-hooks.ps1`）。两个钩子在仓库中是可执行文件（`100755`），Linux 上不用再 `chmod`。验证：在没有暂存改动时运行 `git commit --allow-empty -m "bad message"`，应被 `commit-msg` 拒绝。如果提交成功，说明钩子没有生效，用 `git reset --soft HEAD~1` 撤掉这个空提交，再检查 `core.hooksPath`。钩子按 `.venv/Scripts/python.exe`、`.venv/bin/python`、`python3`、`python` 的顺序找解释器，Windows 和 Linux 都不用改。
5. **Python 环境。** 按各仓库的说明建 venv、装依赖。注意两处写死的路径：AIB 契约和入口文件中的 `d:/AIGC/Report_creater_agent/.venv/Scripts/python.exe`；Dashboard 报表测试的解释器写在 `docs/development/reporting-delivery.md`（本机是 `D:\AIGC\d9-1122\venv`）。在新机器上用自己的解释器路径替换这些命令中的路径（Linux 是 `.venv/bin/python`）；Windows 上也可以把仓库放在与本机相同的路径。去掉写死路径的长期办法见 §9 第 7 条。
6. **个人 skill。** 按 `~/.agents/.skill-lock.json` 中记录的来源和 ref 重装外部 skill（`npx skills add <url> -g -y`，参数以 `npx skills --help` 为准）：至少 4 个方法 skill（obra/superpowers v7.0.2）和 grilling（mattpocock/skills v1.3.2）。自有的 `lsheng2-*` skill 从各自的 git 仓库 clone 到 `~/.agents/skills/<name>`（地址在本机用 `git -C ~/.agents/skills/<name> remote -v` 查）；两个 DAG skill 只在还要推进进行中的 DAG change 时才需要。不要把仓库 skill 复制到个人目录（§6.4 第 8 条）。
7. **Claude Code 链接。** 运行 §6.5 的脚本，Windows 建 junction，Linux 用 `ln -sfn`。
8. **Codex。** 在 Codex Desktop 退出时编辑 `~/.codex/config.toml`：如果装了 Superpowers 插件，就把它设为 `enabled = false`；为每个检出和 worktree 运行 §6.5 的生成脚本。然后按 §6.4 第 5 条重新加载 Desktop。Codex Desktop 在 Linux 上没有验证过，Linux 上用 Codex CLI。
9. **Copilot CLI。** 在每个检出中运行一次 `copilot`，选 “Yes, and remember this folder”。在 `~/.copilot/settings.json` 的 `disabledSkills` 中加两个 DAG skill（§6.5）。需要固定版本时关闭自动更新（§6.4 第 12 条）。
10. **Claude Code。** 在每个检出中启动一次并确认信任。不要在检出或它的上级目录中放 `CLAUDE.md`（AIB 依赖回退，§6.4 第 3 条）。用户级插件按需精简（R22）。
11. **个人指令文件。** 三个工具各写一份，只放语言和风格偏好，例如“用简体中文回答；代码和提交消息用英文”。流程规则不写在这里。
12. **codebase-memory（可选）。** Dashboard 的入口文件要求先检查索引的覆盖和新鲜度，不能静默重建。新机器上没有索引，要明确地建一次。
13. **自检。** 按 §7.4 逐项检查，再在每个仓库跑一次聚焦测试。
14. **试点只在本机。** 试点的会话日志、基线和 `pilot_metrics.py` 都只针对本机，新机器不参与本次试点；新机器上的工作照常按流程进行。

### 7.3 Linux 与 Windows 的差异

| 项 | Windows（本机） | Linux |
| --- | --- | --- |
| 个人目录 | `%USERPROFILE%\.copilot`、`.codex`、`.claude`、`.agents` | `~/.copilot`、`~/.codex`、`~/.claude`、`~/.agents` |
| Claude Code 的 skill 链接 | junction（`New-Item -ItemType Junction`） | 符号链接（`ln -sfn`） |
| Codex `[[skills.config]]` 的路径 | `'D:\...\SKILL.md'`（TOML 单引号字符串，反斜杠不用转义） | `'/home/<user>/.../SKILL.md'` |
| 默认 shell | Copilot、Codex 用 PowerShell；Claude Code 用 Git Bash | 都是 bash。文档里的 PowerShell 命令要装 `pwsh` 才能直接运行，否则改写成 bash |
| venv 解释器 | `.venv\Scripts\python.exe` | `.venv/bin/python` |
| git 钩子 | Git for Windows 不看执行位 | 需要执行位；AIB 的钩子已在仓库中标为 `100755` |
| git 版本 | 2.53 | ≥2.45（R35）；Ubuntu 24.04 自带 2.43，可以用 `ppa:git-core/ppa` 升级 |
| 换行 | `core.autocrlf=true` | 不设或 `input` |
| Codex Desktop | 已使用 | 没有验证过，用 Codex CLI |
| WSL | — | 仓库放在 Linux 文件系统中（例如 `~/src`），不要放在 `/mnt/c`：跨文件系统访问慢，执行位和换行也容易出错 |

### 7.4 自检

在每个检出（包括 worktree）中运行：

```bash
git --version; node --version; openspec --version; python --version
copilot instruction list               # the repository loader files are listed
copilot skill list --json              # the four hidden OpenSpec skills show "enabled": false; no Superpowers skill
codex --no-daemon debug prompt-input   # the skill list has no hidden OpenSpec skill and no "superpowers:" entry
codex plugin list                      # Superpowers is disabled or absent
git config --get core.hooksPath        # AIB: .githooks
git config --show-origin --get-regexp "^trailer\."   # AIB: must print nothing (§6.4 item 16)
```

Claude Code 中运行 `/context all` 和 `/skill-doctor`：能看到契约（Dashboard 经 `CLAUDE.md`，AIB 经 `AGENTS.md`）和 6 个链接的 skill，看不到 Superpowers 的流程 skill。最后按各自契约中的测试命令，在每个仓库跑一次聚焦测试（例如两个仓库的 `scripts/tests`）。

## 8 预期改进与判据

### 8.1 试点要回答的问题

去掉流程层（Superpowers 插件和被代替的 OpenSpec skill），只保留方法 skill，R2 改用 `r2-change-loop`，所有工作先按 lane 分流——这样能不能明显降低 skill 读取量，同时质量不变差、不产生第二套计划、change 按时收尾。

| 判据 | 问题 | 基线（10-31..11-27） | 通过线 | 最小样本 |
| --- | --- | --- | --- | --- |
| C1 | skill 读取量是否明显下降 | Codex 子 agent 每会话 92,146 字符（543 个会话）；Codex 顶层每 turn 117,741（155 个 turn）；Copilot 交互会话每人工 turn 22,480（58 个 turn） | 每行不超过基线的 50%：46,073 / 58,870 / 11,240 | 子 agent 5 个会话；顶层 20 个 turn；Copilot 20 个 turn |
| C2 | 质量是否变差 | 每 100 个 commit 的 fix 数和 fix-on-recent 数：Dashboard 26.0 / 26.0（150 个 commit）；AIB 12.4 / 11.6（129 个 commit） | 不高于基线 | 每仓库 10 个 commit |
| C3 | 是否产生第二套计划 | Superpowers 文档：Dashboard 0、AIB 90；ledger 候选 13 / 15，都来自进行中的 change | 窗口内新增文档为 0；新增的候选经人工确认都不是第二套计划 | — |
| C4 | change 是否按时收尾 | Dashboard 有 8 个已完成未 archive（3 个逾期） | 窗口内完成、超过 7 天仍未 archive 的 change 为 0。已有的 8 个算遗留债，不计入；但改动其中任何文件，它就算进试点期 | — |

- C1 只统计 Codex 和 Copilot；Claude Code 没有基线，它的会话不计入 C1，它的提交和文档计入 C2、C3。
- 总判定：任一行 FAIL 即 FAIL；否则，C1 三行都样本不足、C2 四行都样本不足或读不到 C4 所需的 OpenSpec 状态时为 INSUFFICIENT（样本不足的单行不参与判定）；否则 C3 只有 ledger 候选时为 REVIEW，人工确认后改判；其余为 PASS。`pilot_metrics.py` 的退出码：PASS 0，REVIEW 2，FAIL 和 INSUFFICIENT 1。
- **信号**（不参与判定）：文档行占比（目标 ≤0.15；基线 Dashboard 0.242、AIB 0.458）、纯文档 commit 占比（目标 ≤0.20；基线 0.413、0.659）、Codex skill 列表长度（基线中位数 27,616 字符）、读取量最多的 skill（基线 `lsheng2-coding-review` 占 58%）、插件信号、同模型对照、Copilot autopilot 会话。

### 8.2 不容易量化的预期

- R0、R1 不再产生 OpenSpec 文档；fix 提交改 `openspec/` 的比例下降。
- 开场读取从数万 token 的 ledger 降到 15 行的 Now / Next / Blockers。
- 评审从多轮循环变为一次跨厂商评审，轮次和成本下降。
- 验收测试放在真实边界，F1 这类“出站请求没带 schema”的问题由测试发现，而不是靠文档或评审。
- 换工具、换会话、换机器不换流程。

### 8.3 局限

- 两段窗口的模型和工作内容不同：基线期 AIB 有大量 SDD 工作，Codex 顶层线程的模型和 effort 也会变；读取量的变化不全是流程带来的，要结合同模型对照解读。
- 样本小：Codex 的基线全部来自 AIB；Copilot 的基线只有 3 个会话、58 个人工 turn。
- 代理指标：C2 用 commit 前缀，不是真实的缺陷归因；C4 用最后修改时间代替验收时间；C3 用文件创建时间，切换分支会产生误报。
- 同一台机器上其他 agent 的会话也计入；续用的旧线程不受新流程约束。
- 观察效应：知道在试点，行为可能与平时不同。
- 结论只说明本机、当前工作方式下的效果；推广到其他人或团队之前要再验证。

### 8.4 按结果决策

| 结果 | 动作 |
| --- | --- |
| PASS | 推广：Copilot、Claude Code 在用户级停用 Superpowers（R21）；清完遗留 change 后加 archive 欠债门禁（R16）；之后每季度审计一次 |
| C2 FAIL | 回滚，再查缺的是哪类 oracle（测试）。不要把流程 skill 加回来 |
| C1 FAIL，C2 未 FAIL | 不回滚。找出读取量最多的 skill，拆分或改为只能显式调用，再跑 14 天 |
| C3 FAIL | 按样本找来源：Claude Code、续用的旧线程，还是 `r2-change-loop` 没有覆盖的场景。前两种纠正后继续，第三种修改 `r2-change-loop` |
| C4 FAIL | 先 archive，再查收尾为什么被跳过 |
| INSUFFICIENT | 4 周时仍为 INSUFFICIENT：延长 2 周，只延长一次；之后按已有结论的行下结论，并写明哪些行样本不足 |

## 9 下一步

1. **启动试点**（需要人操作）：Codex Desktop 当前任务结束后完全退出（包括托盘）→ `codex app-server daemon restart` → 在试点仓库新建线程做一个小任务 → `python "<pilot>\tools\pilot_metrics.py" preflight` 显示 READY → READY 之后的第一个完整日为第 1 天（S），最早 12-01。
2. **中期与结束检查**：S+14 当天或之后采集中期窗口（S..S+13），S+28 当天或之后采集结束窗口（S..S+27），按 §8.4 决策。中期 PASS 且 C1、C2 每行都有结论时，可以提前结束。
3. **清 archive 欠债**：Dashboard 的 8 个已完成 change 逐个确认验收后 archive（truth sync 到 `openspec/specs/`）；清完后加 archive 欠债门禁（R16）。
4. **5 个进行中的 DAG change**：每个在下一个里程碑前，按 `r2-change-loop`「Start a change」第 4–6 步为剩下的工作补上 `feature_list.json`、验收测试和批准记录（D10），之后按 `r2-change-loop` 推进。全部 archive 后，退役两个 DAG skill、角色 adapter 和 `.github/agents/*.agent.md` 中的 DAG 段落、`sync_agent_adapters.py`（R6）和 AIB 的 `.superpowers/sdd`（R5）。
5. **补真实边界的测试**：从 F1 开始，为出站请求、持久化、跨模块契约这类边界补验收测试。这是 C2 能否守住的关键。
6. **试点后统一配置**：统一 Copilot 用户级 `disabledSkills`（R14）；精简 Claude Code 用户级插件（R22）；决定 Codex 中角色 adapter 是否保留（R24）；修正 rubber-duck 绑定的不可用模型（R27）；统一三个工具的个人指令文件。
7. **可移植性**：
   - 把 AIB 契约和入口文件中写死的解释器路径改为与机器无关的写法。要先决定 worktree 用哪个 venv：现在的绝对路径让所有 worktree 共用主检出的 `.venv`；改成相对路径，就要每个 worktree 建一个 venv，或者用环境变量指定解释器。
   - 决定 AIB 是否加一个只有一行 `@AGENTS.md` 的 `CLAUDE.md`，去掉对 Claude 回退规则的依赖（需要同时修改 AIB 契约中“不要加 `CLAUDE.md`”的规定）。
   - Linux 上的 git 版本要求（R35）。
8. **CI**：两个仓库现在都没有运行中的 CI（R28、R29），所有门禁在本地运行。AIB 的 `.github/workflows/app-service-checks.yml` 是留给将来的，不会运行（AIB 的远端只会运行 `.gitlab-ci.yml`，而这个文件不存在）；计划中写的 “CI gate” 一律指本地门禁，不能拿 CI 当证据。需要 CI 时，再把测试、`compute_done.py`、size / whitespace 检查和提交消息检查搬进去。
9. **论文和试点结论进仓库**：试点结束后，把论文摘要和试点结论放进 `openspec/docs/historical/`，本文改为引用仓库内的文件。
10. **更新本文**：写入试点结论，更新 §6 的工具版本和 §8 的数字。

## 10 参考

**本仓库**
- [`AI_CONTRACT.md`](../../AI_CONTRACT.md)、[`AGENTS.md`](../../AGENTS.md)、[`CLAUDE.md`](../../CLAUDE.md)、[`.github/copilot-instructions.md`](../../.github/copilot-instructions.md)
- [`.agents/skills/r2-change-loop/SKILL.md`](../../.agents/skills/r2-change-loop/SKILL.md)、[`.github/skills/README.md`](../../.github/skills/README.md)
- [`.github/copilot/settings.json`](../../.github/copilot/settings.json)、[`.claude/settings.json`](../../.claude/settings.json)
- [`.github/ai-governance/README.md`](../../.github/ai-governance/README.md)、[`.github/file-size-limits.json`](../../.github/file-size-limits.json)
- [`scripts/compute_done.py`](../../scripts/compute_done.py)、[`scripts/check_file_size_limits.py`](../../scripts/check_file_size_limits.py)、[`scripts/check_diff_whitespace.py`](../../scripts/check_diff_whitespace.py)
- [`lsheng2-coding-review` 复盘](../../openspec/docs/historical/lsheng2-coding-review-postmortem.zh.md)

**AIB**（`D:\AIGC\Report_creater_agent`）
- `docs/common/AI-Agent-Contract.md`、`AGENTS.md`、`.github/copilot-instructions.md`
- `docs/commit-format.md`、`scripts/commit_msg_lint.py`、`scripts/setup-hooks.ps1`、`.githooks/`
- `.github/copilot/settings.json`、`.claude/settings.json`

**维护者本机**（不在仓库中，见 §1.3）
- `<paper>/frontier-llm-engineering-paper.md`、`<paper>/toolchain-decision.md`
- `<pilot>/pilot-record.md`、`<pilot>/research-addendum.md`、`<pilot>/tools/pilot_metrics.py`

**外部文档**（2026-11 核对）
- GitHub Copilot CLI：[创建 skill](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-skills)、[自定义指令](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions)、[配置目录](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference)、[关于 agent skill](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills)
- OpenAI Codex：[Skills](https://developers.openai.com/codex/skills)、[AGENTS.md](https://developers.openai.com/codex/guides/agents-md)、[配置参考](https://developers.openai.com/codex/config-reference)、[高级配置](https://developers.openai.com/codex/config-advanced)、[Codex app](https://developers.openai.com/codex/app)
- Claude Code：[Skills](https://code.claude.com/docs/en/skills)、[Memory](https://code.claude.com/docs/en/memory)、[Setup](https://code.claude.com/docs/en/setup)、[Settings](https://code.claude.com/docs/en/settings)
- [OpenSpec](https://github.com/Fission-AI/OpenSpec)
