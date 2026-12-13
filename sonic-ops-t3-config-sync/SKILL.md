---
name: sonic-ops-T3配置同步
description: 备份、恢复或同步 T3 Code 的桌面配置、服务端用户数据和对话记录。说"备份"/"恢复"/"同步 T3 配置"时执行；首次使用时先确认备份目录，默认使用 OneDrive 下的 Backup/AI/t3code；确认后才执行操作。通过 scripts/t3-config.ps1 把数据保存到指定目录或从指定目录还原。
---

# sonic-ops-T3配置同步

## 用途与触发

备份、恢复或同步当前电脑上的 T3 Code 桌面配置和服务端用户数据，包括账号、设置、MCP 服务器、对话数据库及服务端附件等，便于重装、换机或故障恢复。

用户说下面任意一句即可触发，不必使用固定句式：

- "备份 T3 配置"、"备份"、"同步 T3 配置"
- "恢复 T3 配置"、"恢复"
- "设置备份目录"、"把备份目录改到 XXX"
- "查看备份目录"、"查看备份列表"

## 备份与恢复的内容

- 桌面客户端数据：`%APPDATA%\t3code-v2`，包含客户端账号状态、设置及 Electron 本地数据。
- 服务端用户数据：`%USERPROFILE%\.t3\userdata`，包含 `statev2.sqlite` 对话数据库、附件、服务端设置等。聊天记录由 T3 Code 服务端保存；只备份桌面客户端目录不足以恢复聊天记录。
- 项目/工作区文件：保存在用户各自选择的项目目录，不属于以上两个目录，不会由本技能自动备份。
- 如果服务端显式使用了自定义 `--base-dir`，其用户数据目录是 `<base-dir>\userdata`；本脚本当前自动处理默认 `%USERPROFILE%\.t3\userdata`。自定义位置不会被自动发现或纳入备份。
- 跳过桌面客户端 Electron 的可再生成缓存目录（Cache、Code Cache、GPUCache、ShaderCache 等）。服务端 `userdata` 会完整复制，以保留数据库及附件。

## 备份目录

- 建议默认备份目录：`<OneDrive>\Backup\AI\t3code`。首次使用前询问用户确认；用户可改为指定目录。
- 每次备份在该目录下生成一个带时间戳的子目录：`backups\<yyyyMMdd-HHmmss>\`。
- 可通过"设置备份目录"改为任意目录；确认后的目录保存在本机配置文件中，不进入技能仓库。

## 使用方法

### 备份

1. 先退出 T3 Code，并停止仍在运行的 T3 后台服务。脚本会检测桌面进程和 Windows 计划任务；SQLite 对话数据库在服务运行时可能仍在写入。
2. 每次用户发起备份时，若用户没有明确说明，先询问本次是否也备份服务端 `userdata`（包含对话数据库和附件）。不备份是默认值；用户明确要求包含时才加参数。
3. 不含 `userdata` 时运行 `scripts/t3-config.ps1 backup`；用户确认包含时运行 `scripts/t3-config.ps1 backup -IncludeUserData`。完成后报告本次包含的数据种类、备份目录与时间戳。

### 恢复

1. 先完全退出 T3 Code 并停止后台服务（脚本会校验，若客户端或服务仍在运行则拒绝恢复，防止数据库损坏或文件被占用）。
2. 对 Agent 说"恢复"或"恢复 T3 配置"。默认恢复最近一次备份；也可指定时间戳。
3. 恢复前脚本会自动备份将被覆盖的数据；如果目标备份含 `userdata`，安全备份也会包含当前 `userdata`。脚本只恢复目标备份中实际包含的数据；旧版或仅桌面数据的备份恢复时保留当前服务端数据和聊天记录。
4. 重新打开 T3 Code 即生效。

### 设置备份目录

用户给出目录后运行 `scripts/t3-config.ps1 set-dir "<用户指定目录>"` 保存选择。

## 执行步骤

Agent 执行本技能时：

1. 定位本技能目录下的脚本 `scripts/t3-config.ps1`。
2. 首次使用时展示建议目录 `<OneDrive>\Backup\AI\t3code` 并询问是否确认，或请用户提供其他目录。明确确认后运行 `set-dir` 保存选择。未确认时不备份、恢复或列出该目录内容。
3. 根据用户意图选择命令：`backup`、`restore`、`set-dir`、`list`、`show-dir`。
4. 用户发起备份时，先确认这次是否包含服务端 `userdata`（若用户已明确选择则不重复询问）；根据回答传入 `-IncludeUserData` 或不传。脚本会检查 T3 Code 状态、跳过桌面缓存，并在恢复前为将覆盖的数据创建安全备份。
5. 恢复完成后提示用户重新打开 T3 Code。

脚本命令一览：

```powershell
pwsh -NoProfile -File "scripts/t3-config.ps1" backup          # 仅备份桌面配置
pwsh -NoProfile -File "scripts/t3-config.ps1" backup -IncludeUserData # 同时备份聊天数据、附件等
pwsh -NoProfile -File "scripts/t3-config.ps1" backup "备注" -IncludeUserData # 包含 userdata 并备注
pwsh -NoProfile -File "scripts/t3-config.ps1" restore         # 恢复最近一次
pwsh -NoProfile -File "scripts/t3-config.ps1" restore 20261201-103000  # 恢复指定备份
pwsh -NoProfile -File "scripts/t3-config.ps1" list            # 列出备份
pwsh -NoProfile -File "scripts/t3-config.ps1" set-dir "<用户指定目录>"  # 保存已确认的备份目录
pwsh -NoProfile -File "scripts/t3-config.ps1" show-dir        # 查看备份目录
```

详细说明见 [使用说明.md](使用说明.md)。

## 恢复保护

先核实目录、时间戳与 backup-manifest.json。无清单、来源不符、结构异常或进程检查失败时停止。备份完成后才发布为时间戳目录。恢复先暂存并检查非空，再安全备份当前数据，切换失败尝试逆序恢复。旧版平铺备份只恢复桌面数据。预留临时空间，核实配置与聊天后再按授权清理 .old-*、.stage-*、.partial-*。目录切换不能保证断电后自动回滚，文件结构通过也不保证数据库一致。
