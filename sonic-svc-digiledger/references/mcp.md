# DigiLedger 远程 MCP

MCP 与 DigiLedger Skill 共用账本、统计和图库服务。
传输采用 [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)：
无状态、单个 JSON-RPC 请求通过 HTTP POST 发送，返回 `application/json`。
无需安装 Python、Skill 或本地桥接进程。不提供旧版 HTTP+SSE 长连接。

## 配置连接

1. 在 PC 系统设置 → 开放 API / Skill / MCP 生成 Token，选择只读或读写权限，启用开放 API / MCP 并保存。
2. MCP 默认地址为 `https://你的系统地址/api/open/mcp`。可自定义域名、IP、端口和反向代理地址；自定义外部路径须由网关转发至 `/api/open/mcp`。
3. 在 MCP 客户端选择 HTTP / Streamable HTTP，填写地址，并配置 `Authorization: Bearer <Token>` 请求头。使用与 Skill 完全相同的 Token。

通用客户端配置示例（具体字段名称以客户端要求为准）：

```json
{
  "mcpServers": {
    "digiledger": {
      "type": "http",
      "url": "https://你的系统地址/api/open/mcp",
      "headers": {
        "Authorization": "Bearer <你的 Token>"
      }
    }
  }
}
```

两套 PC 设置页均可修改地址和复制配置。地址仅保存在当前浏览器，Token 不会写入浏览器持久存储。
重新生成 Token 会立即使 Skill 和 MCP 的旧 Token 失效；关闭开放 API 会同时停止两种访问。
本服务使用手动配置的 Bearer Token，不提供 OAuth 登录流程，客户端需要支持自定义认证头。

## 工具

| 用途 | 查询工具 | 写入工具 |
| --- | --- | --- |
| 物品和字典 | `inspect_assets`、`list_assets`、`get_asset`、`list_predecessor_options`、`list_categories`、`list_brands`、`list_platforms`、`list_tags` | `create_asset`、`update_asset`、`delete_asset` |
| 购买与出售 | 用 `get_asset` 查明细和记录 ID | `create_purchase`、`update_purchase`、`delete_purchase`、`create_sale`、`update_sale`、`delete_sale` |
| 心愿与关注价 | `list_wishlist`、`get_wishlist_item`、`get_wishlist_price_history` | `create_wishlist_item`、`update_wishlist_item`、`record_wishlist_price`、`purchase_wishlist_item` |
| 统计与升级路线 | `get_dashboard_summary`、`get_spending`、`list_upgrade_routes`、`get_upgrade_route_graph` | `create_upgrade_route`、`update_upgrade_route`、`delete_upgrade_route`、`add_upgrade_node`、`update_upgrade_node`、`delete_upgrade_node`、`add_upgrade_link`、`change_upgrade_relation`、`change_upgrade_predecessor`、`delete_upgrade_link` |
| 图片 | `get_asset_image`、`search_cover_images`、`preview_cover`、`search_mtphotos`、`get_mtphotos_thumbnail` | `save_cover`、`upload_image`、`import_mtphotos_image` |

当前版本的只读模式提供 25 个工具，读写模式提供 62 个工具。服务器逐次检查写权限。权限或后端版本变更后刷新客户端工具列表。
以当前连接的 `tools/list` 为准。工具参数见其 JSON Schema，业务字段见 [API 指南](api.md)。
成功结果通常在 `content` 中返回 JSON 文本，`get_mtphotos_thumbnail` 和 `get_asset_image` 返回 MCP 图片。`preview_cover` 返回 JPEG 方图及 `sha256=…` 文本。失败时 `isError: true`。
新增物品、购买记录和心愿返回 `{"id":42}`。新增和编辑出售返回出售明细。图片上传或导入返回 `objectKey` 和 `url`。

常用调用参数示例：

| 工具 | arguments |
| --- | --- |
| `inspect_assets` | `{"keyword":"相机","page_size":50}`，继续查询时用返回的 `nextAfterId` 填 `after_id` |
| `get_asset_image` | `{"id":42}` 查看封面，`{"id":42,"kind":"purchase","record_id":7,"index":0}` 查看首张购买凭证，出售用 `sale` |
| `search_cover_images` | `{"query":"索尼 A7C II 银色 机身"}`，只使用公开关键词 |
| `preview_cover` | `{"file_id":123,"subject":"100,150,850,920"}` 或 `{"url":"https://example.org/camera.jpg"}` |
| `save_cover` | 确认后沿用预览参数，另传 `sha256` 的 64 位十六进制值。返回 `objectKey` 后再绑定物品 |
| `list_assets` | `{"keyword":"相机","sort_by":"totalInvest","sort_order":"desc","page_size":20}` |
| `update_purchase` | `{"id":42,"purchase_id":7,"patch":{"notes":"已补录订单号"}}` |
| `record_wishlist_price` | `{"id":8,"price":{"currentPrice":2999}}` |
| `search_mtphotos` | `{"query":"索尼 A7C II","mode":"CLIP","page":1}` |
| `get_mtphotos_thumbnail` 或 `import_mtphotos_image` | `{"id":123}`（搜索结果中的照片 ID） |
| `upload_image` | `{"content_base64":"<文件的 Base64 内容>"}`，最多 4 MiB，格式为 PNG、JPEG、WebP 或 GIF |
| `update_asset` | `{"id":42,"patch":{"coverImageUrl":"<objectKey>","specItems":[{"label":"机身颜色","value":"银色"}],"notes":"- 实付 `¥2,209.15`"}}` |

写请求超时后，先查询实际状态再决定是否重试。MT Photos 搜索和导入使用系统设置中已启用的图库。查到的照片 ID 用于预览或导入选中缩略图。仅上传时返回 `objectKey`，设封面才再次调用物品编辑工具。

## 协议与部署

- 支持 `initialize`、`notifications/initialized`、`ping`、`tools/list`、`tools/call`。
- 支持协议版本 `2025-03-26`、`2025-06-18`、`2025-11-25`；客户端初始化协商版本后，通过 `MCP-Protocol-Version` 请求头发送该版本。
- POST 请求使用 `Content-Type: application/json`、`Accept: application/json, text/event-stream`；每次请求携带 Bearer Token。
- 通知返回 HTTP 202 空响应；请求返回 JSON-RPC 响应。解析或请求格式错误返回 HTTP 400；未知方法和工具返回 JSON-RPC 错误。
- 不创建会话，不要求 `MCP-Session-Id`。GET、DELETE 返回 HTTP 405，无需 SSE 通道或断线重放；不支持 JSON-RPC 批量请求。
- 缺失或错误 Token 返回 HTTP 401；接口关闭返回 HTTP 403。所有 MCP 响应禁止缓存。
- 浏览器跨域来源使用现有 `DL_CORS_ALLOWED_ORIGIN_PATTERNS` 配置，非法 Origin 返回 HTTP 403；无 Origin 的远程客户端可直接携带 Token 访问。

公网建议使用 HTTPS。网关需允许 `/api/open/mcp` 的 POST / OPTIONS 及 Authorization、MCP-Protocol-Version、Content-Type 请求头。
继续将管理页面和内部 `/api/settings/**` 等接口放在可信网络或已有网关认证之后；本 Token 只保护 `/api/open/**`。
自定义 MCP 地址不会修改服务监听端口或路由；通过反向代理映射公网地址即可。当前实例为共享账本。

本指南可通过 `/api/agent-resources/mcp.md` 获取，也包含在 Skill 下载包的 `references/mcp.md` 中。

## 心愿购买与升级路线图

Agent API 1.4 新增以下读写工具。示例 ID、金额和日期须替换为核实值。先按 [业务规则](api.md#心愿和路线规则) 检查并取得确认。新建路线可一次挂接首节点；其余编辑范围为已有节点之间的关系。

| 工具 | arguments |
|---|---|
| `purchase_wishlist_item` | `{"id":8,"asset":{"name":"相机","categoryId":3,"status":"使用中","purchases":[{"type":"PRIMARY","price":100,"purchaseDate":"2026-10-09"}]}}` |
| `create_upgrade_route` | `{"route":{"name":"相机升级线","routeType":"ACTUAL","firstNode":{"nodeType":"ASSET","assetId":3}}}` |
| `update_upgrade_route` | `{"id":1,"route":{"name":"相机升级线","annualBudget":50000,"status":"ACTIVE"}}` |
| `delete_upgrade_route` | `{"id":1}` |
| `add_upgrade_node` | `{"id":1,"node":{"nodeType":"ASSET","assetId":5,"anchorNodeId":3,"position":"AFTER"}}` |
| `update_upgrade_node` | `{"id":1,"node_id":5,"node":{"nodeType":"ASSET","assetId":5,"label":"主力机"}}` |
| `delete_upgrade_node` | `{"id":1,"node_id":5,"reconnect":false}` |
| `add_upgrade_link` | `{"id":1,"link":{"fromNodeId":3,"toNodeId":5,"relationType":"PARALLEL"}}` |
| `change_upgrade_relation` | `{"id":1,"link_id":9,"patch":{"relationType":"ALTERNATIVE"}}` |
| `change_upgrade_predecessor` | `{"id":1,"node_id":5,"patch":{"predecessorNodeId":3,"insert":false,"predecessorLinkId":7}}` |
| `delete_upgrade_link` | `{"id":1,"link_id":9}` |

## 数字会员与物品批量操作

Agent API 1.5 支持以下调用。示例 ID、金额及日期需替换为核实值。完整流程见 [数字会员](api.md#数字会员) 与 [物品批量修改及多主图](api.md#批量修改与主图)。

| 工具 | 参数示例 |
| --- | --- |
| `batch_update_assets` | `{"assetIds":[12,15],"addTagIds":[7],"removeTagIds":[9]}` |
| `update_asset` | `{"id":12,"patch":{"imageUrls":["uploads/front.jpg","uploads/side.jpg"],"coverImageUrl":"uploads/front.jpg"}}` |
| `get_asset_image` | `{"id":12,"kind":"gallery","index":1}` |
| `list_memberships` | `{"keyword":"会员名","billing_type":"RECURRING","page":1,"page_size":20}` |
| `get_membership`、`list_membership_categories` | 会员详情传 `{"id":4}`，分类列表传 `{}` |
| `list_expiring_memberships` | `{"within_days":30,"include_overdue":true}` |
| `get_membership_summary` | `{"date_from":"2026-01-01","date_to":"2026-12-31","granularity":"month"}` |
| `create_membership` | `{"name":"会员名","billingType":"RECURRING","billingCycle":"MONTHLY","clientRequestId":"单次操作唯一标识"}` |
| `update_membership` | `{"id":4,"patch":{"currentExpireDate":"2027-01-23"}}` |
| `set_membership_renewal_intent` | `{"id":4,"intent":{"renewalIntent":"PLANNED"}}` |
| `set_membership_status` | `{"id":4,"status":{"status":"STOPPED"}}` |
| `create_membership_record` | `{"id":4,"record":{"recordType":"RENEWAL","purchaseDate":"2026-12-23","originalAmount":25,"currency":"CNY","isEnabled":false,"clientRequestId":"本次续费唯一标识"}}` |
| `update_membership_record` | `{"id":4,"record_id":11,"patch":{"notes":"已核对订单"}}` |
| `activate_membership_record` | `{"id":4,"record_id":11,"activation":{"activatedDate":"2026-12-23"}}` |
| `exhaust_membership_record` | `{"id":5,"record_id":12,"patch":{"exhaustedDate":"2026-12-23"}}` |
| `delete_membership`、`delete_membership_record` | 按用户明确要求删除，分别传 `{"id":4}` 或 `{"id":4,"record_id":11}` |
