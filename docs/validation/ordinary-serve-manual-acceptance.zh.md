# 普通启动与 Ctrl+C 人工验收

本次只验收 Windows 普通 `manage.py serve` 的启动、基础页面和手动 Ctrl+C
退出体验，不代表全部 reporting、F17 或 AIB 功能验收。真实 provider/model、
正式数据迁移、现有服务重启、legacy launcher 的 PID 强制停止均不在范围内。

执行状态只在
[唯一台账](../../openspec/changes/add-provider-neutral-project-reporting/tasks.md)
维护。人工结果不能用自动 StopFile 或 fake 测试替代。

## 已准备的本机实例

- 源码候选：`0b4f3b880128bbcaacd68d385850f9898f7d45df` 的 Git 导出；
  后续验收准备文档不改变该候选的产品代码。
- 目录：`D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1`。
- 解释器：`D:\AIGC\d12-1202\venv-r2\Scripts\python.exe`，
  CPython 3.13.7、`ai-base-runtime 0.1.1.dev12`。
- 页面：`http://127.0.0.1:10950/`。端口在准备时可用，但不长期预占；
  如启动时报占用，停止本次验收，不结束占用它的进程。
- 使用该目录内独立 SQLite、state、archive 和 temp；数据库及静态资源已准备。
  模型配置为空，项目运行与 HSD live sync 关闭，不复制真实业务数据或凭据。
- 没有等待人工操作的后台服务。须由下面的命令在专用前台终端启动。

源代码及所有上级目录均检查过 `.env` 不存在，启动准备会再次只检查存在性，
不读取内容。自动预检使用另一份临时数据库，已通过普通启动、HTTP 就绪、
StopFile 退出及原始 Job 正常清空；这不证明交互 Ctrl+C 已通过。

## 1. 打开专用终端并检查准备

打开一个新的 **PowerShell 7** 终端。不要使用正在运行其他服务或 agent 的终端。
以下脚本只清理这个终端进程的环境变量并设置 synthetic 验收环境，
不更改用户／系统环境，不启动服务器：

```powershell
& 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\prepare-console.ps1'
```

预期显示 `Synthetic environment selected in THIS terminal only`。
如果脚本报错，保留错误，不绕过 `.env`、版本或已有工件检查。
这份实例只做一次人工尝试；失败后不得覆盖日志重跑。

## 2. 普通前台启动

在同一终端执行以下单行命令。不加 `-I`、不使用 launcher、Start-Process、
后台作业或额外的 console 控制工具：

```powershell
& 'D:\AIGC\d12-1202\venv-r2\Scripts\python.exe' manage.py serve --host 127.0.0.1 --port 10950 --stop-file 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\manual\manual.stop' 1> 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\manual\serve.stdout' 2> 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\manual\serve.stderr'
```

日志写入文件，因此前台没有持续输出是正常的。终端应一直等待服务退出，
不要因没有输出而重复启动。

## 3. 检查页面

在浏览器打开 `http://127.0.0.1:10950/`，最长等待 30 秒：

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
[IO.File]::WriteAllText('D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\manual\terminal-exit-code.txt', [string]$serveExitCode)
$serveExitCode
```

正常退出应为 `0`。若为空、非零或未返回提示符，都不判定成功。

## 5. 检查技术记录并反馈

仍在该终端执行：

```powershell
& 'D:\AIGC\d12-1202\venv-r2\Scripts\python.exe' -I -B 'D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\check-manual.py'
```

它只读取日志和退出码、探测这一端口是否仍可连接，并检查既有 exit/resource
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
  [IO.File]::WriteAllText('D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v1\manual\manual.stop', 'manual-fallback')
  ```

  这是失败后的协作退出，不是 Ctrl+C 验收通过。等待 15 秒；若仍未退出，
  保留终端并告知协调者，不自行关闭窗口或扩大清理范围。
- 准备脚本更改了专用终端的进程环境。全部退出并完成记录后可关闭该终端，
  不要继续用它做日常开发。
