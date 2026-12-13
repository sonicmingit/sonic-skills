---
name: sonic-svc-3D打印机状态
description: 通过 Home Assistant 查询 H2C、A1Mini 3D 打印进度、温度、剩余时间和摄像头快照，按要求汇报到飞书。
---

# sonic-svc-3D打印机状态

运行 `bash scripts/report.sh`，需要 Python 3。使用 SONIC_HA_TOKEN 或 PyYAML 读取 SONIC_SECRETS_FILE（默认 ~/openclaw/secrets.yaml）中 homeassistant.token。地址和截图目录可用 SONIC_HA_URL、SONIC_HA_WORKSPACE 调整。实体排障见 [实体表](references/entities.md)。
按设备报告在线、阶段、百分比、温度、层数、剩余分钟中实际取得的字段。H2C 仅有进度推测，0 或 100 不能证明空闲。A1Mini 离线优先，在线 running 表示打印，idle 表示待机。未知阶段、空值、请求失败单独说明。截图失败仍交付状态。
只发送本次 image 指向的有效图片。用户要求发飞书且已确定接收方时，使用可用的媒体发送工具附图，不将本地路径作为消息正文。确认交付后逐项清理 cleanup_files 内本次生成的文件。未交付保留并说明。
