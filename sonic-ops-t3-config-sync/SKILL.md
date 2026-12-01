---
name: sonic-ops-T3配置同步
description: 备份、恢复或同步 T3 Code 的应用配置（账号、设置、MCP 服务器等）。说"备份"/"恢复"/"同步 T3 配置"时执行；首次使用时先确认备份目录，默认使用 OneDrive 下的 Backup/AI/t3code；确认后才执行操作。通过 scripts/t3-config.ps1 把配置保存到指定目录或从指定目录还原。
---

# sonic-ops-T3配置同步

## 用途与触发

备份、恢复或同步当前电脑上 T3 Code 的应用配置，让账号、设置、MCP 服务器等配置在重装、换机或出现异常时能够一键保存和还原。

用户说下面任意一句即可触发，不必使用固定句式：

- "备份 T3 配置"、"备份"、"同步 T3 配置"
- "恢复 T3 配置"、"恢复"
- "设置备份目录"、"把备份目录改到 XXX"
- "查看备份目录"、"查看备份列表"

## 备份与恢复的内容

- 源目录：`%APPDATA%\t3code-v2`（位于当前用户应用数据目录）。
- 内容：T3 Code 应用内保存的账号、设置、MCP 服务器、会话数据等（IndexedDB、Local Storage、Session Storage、Preferences、Local State 等）。
- 跳过内容：Electron 的可再生成缓存目录（Cache、Code Cache、GPUCache、ShaderCache 等），这些在下次启动时会自动重建，无需备份，能显著减小备份体积。

## 备份目录

- 建议默认备份目录：`<OneDrive>\Backup\AI\t3code`。首次使用前询问用户确认；用户可改为指定目录。
- 每次备份在该目录下生成一个带时间戳的子目录：`backups\<yyyyMMdd-HHmmss>\`。
- 可通过"设置备份目录"改为任意目录；确认后的目录保存在本机配置文件中，不进入技能仓库。

## 使用方法

### 备份

1. （建议）先退出 T3 Code，避免备份时文件正在写入导致结果不一致。
2. 对 Agent 说"备份"或"备份 T3 配置"。
3. Agent 运行脚本 `scripts/t3-config.ps1 backup`，完成后会报告备份目录与时间戳。

### 恢复

1. 先完全退出 T3 Code（脚本会校验，若 T3 Code 正在运行则拒绝恢复，防止文件被占用）。
2. 对 Agent 说"恢复"或"恢复 T3 配置"。默认恢复最近一次备份；也可指定时间戳。
3. 恢复前脚本会先把当前配置自动备份一份（防止误操作），再覆盖回 `%APPDATA%\t3code-v2`。
4. 重新打开 T3 Code 即生效。

### 设置备份目录

用户给出目录后运行 `scripts/t3-config.ps1 set-dir "<用户指定目录>"` 保存选择。

## 执行步骤

Agent 执行本技能时：

1. 定位本技能目录下的脚本 `scripts/t3-config.ps1`。
2. 首次使用时展示建议目录 `<OneDrive>\Backup\AI\t3code` 并询问是否确认，或请用户提供其他目录。明确确认后运行 `set-dir` 保存选择。未确认时不备份、恢复或列出该目录内容。
3. 根据用户意图选择命令：`backup`、`restore`、`set-dir`、`list`、`show-dir`。
4. 用 PowerShell 运行脚本并转述结果。脚本会检查 T3 Code 状态、跳过缓存目录并在恢复前创建安全备份。
5. 恢复完成后提示用户重新打开 T3 Code。

脚本命令一览：

```powershell
pwsh -NoProfile -File "scripts/t3-config.ps1" backup          # 备份
pwsh -NoProfile -File "scripts/t3-config.ps1" backup "备注"   # 备份并备注
pwsh -NoProfile -File "scripts/t3-config.ps1" restore         # 恢复最近一次
pwsh -NoProfile -File "scripts/t3-config.ps1" restore 20261201-103000  # 恢复指定备份
pwsh -NoProfile -File "scripts/t3-config.ps1" list            # 列出备份
pwsh -NoProfile -File "scripts/t3-config.ps1" set-dir "<用户指定目录>"  # 保存已确认的备份目录
pwsh -NoProfile -File "scripts/t3-config.ps1" show-dir        # 查看备份目录
```

详细说明见 [使用说明.md](使用说明.md)。
