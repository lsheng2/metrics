# 普通启动与 Ctrl+C 人工验收

本次只验收 Windows 普通 `manage.py serve` 的启动、基础页面和手动 Ctrl+C
退出体验，不代表全部 reporting、F17 或 AIB 功能验收。真实 provider/model、
正式数据迁移、现有服务重启、legacy launcher 的 PID 强制停止均不在范围内。

执行状态只在
[唯一台账](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md)
维护。人工结果不能用自动 StopFile 或 fake 测试替代。

## 首次尝试的纠正

`v1` 的人工尝试返回 `-1`，stdout/stderr 均为空，没有正常退出报告，
不能验收通过。原目录及独立失败副本保留，不在原目录重跑。
旧指引中的 `1>`、`2>` 是错误的：在本机 PowerShell 7.6.10 中，
重定向会关闭 native command 的 standalone 模式；中断管道的
`StopProcessing()` 会调用 `Process.Kill()`。本机 .NET 10.0.15 的实现
调用 `TerminateProcess(..., -1)`。这与本次现象一致，但没有现场事件轨迹，
不能据此证明每一步实际时序，也不能宣称应用的 Ctrl+C 路径已经通过。

另一个相关层是 Windows venv redirector：本机选定的 `Scripts\python.exe`
与 CPython 的 `venvlauncher.exe` 模板逐字节相同。该 launcher 自己忽略
console 事件，等待真实 Python，并尝试将子进程加入 kill-on-close Job。
若归属建立，shell 强制结束 launcher 还可能中断真正的 host 清理；`-1` 不能直接归因于 Django
signal handler，也不能按“服务端口不再监听”推断优雅退出。
参见 [CPython 3.13.7 launcher](https://github.com/python/cpython/blob/v3.13.7/PC/venvlauncher.c#L374-L459)。

本版只纠正启动／取证方法，不改变产品代码、退出码标准或资源检查。
启动命令不得使用 `>`、`2>`、`2>&1`、`| Tee-Object` 或其他管道，
也不要启用 `Start-Transcript`：部分宿主的 transcription 会重新打开重定向。
输出留在终端，**退出后**再复制保存；不增加 wrapper 或 console 控制器。
源码依据：
[PowerShell 7.6.10 的重定向判定](https://github.com/PowerShell/PowerShell/blob/16ac95d24d87c61a5d8300dae2d0619db06c555c/src/System.Management.Automation/engine/NativeCommandProcessor.cs#L1759-L1852)、
[停止路径](https://github.com/PowerShell/PowerShell/blob/16ac95d24d87c61a5d8300dae2d0619db06c555c/src/System.Management.Automation/engine/NativeCommandProcessor.cs#L1449-L1473)。

## 本次 v2 结果与人工确认

v2 已由用户执行，Ctrl+C 后返回 `0`。原 `serve.stdout` 实际保存了两条
PowerShell 命令，而不是日志：复制下一条操作命令会替换剪贴板中的日志。
检查器正确拒绝该文件；这是取证步骤的易错点，不是又一次服务退出失败。

本次已从用户消息原文恢复记录，并通过未修改的退出报告校验：
两份报告无错误、资源 scope 完整且为空、producers sealed；原退出码文件为
`0`、无 fallback StopFile，10951 的后续连接被拒绝。恢复证据位于实例的
`capture-recovery`，原错误文件保留，不补写或覆盖。
用户已于 2026-12-07 16:43:46 +08:00 对随后提出的两项验收问题回复“确认”：
页面／导航／样式正常且体验可接受，一次 Ctrl+C 在 15 秒内返回，无第二次
中断、强制结束或 fallback。因此，本次普通启动／页面／Ctrl+C 人工验收
切片通过；不代表整个 Dashboard、AIB、原生 L2 或父级 Checkpoint2 已完成。
人工确认单独保存在 `capture-recovery\human-confirmation.json`，不改写之前
标注 pending 的历史技术观察。

**本实例已经使用，不要重新执行下面的启动步骤，也不必再次运行检查器。**
下列步骤保留为本次操作说明；未来若要重新尝试，必须先准备新实例并替换路径。

## 本机实例

- 源码候选：`0b4f3b880128bbcaacd68d385850f9898f7d45df` 的 Git 导出；
  后续验收准备文档不改变该候选的产品代码。
- 目录：`D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2`。
- 解释器：`D:\AIGC\d12-1202\venv-r2\Scripts\python.exe`，
  CPython 3.13.7、`ai-base-runtime 0.1.1.dev12`。
- 页面：`http://127.0.0.1:10951/`。端口在准备时可用，但不长期预占；
  如启动时报占用，停止本次验收，不结束占用它的进程。
- 使用该目录内独立 SQLite、state、archive 和 temp；数据库及静态资源已准备。
  模型配置为空，项目运行与 HSD live sync 关闭，不复制真实业务数据或凭据。
- 本次服务已退出；没有为下一次操作准备的运行实例。

源代码及所有上级目录均检查过 `.env` 不存在，启动准备会再次只检查存在性，
不读取内容。v2 的迁移、静态收集和 Django check 单独执行；沿用未改产品
的 v1 普通启动／StopFile 预检证据，不把它当作 v2 交互 Ctrl+C 证据。

## 1. 打开专用终端并检查准备

打开一个新的 **PowerShell 7** 专用终端，使用 `pwsh -NoLogo -NoProfile`
避免 profile 自动启用 transcription。不要使用正在运行其他服务或 agent 的终端。
以下脚本只清理这个终端进程的环境变量并设置 synthetic 验收环境，
不更改用户／系统环境，不启动服务器：

```powershell
& 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2\prepare-console.ps1'
```

预期显示 `Synthetic environment selected in THIS terminal only`。
如果脚本报错，保留错误，不绕过 `.env`、版本或已有工件检查。
这份实例只做一次人工尝试；失败后不得覆盖日志重跑。

## 2. 普通前台启动

在同一终端执行以下单行命令。不加 `-I`、不使用 launcher、Start-Process、
后台作业或额外的 console 控制工具：

```powershell
& 'D:\AIGC\d12-1202\venv-r2\Scripts\python.exe' manage.py serve --host 127.0.0.1 --port 10951 --stop-file 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2\manual\manual.stop'
```

不要给这条命令追加输出重定向或管道。输出直接显示在终端；没有持续输出
不代表启动失败。终端应一直等待服务退出，不要重复启动。

## 3. 检查页面

在浏览器打开 `http://127.0.0.1:10951/`，最长等待 30 秒：

1. 页面可打开，没有启动错误或 HTTP 500。
2. 基础导航和样式可见，刷新仍可访问。
3. 空数据库下缺少项目、图表或真实数据是预期，不创建真实连接、不触发模型。

记录你看到的结果；页面未就绪也不要延长等待或另起实例。
本次页面检查不是整个 Dashboard 业务流程或所有 UI 的验收。

## 4. 亲自按一次 Ctrl+C

回到**第 2 步启动服务的那个终端**，亲自按一次 `Ctrl+C`。
不要点关闭窗口，不要用 Ctrl+Break，不要按其他服务终端的快捷键。

预期：最多等待 15 秒回到 PowerShell 提示符，无需第二次中断或强制结束。
立即记录该原生命令的退出码，先不要执行别的原生命令：

```powershell
$serveExitCode = $LASTEXITCODE
[IO.File]::WriteAllText('D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2\manual\terminal-exit-code.txt', [string]$serveExitCode)
$serveExitCode
```

正常退出应为 `0`。若为空、非零或未返回提示符，都不判定成功。
若终端中存在文本选区，先取消选择再按 Ctrl+C；否则快捷键可能只是复制文本。

## 5. 检查技术记录并反馈

未来新实例需要保存记录时，先在终端复制服务的完整输出，**直接粘贴到文本
编辑器**，再另存为新实例的 `manual\serve.stdout`（UTF-8）。
务必包含 `serve_exit_inventory` 和 `serve_exit_cleanup` 两条完整 JSON，
不能只复制截图或折断的片段。保存完成后，再复制并运行该新实例的检查命令。
不要先复制日志、随后再复制一条使用 `Get-Clipboard` 的命令；后者会覆盖前者。

这里的 `serve.stdout` 是退出后人工保存的终端记录，不是启动重定向文件。
本次 v2 的错误记录不覆盖、不重验；恢复记录已经单独校验并保留来源。
检查规则未放宽：只读取日志和退出码、探测这一端口是否仍可连接，并检查既有 exit/resource
报告；不查找 PID、不结束任何进程。成功会生成
`manual\manual-observation.json`，但仍不会自动签署人工验收。

请反馈三项：**页面检查结果、是否一次 Ctrl+C 正常返回、退出码**。
只有你明确确认本次体验可接受，并且技术报告一致，才能记录这部分 Checkpoint2。
L2 原生测试和父级产品验收不能随之勾选。

## 失败时

- 任一步失败：保留整个目录，不重复启动，不覆盖日志，不运行 launcher stop、
  `taskkill`、按 PID 结束或全机进程清理。
- Ctrl+C 后仍未返回时，可在**另一个新终端**仅写入这个实例专用的 StopFile：

  ```powershell
  [IO.File]::WriteAllText('D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2\manual\manual.stop', 'manual-fallback')
  ```

  这是失败后的协作退出，不是 Ctrl+C 验收通过。等待 15 秒；若仍未退出，
  保留终端并告知协调者，不自行关闭窗口或扩大清理范围。
- 准备脚本更改了专用终端的进程环境。全部退出并完成记录后可关闭该终端，
  不要继续用它做日常开发。
