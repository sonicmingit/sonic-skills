# DigiLedger 对外 API v1

用于 Agent 和第三方客户端查询和维护账本、上传图片以及使用 MT Photos 图库。基地址：`https://你的系统地址/api/open/v1`。
所有请求携带 `Authorization: Bearer <Token>`；JSON 请求使用 `Content-Type: application/json`。

## 开通与安装

1. PC 系统设置 → 开放 API / Skill / MCP，生成 Token。完整 Token 只在生成时显示，数据库只保存 SHA-256 摘要；重新生成后旧 Token 立即失效。
2. 启用开放 API 并保存。查询和预览可使用默认的只读权限，新增、编辑、删除、上传和导入需要读写权限。
3. 下载 `/api/agent-resources/digiledger-skill.zip`，解压得到 `sonic-svc-digiledger` 文件夹，将它放入 Agent 已配置的技能目录。目录内应直接包含 `SKILL.md`。如果此前安装过 `digiledger`，把旧目录移出技能目录，再重新加载技能或重启 Agent。
4. 在 Agent 运行环境设置 `DIGILEDGER_API_URL` 与 `DIGILEDGER_API_TOKEN`，并安装 Python 3.9+。网络命令只需标准库。本机处理图片的 `cover-preview --file` 另需 Pillow 9.1+。

在解压后的 `sonic-svc-digiledger` 目录运行以下命令。Agent 如需继承这些环境变量，从设置变量的会话启动。

```powershell
$env:DIGILEDGER_API_URL = 'https://你的系统地址/api/open/v1'
$env:DIGILEDGER_API_TOKEN = '<在本机填入 Token>'
python scripts/digiledger.py list --keyword 相机
```

```bash
export DIGILEDGER_API_URL='https://你的系统地址/api/open/v1'
export DIGILEDGER_API_TOKEN='<在本机填入 Token>'
python3 scripts/digiledger.py list --keyword 相机
```

技能本身不携带凭据。下载文档和技能包无需 Token。

脚本的子命令支持 `--help`。写入参数通过 `--json-file` 读取 UTF-8 JSON 文件，或用 `--json-file -` 从标准输入读取。脚本成功时输出信封中的 `data`，失败时以非零状态退出。

根据照片或交易凭证入库时，使用 [商品识图与录入说明](intake.md)。用户确认拟填信息和每张图的去向后再上传和写入。

也可通过远程 MCP 连接，默认地址 `/api/open/mcp`，使用相同 Token 和读写权限，功能与本 Skill 对应。
采用基础 Streamable HTTP（JSON 响应），无需安装 Python 或 Skill。接入配置与工具清单见 [mcp.md](mcp.md)，部署后可访问 `/api/agent-resources/mcp.md`。

## 物品与字典

以下路径均相对于基地址。

| 方法 | 路径 | 权限 | 用途 |
| --- | --- | --- | --- |
| GET | `/assets/inspect` | 只读 | 按 ID 批量查重、检查主购、出售、质保、备注、规格、封面和链接 |
| GET | `/assets/{id}/image` | 只读 | 读取账本封面或交易图片 |
| GET | `/assets` | 只读 | 分页查询物品 |
| GET | `/assets/{id}` | 只读 | 物品详情，包含购买、出售、标签与成本 |
| POST | `/assets` | 读写 | 新增物品，可同时创建购买记录 |
| PATCH | `/assets/{id}` | 读写 | 局部编辑物品主档 |
| DELETE | `/assets/{id}` | 读写 | 删除物品，保留已有业务冲突限制 |
| GET | `/dict/categories/tree` | 只读 | 分类树 |
| GET | `/dict/brands` | 只读 | 品牌列表 |
| GET | `/dict/platforms` | 只读 | 购买/出售平台列表 |
| GET | `/dict/tags/tree` | 只读 | 标签树 |

### 批量核对与查重

`inspect --keyword 相机 --page-size 50` 匹配名称、品牌、型号或完整序列号，省略关键词可检查全部商品。每页 1–100 件，按 ID 升序。返回 `records` 和可选的 `nextAfterId`，用 `--after-id` 继续至无游标。每件返回 `id/name/model/status/issues`。问题提示需结合详情核实，不能直接作为修改依据。

`asset-image 42 --output cover.jpg` 读取已有封面。`asset-image 42 --kind purchase --record-id 7 --index 0 --output receipt.png` 读取该购买记录第一张图片，出售改用 `sale`。只读取已绑定的账本本地图片，使用未占用的输出路径。

### 查询

`GET /assets?keyword=相机&page=1&page_size=20`

支持 `keyword`、`status`、`category_id`、`brand_id`、`platform_id`、`tag_ids`（逗号分隔，如 `1,2`）。
`page` 默认 1，范围 1–1000000；`page_size` 默认 20，范围 1–100。默认按购买日期倒序。可用 `sort_by` 指定 `purchaseDate`、`name`、`status`、`useDays`、`avgCostPerDay`、`totalInvest`，用 `sort_order=asc|desc` 指定顺序。

成功返回 `{"code":200,"data":{"records":[],"total":0,"page":1,"pageSize":20},"msg":"OK"}`。
`records` 为摘要，查询详情取得完整字段。完整清单需按 `total` 继续分页。

### 新增

`POST /assets`，返回新物品 ID，例如 `{"code":200,"data":42,"msg":"OK"}`。

| 字段 | 类型 | 要求 |
| --- | --- | --- |
| name | string | 必填，1–200 字 |
| categoryId | integer | 必填，从分类树取得真实 ID |
| status | string | 必填：使用中、已闲置、待出售、已出售、已丢弃 |
| brandId / brand | integer / string | 可选，字典品牌 ID / 自定义品牌名称（最多 100 字） |
| model / serialNo | string | 可选，各最多 200 字 |
| predecessorAssetId | integer | 可选，正整数，关联上代物品；编辑时 null 解除关联 |
| specifications / notes | string | 可选，配置规格 / 备注 |
| purchaseDate / retiredDate | string | 可选，YYYY-MM-DD；退役日期不得早于购买日期 |
| coverImageUrl | string | 可选，最多 500 字；现有封面地址或对象存储 key |
| relatedLinks | array | 可选，最多 20 条 `{url,description}`；url 必填最多 2000 字，description 最多 200 字 |
| manualUseMonths | integer | 可选，非负 |
| tagIds | integer[] | 可选，从标签树取得真实 ID |
| purchases | array | 可选，新增时同时录入购买记录 |

购买记录：`type`、`price`、`purchaseDate` 必填。`type` 为 `PRIMARY`（主购）、`ACCESSORY`（配件）、`SERVICE`（服务）；配件/服务还需 `name`。`price` 非负；日期为 `YYYY-MM-DD`。
可选 `platformId`、`seller`（最多 200 字）、`shippingCost`（非负）、`quantity`（至少 1，默认 1）、`warrantyMonths`（非负）、`warrantyExpireDate`、`productLink`（最多 1000 字）、`attachments`（字符串数组，每项最多 500 字）、`notes`。
配件不保存独立质保信息。主购记录会决定物品的购买日期。

示例中的 `categoryId` 必须替换为系统实际 ID；价格和日期仅在用户已提供时提交：

```json
{
  "name": "索尼 A7C II",
  "categoryId": 3,
  "brand": "索尼",
  "model": "ILCE-7CM2",
  "status": "使用中",
  "specifications": "银色机身",
  "purchases": [{"type":"PRIMARY","price":12999,"purchaseDate":"2026-10-09","quantity":1}]
}
```

开放 API 支持仅创建主档。使用 Skill 办理商品入库时，先确认主购实付金额和购买日期，再与主档一起保存。

### 局部编辑

`PATCH /assets/42`，例如 `{"notes":"放在书房","serialNo":"ABC123"}`。

只提交要改的字段；允许新增表中的主档字段，但不允许 `purchases`、`id`、成本或出售记录等字段。未知字段报错。
未提交字段、标签、链接和购买记录均保留；显式 `null` 清空可空字段，`tagIds: []` 和 `relatedLinks: []` 清空相应集合；必填字段不能清空。
继承系统状态规则：将状态设为“已丢弃”会清理出售记录；此操作应由用户明确要求。
存在主购记录时购买日期以主购记录为准。编辑后 GET 详情核验。

### 删除

`DELETE /assets/42`。仅当用户明确要求删除时执行。存在出售记录或非唯一主购记录时返回 409；唯一主购记录会与物品一同删除。

## 其他账本操作

| 方法 | 路径 | Skill 脚本命令 |
| --- | --- | --- |
| GET | `/assets/predecessor-options` | `predecessor-options --category-id 3 --exclude-id 42` |
| GET | `/dashboard/summary` | `dashboard-summary` |
| GET | `/dashboard/spending` | `spending --date-from 2026-01-01 --date-to 2026-12-31` |
| POST | `/assets/{id}/purchases` | `purchase-create 42 --json-file purchase.json` |
| PATCH / DELETE | `/assets/{id}/purchases/{purchase_id}` | `purchase-patch 42 7 --json-file changes.json` / `purchase-delete 42 7` |
| POST | `/assets/{id}/sales` | `sale-create 42 --json-file sale.json` |
| PATCH / DELETE | `/assets/{id}/sales/{sale_id}` | `sale-patch 42 9 --json-file changes.json` / `sale-delete 42 9` |
| GET / POST | `/wishlist` | `wishlist-list --status 未购买` / `wishlist-create --json-file wish.json` |
| GET / PATCH | `/wishlist/{id}` | `wishlist-get 8` / `wishlist-patch 8 --json-file changes.json` |
| GET | `/wishlist/{id}/price-history` | `wishlist-price-history 8` |
| PATCH | `/wishlist/{id}/price` | `wishlist-price 8 --json-file price.json` |
| GET | `/upgrade-routes` | `routes` |
| GET | `/upgrade-routes/{id}/graph` | `route-graph 6` |

- 支出 API 支持 `date_from`、`date_to`、`category_id`、`type`、`platform_id`、`keyword`、`page`、`page_size`。总额、趋势和分类汇总覆盖全部命中记录，`records.items` 是分页明细，`records.total` 是明细总条数。
- 用物品详情取得购买、出售记录 ID。购买新增使用前文的购买字段，例如 `{"type":"ACCESSORY","name":"充电器","price":99,"purchaseDate":"2026-10-09"}`。配件已关联出售记录时，必须先处理该出售记录才能删除购买记录或更改其类型。
- 1.2 版允许给已标记出售、但仅有配件出售或完全没有成交明细的物品补录一次整机出售。有整机记录时用 PATCH 更新原记录。
- 出售新增必填 `salePrice` 和 `saleDate`，可填 `platformId`、`buyer`、`fee`、`shippingCost`、`otherCost`、`attachments`、`notes`。`saleScope` 默认 `ASSET`（整机），`ACCESSORY`（配件）时需填写同一物品的 `purchaseId`。
- 购买、出售、心愿的 PATCH 只提交需改的字段。心愿创建必填 `name`，可填 `categoryId`、`brandId`、`model`、`imageUrl`、`link`、`source`、`notes`、`priority`（1–5）、`tagIds`、`expectedPrice` 和首次 `currentPrice`。后续更新关注价使用价格接口，提交 `{"currentPrice":2999}`，可附带 ISO 8601 含时区的 `capturedAt`。

## 图片上传与 MT Photos

| 方法 | 路径 | Skill 脚本命令 |
| --- | --- | --- |
| GET | `/images/cover-search?query=相机` | `cover-search --query "索尼 A7C II 银色"` |
| GET | `/images/cover-preview` | `cover-preview --file-id 123 --subject 100,150,850,920 --output cover.jpg` |
| POST | `/images/upload` | `upload-image --file cover.png` |
| GET | `/images/mtphotos/search?query=索尼相机&mode=CLIP&page=1` | `mtphotos-search --query 索尼相机 --mode CLIP` |
| GET | `/images/mtphotos/thumbnail/{id}` | `mtphotos-thumbnail 123 --output preview.jpg` |
| POST | `/images/mtphotos/import/{id}` | `mtphotos-import 123` |

搜图返回已启用来源的候选，最多 18 张。图库用 `extra.fileId`，公开商品图用 `--url` 加图片直链。预览接口接受 `file_id` 或 `url` 其中一个，可选 `subject` 主体框。返回 JPEG 和 `X-Cover-SHA256`，长宽相等、边长最多 1024 像素。服务端支持 JPEG、PNG 等可解码格式，超过 2400 万像素或最长边超过 16000 像素时需先缩小。

本地预览示例为 `cover-preview --file original.jpg --subject 100,150,850,920 --output cover.jpg`。本地处理自动按 EXIF 旋转，不需要账本连接。预览只写新文件。确认后用 `upload-image --file cover.jpg` 保存已预览的副本。主体框与选图见 [封面选择与预览](intake.md#封面选择与预览)。

上传使用 `multipart/form-data` 的 `file` 字段，支持 PNG、JPEG、WebP、GIF。默认上限为 5 MiB。搜索和导入使用 DigiLedger 系统设置中已启用的 MT Photos 连接。查文件名等文本信息时用默认的 `KEYWORD`。按画面描述搜索时用 `CLIP`，需要图库已启用语义索引。翻页依据响应的 `page` 和 `totalPages`，文件 ID 来自 `items[].id`。

缩略图路径相对于开放 API 基地址，预览时携带 Bearer Token。`mtphotos-thumbnail` 写入指定本地路径，使用新文件名可避免覆盖冲突。导入保存选中缩略图。上传和导入都返回 `{objectKey,url}`，用 `objectKey` 填到物品创建或编辑请求的 `coverImageUrl`。返回的 `url` 供已登录的 DigiLedger 页面显示。

编辑页的「其他图片与附件」读取主购记录的 `attachments`。包装、铭牌和实物细节等图片传入该字段，交易凭证沿用对应购买或出售记录的 `attachments`。厂商官网等网页使用 `relatedLinks`。迁移已上传的图片时，可直接复用它的存储 key。

## 响应与错误

统一响应 `{code,data,msg}`。成功 `code=200`；无数据响应会省略 `data`。
鉴权失败使用 HTTP 401；开放接口关闭或只读 Token 写入使用 HTTP 403。
业务和字段校验沿用系统响应（HTTP 200，需检查 `code`）：400 参数错误，404 物品不存在，409 日期或关联记录冲突，500 内部错误。
无效 JSON 等错误应修正请求；不要只看 HTTP 状态判断成功。
写请求无幂等保证，也无自动重试。超时后先查询是否已成功，再决定是否重试，避免重复物品。

## 部署边界

本 Token 仅保护 `/api/open/**`，不会自动给现有管理页面和 `/api/settings/**` 等内部接口增加登录。
实例目前是共享账本，Token 可查询共享账本和已配置的 MT Photos 图库；读写权限可执行上述写入操作，不提供多用户隔离。
公网接入应使用 HTTPS；通过网关把现有 PC 管理页面和内部 `/api/**` 路由保留在可信网络或已有认证之后，向 Agent 开放 `/api/open/v1/**` 和 `/api/open/mcp`。下载资源 `/api/agent-resources/**` 可公开。
Agent 使用 Token 不能变更 Token 设置或启用权限；这些由 PC 系统设置管理。

机器可读文档：`/api/agent-resources/openapi.json`。本指南在 `backend/src/main/resources/agent-skill/sonic-svc-digiledger/references/api.md` 维护，同时随技能包发布。
