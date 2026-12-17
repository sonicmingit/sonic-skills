# 管理接口 API

控制台后端是 aiohttp，HTTPS 内网入口（默认 `https://<本机内网IP>:8130`）。写接口需要管理员会话（`POST /api/admin/login` 拿 Cookie，会话默认 30 天）。凭据不入库；登录口令由用户本机提供，Skill 不读取或保存明文密码。

## 认证

- `POST /api/admin/login`：管理员登录，成功写入会话 Cookie。
- `POST /api/admin/logout`：登出并吊销会话。
- `GET /api/admin/me`：当前用户；`POST /api/admin/setup`：首次引导改管理员账号与密码。
- 连续输错 5 次触发锁定（60s 起、逐次翻倍、最长 15 分钟）。

## 设备与可见性

- `GET /api/admin/entities`：当前发现的实体目录（供选择器、白名单、归房用）。
- `GET /api/admin/settings` / `PUT /api/admin/settings`：HA 地址、控制开关、显示、黑白名单相关设置。令牌相关字段受部署模式限制。
- `PUT /api/admin/filter`：黑白名单过滤（`mode` + `whitelist`/`blacklist`）。
- `GET /api/admin/custom` / `PUT /api/admin/custom`：房间、归属、情景、改名、摄像头、温湿度、有人、电量、子设备整份保存；保存时以当前发现结果清洗未知房间/实体。
- `PUT /api/admin/device-name`：设备改名，`{entity, name, expected}`。
- `PUT /api/admin/sensor-panels`：传感器面板，`{panels, expected}`。
- `PUT /api/layout`：布局。

## 3D 户型

- `GET /api/floorplan`：当前可见绑定（登录即可）。
- `GET /api/admin/floorplan`：完整绑定（管理员）。
- `PUT /api/admin/floorplan`：保存绑定，`{bindings, expected}`；`expected` 与当前 revision 不符返回 409（并发冲突，需重读）。
- `GET /api/floorplan/model`：home.glb（带 `?v=assetVersion`）。
- `GET /api/model-page` / `PUT /api/admin/model-page`：模型页配置；`GET /api/model-page/assets/{name}`：动态资源。

## 其他可配置入口

- `GET/PUT /api/admin/power-panel`、`GET/PUT /api/admin/health-panel`：供电面板、健康面板。
- `POST /api/admin/health-entry`：健康记录。
- `GET /api/admin/automations` / `PUT /api/admin/automations`：自动化。
- `GET /api/admin/accounts` / `POST` / `DELETE /api/admin/accounts/{id}`、`PUT /api/admin/password`：账户与改密。
- `GET /api/admin/audit`：操作记录（`?event=service_call` 只看设备操控记录）。

## 写接口约定

- 带 `expected` 的接口用于并发检测：读到旧值后再提交，409 表示被其他页面改过，重读后再写。
- 写超时先查询核实再决定是否重试，不盲重发；回读结果核对后才报告生效。
- 绑定类写入的 `entityIds` 必须来自 `GET /api/admin/entities` 的当前可见实体；绑定不改变控制权限（黑名单、只读、房间归属仍生效）。
