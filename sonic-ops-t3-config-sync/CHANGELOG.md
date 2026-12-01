# 更新日志

## 2026-12-01

### 首次创建

- 新增技能 `sonic-ops-T3配置同步`，用于备份、恢复或同步 T3 Code 应用配置（`%APPDATA%\t3code-v2`）。
- 提供 `scripts/t3-config.ps1` 脚本，支持 `backup` / `restore` / `list` / `set-dir` / `show-dir` 命令。
- 备份时自动跳过 Electron 可再生成缓存目录；恢复前自动备份当前配置并校验 T3 Code 已退出。
- 默认备份目录为 `<OneDrive>\Sync\AI\t3code`，可通过 `set-dir` 自定义，配置保存在本机 `~/.config/t3-config-sync/config.json`。
- 新增 `使用说明.md` 使用说明文档与 `agents/openai.yaml` 界面元数据。
