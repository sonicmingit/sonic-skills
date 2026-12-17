---
name: sonic-svc-家庭控制台
description: 配置 HASS 家庭控制台（hass-console）的设备、房间与 3D 户型实体。从已确认实体清单 reviewed-devices.json、房间归属 custom.json、黑白名单 settings.json，到 3D 户型模型与 HA 实体的绑定（catalogue.json / bindings.seed.json / data/floorplan.json），并校验户型运行包。适用于部署后直接改配置文件，或通过管理接口 API 配置。
---

# sonic-svc-家庭控制台

配置自部署的 HASS 家庭控制台（项目 `hass-console`，Home Assistant 家庭控制台）。控制台是 React 面板 + Python 后端（aiohttp），读写 Home Assistant，并内嵌原生 3D 户型点控。h-ha 部署根为 `/home/ha/z-console`，唯一可写实例数据在 `data/`，3D 运行包在仓库 `deploy/floorplan/`（只读挂载到 `/run/floorplan`）。

动手前先读项目 `hass-console/README.md`、`FLOORPLAN.md`、`AGENTS.md`，以及后端 `server/home_console_server/` 下对应模块的校验代码。私有仓库：真实户型、实体标识、令牌与密钥不入库、不公开、不写入聊天产物。

## 三类实体

本控制台的“实体”分三层，互相独立、层层引用：

| 层 | 含义 | 权威配置 | 关键规则 |
|---|---|---|---|
| 设备实体 | HA 里的真实设备，控制台只订阅清单内实体 | `data/reviewed-devices.json` + `settings.json` 白名单 + `custom.json` 归属 | 未登记实体自动发现被禁止；实体域决定是否生成设备卡 |
| 3D 户型实体 | 3D 模型 `model_id` ↔ HA `entity_id` 的绑定 | `deploy/floorplan/bindings.seed.json`（初始）+ `data/floorplan.json`（运行时权威） | 绑定实体必须已在当前可见设备中；quickToggle 仅限 light |
| 房间实体 | 手动房间、`room_*` 户型入口、设备归房 | `custom.json` 的 rooms/assignments + `catalogue.json` 的 `room_*` + room 绑定 | 房间完全手动维护，不取自 HA 区域；未归房设备不在页面显示 |

三类实体的完整字段、域规则与关系见 [实体与字段](references/entities.md)。

## 配置入口与访问方式

同一份配置有三条读写路径，按任务选择，写入后必须核对：

1. **仓库内户型种子包**（本仓库 `hass-console/deploy/floorplan/`）：`catalogue.json`、`bindings.seed.json`、GLB 与清单。改后运行 `python scripts/check-floorplan.py` 校验；随后整包替换并同步 manifest。种子只在 `data/floorplan.json` 不存在时被读取，已保存配置继续由设置页维护。
2. **服务器实例数据**（`data/`，含 `reviewed-devices.json`、`custom.json`、`settings.json`、`layout.json`、`floorplan.json`）：直接编辑后需重载或重启容器生效。经 xterminal SSH 操作，改前先备份并核对实际路径（部署根 `/home/ha/z-console`，实例目录名以服务器为准，不凭本机猜测）。
3. **管理接口 API**：登录控制台后调用 admin 接口（见 [管理接口](references/api.md)）。写接口多数带 `expected` 并发校验，409 表示被其他页面改过，需重读后再写。

设备、房间、户型绑定分别对应哪些文件和接口，见 [配置方案](references/config-schema.md) 的「文件 ↔ 实体层」对照表。

## 设备配置

- 权威清单是 `data/reviewed-devices.json`（`schema_version` 必须为 1，`entities` 非空）。每个实体 `{id, name, device_class?, unit?, native?}`；只读传感器、插座/排插、舒适设备、充电器、笔记本、健康入口、信息源等另在清单内显式声明，服务端逐项校验，不按名称猜测。
- 显示过滤在 `settings.json` 的 `filterMode` + `whitelist`/`blacklist`（管理接口 `PUT /api/admin/filter`）。场景类实体（scene/script/button/input_button/automation）不参与黑白名单。
- 设备归房、改名、情景按钮在 `custom.json`（`assignments` / `entities` / `scenes`），接口 `PUT /api/admin/custom`、`PUT /api/admin/device-name`。
- 实体域决定能力：控制域 light/climate/media_player/fan/cover/vacuum/switch/input_boolean；温湿度/电池 sensor；门窗/人体/水浸/烟雾 binary_sensor；人在类 sensor（occupancy/presence/毫米波）。完整域与收录规则见 [实体与字段](references/entities.md)。

## 3D 户型实体配置

- 模型目录 `catalogue.json`：`{schemaVersion:1, models:[{id, title, room, kind, dimensions?, dimensionSource?, positionSource?, motionChannels?}]}`。当前 136 个模型（含 13 个 `room_*`）。改模型 ID 必须同步 GLB 节点 `extras.model_id`，否则 `check-floorplan.py` 报目录缺失。
- 绑定 `bindings.seed.json` / `data/floorplan.json`：`{schemaVersion:1, bindings:[{modelId, entityIds[], quickToggle?, enabled, note}]}`。规则：最多 300 条、每模型仅一条、每绑定 1–8 个实体且不重复、`note` ≤160 字、`quickToggle` 只接受该行已绑定的 light 实体；实体域限 light/switch/input_boolean/climate/fan/cover/media_player/vacuum；只能绑定控制台当前可见实体。
- 同一模型最多关联 8 个设备（如风扇灯同时绑灯和风扇）；左右两个模型可绑同一实体；房间入口 `room_*` 用 `quickToggle:null` 补充无独立模型的灯具/窗帘等。
- 新装实例读种子；已运行实例的 `data/floorplan.json` 是权威，不要覆盖，改运行绑定走设置页或 `PUT /api/admin/floorplan`（带 `expected`）。

## 房间实体配置

- 手动房间 `custom.json` 的 `rooms`：`{id, name, icon?}`，id 匹配 `[A-Za-z0-9_-]{1,48}`，名称 ≤12 字，最多 50 个；`assignments` 把实体归房，实体必须已发现且房间必须存在。
- 3D 户型里的房间入口是 `catalogue.json` 的 `room_*` 模型（kind=`room`），各自可用 floorplan 绑定补充设备；房间入口不被当作灯位、不产生额外模拟照明。
- 温湿度来源、有人传感器、子设备、传感器面板也在 `custom.json`（`metricSources` / `occupancy` / `children` / `sensorPanels`），保存时以当前发现结果清洗未知房间/实体。

## 校验与写入后核对

- 户型包：`python scripts/check-floorplan.py`，核对 manifest SHA-256、GLB 自包含、catalogue/seed 格式与 counts 一致。
- 后端校验以 `server/home_console_server/` 为准：`floorplan.py`（绑定）、`reviewed.py`（清单）、`store.py`（custom/layout/settings）、`comfort.py`/`chargers.py`/`laptop.py`/`health.py`/`information.py`（清单子项）。
- 每次写配置用 `expected` 旧值做并发校验；写超时先查询核实，不重复写。改完按原参数核对回读结果，不把“请求已接受”当“已生效”。
- 户型绑定改动不扩大控制权限：控制黑名单、全局只读、子账户只读、实体白名单、房间归属、服务/参数与可用性校验继续由既有后端执行。候选绑定未现场验证前不要写成“已完成”。

## 安全边界

- 仓库私有；`deploy/floorplan/`、真实 `data/` 内容、`reviewed-devices.json`、HA 令牌、密钥、证书、账号会话一律不入库、不公开、不写进 Skill 正文或聊天产物。
- 凭据只记录变量名与配置方法：HA 令牌经 `HOME_CONSOLE_HA_TOKEN_FILE`（只读挂载）或 `settings.json` 加密字段；服务器操作凭据走 xterminal SSH 已配置的凭据，Skill 不读取、不索要私钥或密码。
- 不覆盖现有 `data/floorplan.json`、`data/` 现有私有文件或 `.env`；更新户型包必须同步模型目录、绑定与 `manifest.json`。
- 需要保留的私有配置或备份放在 `<OneDrive>/AI/skill-secrets/sonic/sonic-svc-hass-console/`，独立于技能仓库。
