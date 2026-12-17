# 实体与字段

控制台的“实体”分三层，本文件说明每层的来源、字段、域规则和相互关系。以 `hass-console/server/home_console_server/` 源码为准，这里只做可操作归纳。

## 1. 设备实体（HA 实体）

控制台只订阅 `reviewed-devices.json` 清单里的实体，不读取 HA 注册表做全量发现。实体按域决定能力。

### 收录域

- 控制域（生成设备卡、可控制）：`light`、`climate`、`media_player`、`fan`、`cover`、`vacuum`、`switch`、`input_boolean`。
- 场景域（只做“情景模式”按钮，不生成设备卡、不参与黑白名单）：`scene`、`script`、`button`、`input_button`、`automation`。
- 传感器：`sensor` 且 `device_class` ∈ temperature / humidity / battery，或人在类 sensor（对象 id 含 occupancy/presence/mmwave/_pir，或名称含“人在/存在/占用/人体/无人”）。
- 二元传感器：`binary_sensor` 且 `device_class` ∈ door / window / opening / garage_door / motion / occupancy / presence / moisture / smoke / gas / carbon_monoxide，或设备名含“人”、实体名带人在类关键词。
- 人员：`person`。
- 农历传感器：`sensor` 且名称含“农历”或对象 id 含 lunar/nongli，显示在首页副标题。

### reviewed-devices.json 字段（schema_version 必须为 1）

```json
{
  "schema_version": 1,
  "entities": [{"id": "light.example", "name": "客厅灯", "device_class": "", "unit": "", "native": false}],
  "rooms": [{"id": "living", "name": "客厅"}],
  "groups": [],
  "summary": {},
  "configured_on": "",
  "control_ids": [],
  "powerDevices": [],
  "comfortDevices": [],
  "chargers": [],
  "laptop": null,
  "healthEntry": null,
  "information": null
}
```

- `entities`：非空，每个 `id` 唯一；`name` 必填；`device_class`/`unit` 可选；`native` 可选。
- `rooms`：清单内 `id` 供 laptop/chargers/information 引用房间用，与控制台手动房间（custom.json 的 rooms）是两套，不要混写。
- `control_ids`：信息源等只读源会排除这些控制实体。
- `powerDevices`：插座/排插卡片，`{id,name,kind(socket|strip),anchor,channels:[{entity,name}],master?,power:{entity,unit}?}`；`anchor` 必须是 switch 实体且在 channels/master 内；socket 必须有 master 且无 channels。
- `comfortDevices`：舒适设备，`kind` ∈ climate/fan/bath；climate/fan 的 `anchor` 前缀对应 climate./fan.，可选 `power`/`battery`（sensor，单位 W/kW/mW 或 %）；bath（浴霸）`anchor` 是 switch，`channels` 1–4 个（light./switch.），必填 `heatLevel`（select.）与 `stop`（button.）。
- `chargers`：充电器，4 个端口固定 `label` 顺序 C1/C2/C3/A，每端口 `power/voltage/current/protocol`（sensor）、`active`（binary_sensor）、`switch`（switch），可选 `total`（sensor）与 `connection`（binary_sensor）；`room` 必须是清单 `rooms` 里的 id，`color` ∈ amber/teal。
- `laptop`：`{version:1, room, sources:{state,battery,charging,temperature}（sensor）, actions:{wake,shutdown,sleep}（button）}`。
- `information`：只读信息源，`{version:1, systemRoom, vehiclesRoom, bindings:{role:{entity,unit}}}`；role 只能是预定义集合（ha.cpu、btc.cny、tesla.*、ninebot.* 等），entity 域限 sensor/binary_sensor/weather/lock 且不在 control_ids。
- `healthEntry`：健康入口，`{workflow, member, metric, source}`，当前 workflow 固定 `uric_acid_ha`、source 固定 `sensor.uric_acid_latest`。

## 2. 3D 户型实体（模型 ↔ 实体绑定）

### catalogue.json（模型目录）

```json
{"schemaVersion": 1, "models": [
  {"id": "desk_lamp", "title": "台灯", "room": "书房", "kind": "light",
   "dimensions": [0.552, 0.161, 0.41], "dimensionSource": "...", "positionSource": "...",
   "motionChannels": [{"id": "channel_id", "label": "标签", "controllable": true}]}
]}
```

- `id`：模型标识，`[A-Za-z0-9_.-]{1,128}`，全局唯一；必须与 GLB 节点 `extras.model_id` 对应。
- `kind`：房间入口为 `room`；灯具等有 `light`/`floor_lamp`/`fan_light`/`strip`/`spot`/`wall_ac` 等；家具为 `inherited_phase2`。`kind` 决定点按/长按行为。
- `room_*`（如 `room_living`、`room_study`）是房间入口模型，提供补充控制，不被当作灯位。
- 最多 500 个模型；`title` ≤100、`room` ≤80、`kind` ≤60 字符。

### bindings.seed.json / data/floorplan.json（绑定）

```json
{"schemaVersion": 1, "bindings": [
  {"modelId": "desk_lamp", "entityIds": ["light.example"], "quickToggle": "light.example", "enabled": true, "note": "..."}
]}
```

- 最多 300 条；每个 `modelId` 只能出现一次。
- `entityIds`：1–8 个，不重复，域限 `light|switch|input_boolean|climate|fan|cover|media_player|vacuum`。
- `quickToggle`：可选，必须是该行 `entityIds` 里的 light 实体；其他设备置 `null`。
- `enabled`：布尔；`note` ≤160 字。
- 后端校验：绑定实体必须已在控制台当前可见设备中（先配置设备与房间归属，再做绑定）；`quickToggle` 只接受已绑定的 light。

## 3. 房间实体

### custom.json 的房间与归属

```json
{
  "rooms": [{"id": "living", "name": "客厅", "icon": "sofa"}],
  "assignments": {"light.example": "living"},
  "scenes": [{"id": "s1", "name": "", "entity": "script.evening", "scope": "living", "icon": ""}],
  "entities": {"light.example": {"name": "客厅主灯", "icon": ""}}
}
```

- `rooms`：手动维护，最多 50 个；`id` 匹配 `[A-Za-z0-9_-]{1,48}` 且不能是 `home`；`name` 1–12 字；`icon` 空或用图标表短键。
- `assignments`：实体 id → 房间 id；实体必须已发现、房间必须存在；未归房实体不在页面显示。
- `scenes`：情景按钮，`entity` 域限 scene/script/button/input_button/automation，`scope` 为 `home` 或某房间。
- `entities`：设备显示改名/换图标，`name` ≤24 字。

### catalogue.json 的 room_* 入口

13 个 `room_*` 模型（`kind: "room"`）对应住宅各空间：主卧/书房/衣帽间/次卧/次卧阳台/卫生间/过道/客餐厅/玄关/厨房/客厅阳台/端部设备空间×2。它们只作为 3D 户型中的房间入口，靠 floorplan 绑定补充无独立模型的灯具、窗帘等；不产生额外模拟照明。

## 三层关系

1. 设备实体先登记（reviewed-devices.json）→ 通过 settings 白名单可见 → 通过 custom.assignments 归房。
2. 3D 户型绑定只能引用“当前可见”的设备实体；绑定不扩大控制权限。
3. 房间（custom.rooms）是设备归房与情景/温湿度/有人/子设备的 scope；room_* 户型入口与它独立，只是 3D 点控入口。
