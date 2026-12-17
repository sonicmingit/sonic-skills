# 配置方案

## 文件 ↔ 实体层对照

| 配置文件 | 部署位置 | 维护方式 | 对应实体层 |
|---|---|---|---|
| `deploy/floorplan/catalogue.json` | 仓库内，只读挂载 `/run/floorplan` | 仓库编辑 + `check-floorplan.py` | 3D 户型模型目录（含 room_* 入口） |
| `deploy/floorplan/bindings.seed.json` | 同上 | 同上 | 3D 户型绑定种子（仅新实例） |
| `data/floorplan.json` | 服务器 `data/` | 设置页 / `PUT /api/admin/floorplan` | 3D 户型绑定（运行时权威） |
| `data/reviewed-devices.json` | 服务器 `data/`（经 `HOME_CONSOLE_REVIEWED_PROFILE` 引用） | 服务器编辑 + 重启 | 设备实体权威清单 |
| `data/settings.json` | 服务器 `data/` | 设置页 / `PUT /api/admin/settings`、`PUT /api/admin/filter` | 设备可见性与控制开关 |
| `data/custom.json` | 服务器 `data/` | 设置页 / `PUT /api/admin/custom` | 房间、设备归属、改名、情景 |
| `data/layout.json` | 服务器 `data/` | 设置页 / `PUT /api/layout` | 布局（卡片尺寸、顺序、常用、房间导航） |

`data/` 文件是唯一可写实例数据，权限 600/700，不入 Git。服务器路径以部署根 `/home/ha/z-console` 下实例为准，改前经 xterminal SSH 核对实际目录名并备份。

## settings.json（设备可见性与控制）

`{haUrl, controlEnabled, controlBlacklist, motionCapture, dataSource, tokenEncrypted, filterMode, blacklist, whitelist, theme, homeTitle, brandTitle, tileScale, accent, seasonRules, seasonDemo, musicUrl, embeddedPagesEncrypted, go2rtcUrl, allOffKinds, allOffScopes, allOffEntities, allOffExcludes, weatherPlace, people}`

- `filterMode`：`whitelist`（默认，只显示 whitelist 内实体）或 `blacklist`（黑名单排除）。场景域不参与过滤。
- `controlBlacklist`：控制黑名单（仅查看），经闭包展开，同一供电/绑定设备组的控制入口一起锁定。
- `dataSource`：`demo` 或 `live`；`live` 需要 HA 地址 + 令牌。
- `tokenEncrypted`：HA 令牌 Fernet 加密；若部署用 `HOME_CONSOLE_HA_TOKEN_FILE` 则令牌由文件提供、界面不可替换。
- 其余为显示与自动化配置，改字段前看 `store.py` 的 `Settings` 与 `_load_settings` 对默认值/上限的处理。

## custom.json（房间、归属、情景与房间附属）

结构见 [实体与字段](entities.md) 第 3 节，完整键：

`{rooms, assignments, scenes, entities, cameras, metricSources, occupancy, battery, children, sensorPanels, panelNames}`

- `cameras`：自定义摄像头（rtsp/onvif），凭据加密后存服务端。
- `metricSources`：温湿度来源，`{id, scope, metric, entity, attribute}`，`scope` 为 `home` 或房间，`metric` ∈ temperature/humidity，`attribute` 为 `state` 或实体属性键。
- `occupancy`：区域有人传感器，`{scope: [entityId]}`，域限 binary_sensor/sensor，每 scope ≤10 个，任一触发即有人。
- `battery`：电量传感器偏好（enabled/excluded/added/names/highlightEntity）。
- `children`：子设备绑定，宿主（light/cover）→ 子实体列表；子设备不在页面显示卡片，从归属中剔除。
- `sensorPanels`：房间传感器面板（独立接口 `PUT /api/admin/sensor-panels`，带 `expected`）。
- `panelNames`：充电器面板改名（独立接口 `PUT /api/admin/device-name`）。

## layout.json（布局）

`{sizes: {entityId: "1x1"|"2x1"}, order: {roomId: [entityId]}, favorites: [entityId]|null, rooms: [roomId]}`

- `sizes` 设备卡片尺寸；`order` 房间内设备顺序；`favorites` 常用设备（null=默认清单）；`rooms` 导航房间顺序（空=默认顺序）。

## 户型运行包校验

`python scripts/check-floorplan.py`（在 `hass-console/` 根目录）无凭据校验：

- `manifest.json` 的 `schemaVersion` 与必需文件（home.glb、catalogue.json、bindings.seed.json）齐全。
- 逐文件 SHA-256 与字节数匹配 manifest。
- home.glb 为自包含 GLB（无外部 uri），catalogue 模型 id 与 GLB 节点 `extras.model_id` 一一对应，seed 绑定合法，counts 与 manifest 一致。

更新户型包时整体替换派生运行包、同步模型目录与绑定、更新 manifest；不覆盖服务器 `data/floorplan.json`。
