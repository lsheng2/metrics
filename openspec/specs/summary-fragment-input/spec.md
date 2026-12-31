# summary-fragment-input Specification

## Purpose

定义由应用拥有的无损分片计划、原 key 顺序执行和计量，保留分片声明、当前来源权限及可重建的接受投影。历史请求、输入隐私和已付费分片工作不能因合并准入、失败或恢复而被丢弃、重置或伪装为新的执行资格。

## Requirements

### Requirement: Application-owned lossless fragment plans
应用 SHALL 在任何 fragment dispatch 前生成确定性、可重建的完整输入计划，绑定原 project、stage、
source、principal、rule、baseline、target、logical input hash、精确 profile/schema 身份和原 deadline。
计划 SHALL 保留每个记录的身份、JSON pointer、UTF-8 字节区间与原对象 hash，不以截断或模型摘要代替原文。

#### Scenario: Unicode and oversized single-record reconstruction
- **GIVEN** 一个已授权的完整 canonical 输入，其单个记录超过单 task 输入上限且包含多字节 Unicode
- **WHEN** 应用生成 fragment 计划并按该计划重组原输入
- **THEN** 重组字节、记录顺序、区间及 hash 与原 canonical 输入完全相同
- **AND** 每个实际 task 输入连同封装开销不超过65,536字节，且最多包含64个证据成员
- **AND** 规划与重组不调用模型或运行时

#### Scenario: Deterministic identity and complete admission refusal
- **GIVEN** 相同原始输入、身份、profile/schema、操作身份和 deadline，以及边界内外的测试样本
- **WHEN** 计划被重复生成或从原字节重开
- **THEN** 原计划、fragment key 和预定 merge key 保持一致
- **AND** 原始 canonical 输入超过1,048,576字节、需要超过16个 fragment，或单 task 无法满足封装后上限时，在第一次 dispatch 前明确拒绝
- **AND** 不保留一个冒充完整输入的子集，不扩充原预算，也不承诺每个小于1MiB的输入都能装入16片

### Requirement: Original-key sequential execution and accounting
应用 SHALL 复用现有 journal 和 TaskRunPort 顺序推进最多16个 fragment 及一次 merge。
每次调用的精确 request SHALL 在对应 dispatch 前持久化；merge 的 request 字节 SHALL 仅在实际子结果
确定后冻结，不能把预定 key 当作已经存在的请求。所有调用 SHALL 使用原业务操作的剩余预算和 deadline。
运行时 SHALL 继续拥有执行与 usage 事实，应用不得建立第二套执行或费用真相。

#### Scenario: Unknown fragment submission recovers by its original key
- **GIVEN** 已持久化的 fragment request 发起后丢失返回，且该请求的执行结果仍未知
- **WHEN** 应用重开原计划并继续推进
- **THEN** 仅以原 key 查询和观察，不重提、不换 key、不续期 deadline 或退还已经使用的预算
- **AND** 未决 fragment 阻止 merge，历史请求和已有结果保持不变

#### Scenario: Shared deadline budget and cancellation stop later dispatch
- **GIVEN** 子调用之间发生取消、原 deadline 或预算耗尽，或下一次准入所需的 usage 事实仍未知
- **WHEN** 应用继续推进原计划
- **THEN** 不发起新的 fragment 或 merge 调用
- **AND** 已发生的 usage 按运行及其实际来源保留，未知不当0，原 key 观测与新执行权限保持分离

### Requirement: Fragment-scoped claims and inherited provenance
fragment 输出 SHALL 仅引用其实际输入中提供的记录与区间。应用 SHALL 校验这些引用与原计划、原文及
对应子运行的绑定。merge SHALL 只选择、排序或去重其输入中已有的 claim ID，不生成新自由文本。
继承的引用链 SHALL 标明来自 fragment，不把 merge 对候选 claim 的观察伪装成对原文的直接观察。
结构及引用校验 SHALL NOT 被当作自然语言事实正确或 human adoption 的证明。

#### Scenario: Valid inherited claims and refused unseen references
- **GIVEN** 同一计划内可验证的 fragment claim，以及未提供区间、未知 claim、foreign plan 或改 hash 的反例
- **WHEN** 应用校验 fragment 结果或 merge 的 claim 选择
- **THEN** 合法选择保留 fragment运行到实际原文区间再到原对象的引用链
- **AND** 其余反例不能被接受或推进 accepted/editorial 水位
- **AND** 只有实际交付的 `/evidence/<index>` 记录可支持业务引用；其他已交付记录仅供上下文，即使区间与 quote 字节正确也不能作为 citation
- **AND** 新选择的 fragment profile 指令与输出 schema SHALL 明确这一静态资格边界，empty claims 仍合法，应用继续校验真实成员、区间及来源权限
- **AND** 工单状态仍来自 provider capture，而不是任何模型 claim
- **AND** merge 恰好选择一个 what、current_position 和 verification；缺少或同 kind 多选明确拒绝，不取首项或拼接
- **AND** blocker/limitation claim 的 value 为 null，仅从已验证引用生成原 evidence ref 数组；next_action 保持所选顺序

### Requirement: Source authority and acceptance fences remain current
应用 SHALL 在每次 fragment dispatch、merge 和最终接受时重验现有 source、补充资料授权和 accepted revision。
有意分片不是必需 coverage 不完整；缺失必需 source coverage、缺失结果、失权或未决状态 SHALL 阻止最终接受。

#### Scenario: Revocation and CAS changes fence remaining work
- **GIVEN** 已存在 fragment 结果，但来源或补充资料授权被撤销，或 accepted revision 已变化
- **WHEN** 后续 fragment、merge 或最终接受被请求
- **THEN** 在原有权限和 CAS 边界拒绝对应行动，保留已经发生的运行事实
- **AND** 不宣称可以撤回模型先前已经观察的数据，不推进 accepted 或 editorial 水位

### Requirement: One reconstructable accepted projection
新模式的接受记录 SHALL 在现有 journal 下绑定完整 logical input hash、plan digest、精确 fragment/merge
profile definition 和 output-schema digest、全部子运行 receipts 及原 merge 运行结果。
最终候选 SHALL 是应用从所选 claim 确定性组装的投影，不得伪装成 merge 模型的原始输出或覆盖原 usage。
生产读取、补充资料验证和重开校验 SHALL 重建并核验同一投影。Save、Finalize 和人工 adoption SHALL 保持独立。

#### Scenario: Successful merge yields one readable verified candidate
- **GIVEN** 同一原计划的全部 fragment 和一次 merge 已通过结构、引用、授权与预算验证
- **WHEN** 真实本地 journal 经 installed dev12 的 scripted TaskRunPort 完成接受，然后重开并通过生产 report reader 读取
- **THEN** 只产生一次最终接受，读取结果与确定性投影相同
- **AND** 原 merge 输出和所有逐运行 usage 可追溯且未知不当0
- **AND** 未经人工 adoption 的候选不能成为可信叙述基线，Save 不能代替 Finalize
- **AND** 应用 projection 使用独立 schema 身份和 recipe，保留动作选择顺序及按首次出现去重的原 evidence refs，不伪造 profile_revision
- **AND** 每个所选 claim 的全部引用区间单独保留，明确绑定 canonical evidence-row hash；不因展示 ref 去重而丢失 lineage
- **AND** canonical candidate 超过65,536字节时明确拒绝，不截断、拼接或发明 fallback
- **AND** 持久化的 candidate/digest 必须由原 child journal request/snapshot/result 及 merge 选择重建核对，结果副本不是第二份执行真相
- **AND** candidate 或 merge 选择虽重算局部 hash，child 身份或 receipt 缺失错接，以及 plan/span 改动，仍被真实 review/report reader 拒绝，原字节和 accepted/editorial 水位不变

### Requirement: Historical requests and input privacy are preserved
现有 summary@3/@4、历史请求和回执 SHALL 保持原字节及原验证语义。新模式 SHALL 使用已选择的新 profile
身份，不原地修改历史记录或原 runtime 制品。任务输入 SHALL 不包含 host/tracker/model 凭据、私有路径或隐式 Chat 历史。

#### Scenario: Historical bytes and synthetic configuration secrets remain isolated
- **GIVEN** 旧 profile 的请求/结果以及环境、配置和私有路径中的合成 secret canary
- **WHEN** 旧记录被读取、原 key 被恢复或新模式输入被捕获
- **THEN** 旧字节不被重写或悄然升级，原 key/deadline 不变
- **AND** 当前 fragment profile 版本改变时，旧 fragment 计划、child request 和 claims 仍按持久化的精确 profile/version/definition/schema 身份验证，而不是使用新的默认版本重建；未知或错配身份拒绝
- **AND** canary 不进入任务输入；该证明不冒充对任意业务原文内秘密的普遍脱敏

### Requirement: Merge admission cannot discard paid fragment work
完整 merge 输入 SHALL 在 merge dispatch 前按同一单 task 上限检查。若不满足，应用 SHALL 保留所有
已完成 fragment 结果和 usage，不截断、不隐式重新分片、不递归追加任务或重试。

#### Scenario: Merge overflow retains results without another model call
- **GIVEN** fragment 已执行并消耗预算，其完整结果集合令 merge 输入超过65,536字节
- **WHEN** 应用准备 merge
- **THEN** 零 merge 调用、零 accepted 推进，所有原结果及 usage 仍可按原计划读取
- **AND** 原始输入及 fragment 的准入检查发生在第一次 dispatch 前，merge 实际输入的检查发生在 merge dispatch 前
