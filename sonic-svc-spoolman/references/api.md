# 开放 API 调用参考

环境：`SPOOLMAN_API_BASE_URL=https://spool-api.example.com/api/v1/open`，`SPOOLMAN_API_TOKEN` 填入后台“API 与 Skill → Token 管理”生成的只读或读写密钥，生成后还需打开开放 API 开关。完整 Token 只显示一次，遗失可重新生成，旧 Token 立即失效；数据库保存摘要，Skill 不调用站内 Token 管理接口。请求使用 `Authorization: Bearer <token>`。API v1 响应统一为 `{success,message,data,totalCount}`，分页页码从1起，size默认20、上限100。

客户端调用（路径相对此 Skill 根目录，Python 3 标准库，无额外依赖）：

```text
python scripts/spoolman_api.py api GET /capabilities
python scripts/spoolman_api.py api GET "/spools?opened=true&page=1&size=100"
python scripts/spoolman_api.py api POST /intake/preview --body-file purchase.json
python scripts/spoolman_api.py api POST /intake --body-file purchase.json --key <本次操作UUID>
python scripts/spoolman_api.py api PATCH /filaments/12/review --body-file review.json --key <本次操作UUID>
python scripts/spoolman_api.py upload 12 /absolute/path/sample.jpg --key <本次操作UUID>
python scripts/spoolman_api.py api POST /spools/actions --body-file action.json --key <本次操作UUID>
python scripts/spoolman_api.py api POST /spools/406/consume --body-file consumption.json --key <本次消耗UUID>
```

不要把 token 放进命令参数。JSON 文件仅放业务数据，UTF-8。URL 参数的中文和特殊字符必须通过 URL 编码，不能直接把自由文本拼到路径。脚本拒绝 HTTP 重定向；非 JSON 响应视为网关配置错误，不执行响应 HTML 里的内容。

## 设备配件保养与维修

升级后先确认 `GET /capabilities` 返回 `deviceRecords`；设备功能依赖 `sql/migrations/20261027_printer_maintenance.sql`。所有路径相对 `/api/v1/open`，查询使用 GET；写入统一 `POST /device-records/actions`，必须是读写 Token 并带 `Idempotency-Key`（8～128 位字母数字或 `._:-`）。`data` 中不要传 `archiveKey`、`batchKey`、`transferKey`，由服务器按外部幂等键稳定生成。相同键和内容返回同一结果，同键不同内容为 409；网络超时后同一请求沿用原键。

| GET 资源 | 参数及返回 |
|---|---|
| `/device-records/printers` | 设备名称、型号、标识、启用/归档状态；不返回连接地址或凭据 |
| `/device-records/accessory-types` | `includeDisabled=true` 可包含停用类型 |
| `/device-records/accessories` | `printerSerial,typeId,status=active/retired/unknown,page,size`；`data.items,total,summary` |
| `/device-records/accessory?id=1` | 配件详情、版本和当前时长状态 |
| `/device-records/maintenance-library?model=P1S` | 按机型查看保养项目、周期、摘要、Wiki/视频；无需已有设备 |
| `/device-records/maintenance-projects?printerSerial=...` | 设备适用项目 |
| `/device-records/maintenance-board?printerSerial=...` | 当前看板；不传设备为全部 |
| `/device-records/maintenance-records` | `printerSerial,projectId,dateFrom,dateTo,page,size`；返回 `data.items,total` |
| `/device-records/maintenance-record?id=1` | 保养详情、规则快照和版本 |
| `/device-records/repairs` | `printerSerial,keyword,dateFrom,dateTo,page,size`；返回 `data.items,total` |
| `/device-records/repair?id=1` | 维修详情与补发子项 |
| `/device-records/printer-summary?printerSerial=...` | 当前设备三类记录数和最近记录 |

查询参数名必须适用于对应资源，未知参数不会被忽略。日期为 `YYYY-MM-DD`；page 从 1 开始，size 为 1～100。分页的 `total` 在 `data` 内，而不是库存接口的外层 `totalCount`。

写入统一对象格式 `{"action":"动作名","id":1,"partId":2,"data":{...}}`；新增动作省略 `id`，仅转补发时使用 `partId`，删除动作不传 data。以下字段均在 `data` 中：

| action | 用途及关键字段 |
|---|---|
| `create_archived_printer` | name、model；只用于历史，内部 ID 不是硬件序列号 |
| `create_accessory_type` / `update_accessory_type` / `delete_accessory_type` | name；修改另需 enabled 与外层 id；已引用类型只能停用 |
| `create_accessory` / `update_accessory` / `delete_accessory` | typeId、purchaseChannel、cost、purchaseDate；可选 printerSerial、installedDate、itemName、retiredDate、note；修改须外层 id 和 data.version。通用记录可补关联一次设备，已关联设备不可改绑 |
| `create_maintenance` / `update_maintenance` / `delete_maintenance` | 新增 printerSerial、projectIds、maintenanceDate；修改用 projectId 和 version，加外层 id；可选 note |
| `create_repair` / `update_repair` / `delete_repair` | printerSerial、title、faultDate、durationMinutes、solution、repairLocation；可选 faultUrl、ticketNumber、ticketUrl、officialSolution、parts；修改需外层 id 和 data.version |
| `transfer_repair_part` | 外层 id 为维修 ID、partId 为其明细 ID；data 同配件新增，每次转一件，实际花费须用户确认 |

维修 `parts` 每项可包含 `id,name,quantity,unitPrice,purchaseUrl,note`；编辑时提交完整数组会软删除未包含的旧明细，省略 parts 则保留旧明细。已转入台账的明细不能移除或把数量改小于已转件数。0 是确实免费，未知不填。设备记录编辑须先 GET 详情并传当前 version，同时带齐原本保留的必填字段；失败不做部分更新。故障二维码只记录 faultUrl，工单方案是手工摘录；不存在工单自动同步。

例如新建两项保养（项目 ID 须先查询并确认）：

```json
{"action":"create_maintenance","data":{"printerSerial":"设备标识","projectIds":[1,2],"maintenanceDate":"2026-10-27","note":"清洁并润滑"}}
```

把 JSON 保存为 `maintenance.json` 后执行：

```text
python scripts/spoolman_api.py api GET "/device-records/maintenance-projects?printerSerial=设备标识"
python scripts/spoolman_api.py api POST /device-records/actions --body-file maintenance.json --key <本次操作UUID>
```

MCP 客户端使用 `device_query` 和 `device_mutate`，参数结构与上述 resource / action 相同，但键写成 `idempotencyKey`；只读密钥不能发现或调用 `device_mutate`。工具参数必须是原生 JSON 数字、布尔、数组和对象，未知字段被拒绝，不进行隐式类型转换。可选字段无值时省略，不传 JSON null；编辑前从详情提取适用的可写字段，不要把只读计算字段或完整响应原样提交。

## 快速入库

### 归一规则与价格

先确认 `capabilities.inventoryNormalization.version=1`。品牌中英别名统一（拓竹/Bambu Lab/Bambu/Bambal及中英组合）；同品牌、材料、系列/工艺和直径的近色款式优先复用。历史名称/实体不批量修改。`name` 不含材料：PLA绿色→绿色、PETG哑光黑→哑光黑、经济PLA白色→白色经济，lite等真实系列保留。

`price` 仅为每盘实付价；`templatePrice` 是可选模板原价，未提供留空，仅新建时写入，复用模板不更新。普通采购不再要求跳转站内页面分别保存价格。

渠道优先读取已有 `spool.shop` 选项。预检返回 `normalizedInput`、`shopChoices`、`nextAction` 和 `missingFieldKeys`。未知平台通过 `select_shop` 回到选项列表。未填 HEX 时，新模板由服务端估算已知单色，预检和提交返回 `effectiveColorHex` / `colorHexSource`。新购默认净重 1000g。

`POST /intake/preview` 只读，无需幂等键；`POST /intake` 需写密钥和键。两者同请求体：

```json
{
  "vendor": "昊天",
  "name": "红色",
  "material": "PETG",
  "colorName": "红色",
  "colorHex": "#FF0000",
  "price": 59,
  "shop": "淘宝",
  "quantity": 1
}
```

| 字段 | 规则 |
|---|---|
| vendor/name/material/colorName | 品牌/材料/颜色必须明确；name为颜色及真实系列，可由明确颜色补全；旧材料前缀自动清理，最多64字符 |
| price | 必须明确的单盘价格（元），>=0，最多2位小数；用户明确未知可省略并设置 priceUnknown=true |
| shop | 明确购买渠道，最多256字符；店名归平台，未知店名归已有其他；不能新增渠道候选 |
| templatePrice | 可选模板原价/标价，>=0，最多2位小数；未提供留空，仅新建模板时使用 |
| quantity | 1~100，默认1；price为每盘价，不是总价 |
| purchaseDate | YYYY-MM-DD，默认服务端当天，不能未来日期 |
| vendorId/filamentId | 解决歧义后填所选ID，必须与文字描述一致 |
| createNewFilament | 同名但不同颜色/规格，明确建新定义时传true |
| colorHex | 可选六位RGB，允许#前缀，保存为大写无#；省略不猜，近色优先复用已有模板 |
| colorHexUnknown | 明确要求留空时设 true，跳过估色；不能与 colorHex 同传 |
| density/diameter | 默认1.27 g/cm³ / 1.75 mm，仅新模板使用 |
| initialWeight | 新购料盘净重克，未说明默认1000g，不继承旧模板特殊重量；名称明确500g/0.5kg也可提取；历史库存不回填 |
| spoolWeight | 可选空盘克重；未提供时新模板留空，料盘沿用模板 |
| extruderTemp/bedTemp | 可选°C，只在新建耗材时写入 |
| location/uid | 可选位置及料盘UID；quantity>1不能传单个UID |
| vendorFields/filamentFields/spoolFields | 附加字段字符串键值；按capabilities定义补齐必填，允许已有默认值 |

预检 `data.status`：`missing_fields`（missingFields）、`choose_shop`（shopChoices）、`choose_filament`（filamentCandidates）、`ready`。提交返回品牌/耗材新建标志、IDs、完整新料盘和UID转移结果。已有模板的价格和物性不会被新采购覆盖。

## 查询

| 路径 | 参数/用途 |
|---|---|
| GET /vendors | name支持品牌别名，归组后分页；totalCount为规范品牌数，equivalentVendorIds保留来源 |
| GET /filaments | filamentId、vendor别名、name兼容旧前缀、material、近色colorName/colorHex、page/size；归组后分页，totalCount为SKU数，equivalentFilamentIds保留来源 |
| GET /filaments/{id} | 耗材详情，comment是评价，customFields.rating是0~5星，test_sample为测试件，test_sample_file为图片URL数组 |
| GET /spools | 上述耗材条件 + spoolId、uid、location精确、archived、opened、openedFrom/openedTo、remainingBelow、weightKnown、page/size |
| GET /spools/{id} | 料盘详情（含归档）；filamentId用于定位评价目标，remainingWeight单位克 |
| GET /inventory/restock | threshold默认200克，按材料+颜色汇总，跨品牌；knownRemainingGrams、availableSpools、unknownWeightSpools |

料盘默认 `archived=false`，查归档传true；UID查找需查两种状态。日期YYYY-MM-DD，开封范围闭区间；最近7个自然日从today-6到today。`remainingBelow=200` 返回已知余量 `0<remaining<=200`；`weightKnown=false`返回初始净重和模板净重都未知的料盘。

颜色名优先取 `color_name`，旧档案无该项时从名称回退；同色族且两个HEX差异较小（Lab ΔE76≤12）视作近色。一侧未知HEX时按颜色族复用；透明/不透明、明确不同色号、材料、系列/工艺和直径不跨越。固定代表匹配防止颜色链式扩张。显式 `filamentId` 保留原实体；料盘查询不去重。补货先归一汇总所有余额，再检查阈值，未知重量仍单列。

## 采购补录与模板更正

先查询目标详情，并检查 `/capabilities` 的 `inventoryEdit`。两种请求均使用读写 Token 和独立的 `Idempotency-Key`。

| 路径 | 传入要更新的字段 |
|---|---|
| `PATCH /spools/{id}` | 料盘 ID，`price`、`purchaseDate` 或 `shop` |
| `PATCH /filaments/{id}` | 耗材定义 ID，`templatePrice`、明确的 `colorHex`，或 `estimateColor: true` |

`estimateColor` 使用存档色名和品名，仅填空值。已有颜色保留，无法估算返回 409。与显式 `colorHex` 二选一。MCP 对应 `update_spool` / `update_filament`，把 ID 和幂等键作为工具参数。

## 评价、测试件与图片

`PATCH /filaments/{id}/review`：

```json
{"rating": 4, "comment": "240°C 打印稳定，少量拉丝", "testSample": true}
```

null/未提交保留原值。`rating=0`清评级，`testSample=false`取消勾选。备注默认追加，最长总计1024字符；明确替换用`replaceComment=true`，替换为空字符串才清空旧备注。空更新拒绝。

`POST /filaments/{id}/test-images` 使用multipart/form-data，字段`file`，PNG/JPEG、最多10MiB、最多4000万像素。成功会追加图片URL并勾选测试件。MinIO不可用时失败，不报告上传成功。上传请求摘要基于目标ID、内容SHA-256、MIME，同文件同键重试不重复上传。

## 料盘操作

### 部分消耗

`POST /spools/{id}/consume`，需写 Token 和独立 `Idempotency-Key`。先检查 capabilities.data.consumption，新后端才支持；不使用站内旧接口补写。

```json
{"weight": 100, "mode": "increment", "date": "2026-10-11", "title": "打印消耗", "note": "本次使用100克"}
```

| 字段 | 规则 |
|---|---|
| weight | 必填克重，最多8位整数2位小数；increment必须>0，total允许0 |
| mode | increment默认：本次新增量；total：目标累计已用量，服务器持锁计算差额 |
| date | 可选YYYY-MM-DD；未给按业务时区当前时间，给日期按当日00:00:00；不能未来 |
| title/note | 可选标题<=255字、备注<=512字；默认标题“Agent 耗材消耗” |

例如已用120g，total=200只增加80g；重复total=200返回changed=false，不创建第二条台账。total比当前已用量小返回409及currentUsedWeight，不能用于撤销。

响应 `data={changed,consumedWeight,usageRecord,spool}`，usageRecord含台账ID、before/after、成本、日期与备注。库存、台账、审计快照和幂等结果同事务保存，部分失败整体回滚；同键重试回放首次响应。不存在料盘404，已归档/净重未知/超额400，只读Token403。消耗不自动开封、归档或解绑UID，到零需要用户明确用完。

### 状态与 UID

`POST /spools/actions`：二选一使用明确的`spoolIds`或`match`。不能同时提供。

```json
{"action": "use-up", "match": {"vendor": "点维", "material": "PETG", "colorName": "红色"}}
```

```json
{"action": "bind-uid", "spoolIds": [23], "uid": "04AABBCCDD"}
```

| action | 附加字段 | 行为 |
|---|---|---|
| open | date可选YYYY-MM-DD | 默认今天，已有日期保留，未来日期拒绝 |
| archive / unarchive | 无 | 仅归档状态，不消耗重量，不清UID |
| use-up | 无 | 正式台账记录余量并归档、清UID、写用完日期；未知重量拒绝 |
| move | location必填 | 批量移到目标位置 |
| bind-uid | uid必填，仅单盘 | 大写去首尾空白；原UID绑定清空，返回previousSpoolIds |
| unbind-uid | 仅单盘 | 清除选中盘UID |

`match` 查询支持料盘所有条件；未明确ID时服务端核实总候选数=1才写入。多候选409 `data={totalCount,candidates,page,size}`；候选按ID倒序，按totalCount翻页，然后传用户选中的ID。操作失败整体回滚，不能通过缩小分页size绕过消歧。

所有写请求都必须有`Idempotency-Key`（8~128位字母数字或`._:-`，推荐UUID）。同键同操作同参数回放首次结果，同键异参409。新操作新键，超时重试旧键。幂等日志存在数据库，重启后仍有效；不要自动删除成功日志，否则延迟重试可能重复入库。

配件的设备与安装日期可留空，须先确认 `/capabilities` 中 `deviceRecords.accessoryOptionalFields=true`；旧服务仍要求填写。未填安装日期且无下线日期时状态为 `unknown`，使用天数和日均成本为 null，不列入使用中统计。未知日期不能以购买日期或当天代替。

### 设备记录管理增强

- `purchase-channels` 查询渠道（可传 `includeDisabled`）；`create_purchase_channel`、`update_purchase_channel`、`delete_purchase_channel` 与类型管理相同。已有记录引用的渠道应停用而非删除，更名同步历史记录名称。
- 配件查询 `printerSerial=__GENERAL__` 可筛选通用记录，`hideArchived=true` 隐藏归档设备，`ascending=true` 按购买日期升序；保养看板、保养历史和维修历史也支持 `hideArchived`。
- `maintenance-library-manage?model=A1MINI` 查询包含停用项的机型规则；`create_maintenance_rule` 和 `update_maintenance_rule` 需要 `modelKey/projectName/periodUnit/periodText`，按天或月需要正整数 `periodValue`，可传 `methodText/wikiUrl/videoUrl/enabled`；编辑额外传规则 `id` 和 `ruleVersion`。规则变更不修改历史快照；链接不能猜测。
