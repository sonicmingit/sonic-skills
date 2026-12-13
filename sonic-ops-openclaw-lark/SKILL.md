---
name: sonic-ops-飞书插件运维
description: 飞书官方 OpenClaw 插件自动更新失败、tgz 解压超时或指定版本手动升级时使用。
---

# sonic-ops-飞书插件运维

在目标用户的 Bash 环境确认 npm、tar、node 与 ~/.openclaw 路径。先核对当前版本和目标，已满足时跳过。禁止并发升级。
运行 `bash scripts/update-openclaw-lark.sh`，指定精确版本加 `--version 版本号`，需保留下载包加 `--keep-tgz`。先下载解包核对包名和版本，再将旧版移到 extensions/_backup 后切换。切换失败且目标为空时尝试恢复。
默认只检查 plugins.allow，用户明确允许修改才加 `--fix-plugins-allow`。只支持标准 JSON，写前保留备份。配置检查在安装后，失败时先核实实际版本。复核 openclaw plugins list 和 openclaw status，缺命令或状态异常标记未验收。回退时先隔离新版再还原原目录，配置另行比对恢复。报告前后版本、备份位置和加载状态。
