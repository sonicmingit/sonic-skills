#!/usr/bin/env python3
"""可移植的 DigiLedger 客户端，网络请求仅依赖 Python 标准库，本地封面处理可选用 Pillow，凭据通过环境变量传入。"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 禁止通过重定向向其他主机转发凭据或将 HTTPS 降级为 HTTP。
        return None


PAGE_ARGS = (("--page", {"type": int, "default": 1}), ("--page-size", {"type": int, "default": 20}))
FILTER_ARGS = (("--keyword", {}), ("--category-id", {"type": lambda v: positive_id(v)}))
PURCHASE_TYPES = ("PRIMARY", "ACCESSORY", "SERVICE")
MAX_MULTIPART_BYTES = 5 * 1024 * 1024
IMAGE_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")


def positive_id(value):
    number = int(value)
    if not 1 <= number <= 2**63 - 1:
        raise argparse.ArgumentTypeError("ID 必须是正整数")
    return number


def build_parser():
    parser = argparse.ArgumentParser(description="查询和维护 DigiLedger 账本")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, method, path, help_text, *, ids=(), options=(), body=False):
        sub = commands.add_parser(name, help=help_text)
        for key in ids:
            sub.add_argument(key, type=positive_id)
        for flag, kwargs in options:
            sub.add_argument(flag, **kwargs)
        if body:
            sub.add_argument("--json-file", required=True, help="UTF-8 JSON 文件，使用 - 从标准输入读取")
        sub.set_defaults(method=method, path=path, query_keys=[flag[2:].replace("-", "_") for flag, _ in options])
        return sub

    command("list", "GET", "/assets", "分页查询物品", options=FILTER_ARGS + PAGE_ARGS + (
        ("--status", {}), ("--brand-id", {"type": positive_id}), ("--platform-id", {"type": positive_id}),
        ("--tag-ids", {"help": "逗号分隔的标签 ID"}),
        ("--sort-by", {"choices": ("purchaseDate", "name", "status", "useDays", "avgCostPerDay", "totalInvest")}),
        ("--sort-order", {"choices": ("asc", "desc")}),
    ))
    command("inspect", "GET", "/assets/inspect", "查重并批量检查缺项", options=(
        ("--keyword", {}), ("--after-id", {"type": positive_id}), ("--page-size", {"type": int, "default": 50})))
    command("asset-image", "GET", "/assets/{id}/image", "查看封面、主图或交易图片", ids=("id",), options=(
        ("--kind", {"choices": ("cover", "gallery", "purchase", "sale"), "default": "cover"}),
        ("--record-id", {"type": positive_id}), ("--index", {"type": int, "default": 0}))
    ).add_argument("--output", type=Path, required=True)
    command("get", "GET", "/assets/{id}", "查询物品及购买、出售详情", ids=("id",))
    command("create", "POST", "/assets", "新增物品", body=True)
    command("patch", "PATCH", "/assets/{id}", "局部编辑物品", ids=("id",), body=True)
    command("batch-update", "PATCH", "/assets/batch", "批量修改物品状态、分类和标签", body=True)
    command("delete", "DELETE", "/assets/{id}", "删除物品", ids=("id",))
    command("dict", "GET", "/dict/{kind}", "查询分类、品牌、平台或标签").add_argument(
        "kind", choices=("categories", "brands", "platforms", "tags"))
    command("predecessor-options", "GET", "/assets/predecessor-options", "查询可关联的上代物品",
            options=FILTER_ARGS + (("--exclude-id", {"type": positive_id}),))
    command("dashboard-summary", "GET", "/dashboard/summary", "查询资产总览")
    command("spending", "GET", "/dashboard/spending", "查询支出和购买明细",
            options=FILTER_ARGS + PAGE_ARGS + (("--date-from", {}), ("--date-to", {}),
             ("--type", {"choices": PURCHASE_TYPES}), ("--platform-id", {"type": positive_id})))

    for record, suffix, label in (("purchase", "purchases", "购买"), ("sale", "sales", "出售")):
        base_path = "/assets/{id}/" + suffix
        command(record + "-create", "POST", base_path, "新增" + label + "记录", ids=("id",), body=True)
        record_id = record + "_id"
        item_path = base_path + "/{" + record_id + "}"
        command(record + "-patch", "PATCH", item_path, "局部编辑" + label + "记录", ids=("id", record_id), body=True)
        command(record + "-delete", "DELETE", item_path, "删除" + label + "记录", ids=("id", record_id))

    membership = "/memberships"
    membership_id = membership + "/{id}"
    membership_records = membership_id + "/records"
    membership_record = membership_records + "/{record_id}"
    member_filters = (("--category-id", {"type": positive_id}), ("--billing-type", {}))
    command("membership-list", "GET", membership, "分页查询数字会员",
            options=member_filters + PAGE_ARGS + (("--keyword", {}), ("--status", {}), ("--renewal-intent", {})))
    command("membership-get", "GET", membership_id, "查询会员详情与流水", ids=("id",))
    command("membership-categories", "GET", membership + "/categories", "查询会员分类")
    command("membership-expiring", "GET", membership + "/expiring", "查询即将到期及逾期的会员",
            options=(("--within-days", {"type": int}), ("--limit", {"type": int}),
                     ("--include-overdue", {"choices": ("true", "false")}),
                     ("--include-muted", {"choices": ("true", "false")})))
    command("membership-summary", "GET", membership + "/summary", "查询会员支出统计",
            options=member_filters + (("--date-from", {}), ("--date-to", {}), ("--granularity", {"choices": ("month", "year")})))
    command("membership-create", "POST", membership, "创建数字会员与可选首笔流水", body=True)
    command("membership-update", "PUT", membership_id, "局部编辑数字会员", ids=("id",), body=True)
    command("membership-intent", "PATCH", membership_id + "/intent", "修改续费意向", ids=("id",), body=True)
    command("membership-status", "PATCH", membership_id + "/status", "修改会员手动状态", ids=("id",), body=True)
    command("membership-delete", "DELETE", membership_id, "删除会员及其流水", ids=("id",))
    command("membership-record-create", "POST", membership_records, "新增会员消费流水", ids=("id",), body=True)
    record_ids = ("id", "record_id")
    command("membership-record-update", "PUT", membership_record, "局部修正会员流水", ids=record_ids, body=True)
    command("membership-record-activate", "PATCH", membership_record + "/activate", "启用待生效流水", ids=record_ids, body=True)
    command("membership-record-exhaust", "PATCH", membership_record + "/exhaust", "设置或撤销额度用完日期", ids=record_ids, body=True)
    command("membership-record-delete", "DELETE", membership_record, "删除指定会员流水", ids=record_ids)

    command("wishlist-list", "GET", "/wishlist", "查询心愿单", options=(
        ("--status", {"choices": ("未购买", "已购买")}),))
    command("wishlist-get", "GET", "/wishlist/{id}", "查询心愿详情", ids=("id",))
    command("wishlist-create", "POST", "/wishlist", "新增心愿", body=True)
    command("wishlist-patch", "PATCH", "/wishlist/{id}", "局部编辑心愿", ids=("id",), body=True)
    command("wishlist-price", "PATCH", "/wishlist/{id}/price", "记录关注价", ids=("id",), body=True)
    command("wishlist-price-history", "GET", "/wishlist/{id}/price-history", "查看关注价历史", ids=("id",))
    command("wishlist-purchase", "POST", "/wishlist/{id}/purchase", "确认心愿并转成物品。先查重并确认，仅提交一条 PRIMARY 主购。已关联时返回原物品 ID。", ids=("id",), body=True)
    command("route-link", "POST", "/upgrade-routes/{id}/links", "确认路线及两端节点后新增升级、并行或备选关系。", ids=("id",), body=True)
    command("route-relation", "PATCH", "/upgrade-routes/{id}/links/{link_id}/relation", "确认后在并行与备选间切换，保留原连线 ID。", ids=("id", "link_id"), body=True)
    command("route-predecessor", "PATCH", "/upgrade-routes/{id}/nodes/{node_id}/predecessor", "先核对路线图并确认受影响的后续节点，再改接前代。", ids=("id", "node_id"), body=True)
    command("routes", "GET", "/upgrade-routes", "查询升级路线")
    command("route-graph", "GET", "/upgrade-routes/{id}/graph", "查询升级路线图", ids=("id",))
    command("route-create", "POST", "/upgrade-routes", "新建升级路线，可用 firstNode 同时挂接首个节点。", body=True)
    command("route-update", "PUT", "/upgrade-routes/{id}", "修改升级路线基础信息。", ids=("id",), body=True)
    command("route-delete", "DELETE", "/upgrade-routes/{id}", "删除升级路线（逻辑删除节点和连线）。", ids=("id",))
    command("route-node", "POST", "/upgrade-routes/{id}/nodes", "在路线中新增节点并创建关系。", ids=("id",), body=True)
    command("route-node-update", "PUT", "/upgrade-routes/{id}/nodes/{node_id}", "更新节点信息，保留连接和位置。", ids=("id", "node_id"), body=True)
    command("route-node-delete", "DELETE", "/upgrade-routes/{id}/nodes/{node_id}", "删除节点及关联关系，可选重连唯一前后代。",
            ids=("id", "node_id"), options=(("--reconnect", {"action": "store_true", "default": None}),))
    command("route-link-delete", "DELETE", "/upgrade-routes/{id}/links/{link_id}", "删除指定升级关系并保留其余连线。", ids=("id", "link_id"))

    command("cover-search", "GET", "/images/cover-search", "用公开商品关键词查找封面候选",
            options=(("--query", {"required": True}),))
    preview = command("cover-preview", "GET", "/images/cover-preview", "生成方形预览，使用图库、公开直链或本地图片",
                      options=(("--subject", {"help": "左,上,右,下，各自相对宽高归一到 0–1000"}),))
    source = preview.add_mutually_exclusive_group(required=True)
    source.add_argument("--file-id", type=positive_id)
    source.add_argument("--url")
    source.add_argument("--file", type=Path, help="在本机处理图片，需要 Pillow")
    preview.add_argument("--output", type=Path, required=True)
    preview.set_defaults(query_keys=["subject", "file_id", "url"])
    command("mtphotos-search", "GET", "/images/mtphotos/search", "搜索 MT Photos 私有图库",
            options=(("--query", {"required": True}), ("--mode", {"choices": ("KEYWORD", "CLIP")}),
                     ("--page", {"type": int, "default": 1})))
    command("mtphotos-thumbnail", "GET", "/images/mtphotos/thumbnail/{id}", "下载候选缩略图", ids=("id",)
            ).add_argument("--output", type=Path, required=True)
    command("mtphotos-import", "POST", "/images/mtphotos/import/{id}", "保存候选缩略图到 DigiLedger", ids=("id",))
    command("upload-image", "POST", "/images/upload", "上传本地图片"
            ).add_argument("--file", type=Path, required=True)
    return parser


def read_json(file_path):
    if file_path == "-":
        body = json.load(sys.stdin)
    else:
        with open(file_path, encoding="utf-8-sig") as file:
            body = json.load(file)
    if not isinstance(body, dict) or not body:
        raise ValueError("JSON 请求必须是非空对象")
    return json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")


def multipart(file_path):
    with file_path.open("rb") as file:
        content = file.read(MAX_MULTIPART_BYTES + 1)
    if not content or len(content) > MAX_MULTIPART_BYTES:
        raise ValueError("图片大小需大于 0 且不超过 5 MiB")
    boundary = uuid.uuid4().hex
    prefix = ('--' + boundary + '\r\nContent-Disposition: form-data; name="file"; filename="image"'
              '\r\nContent-Type: application/octet-stream\r\n\r\n').encode("ascii")
    suffix = ("\r\n--" + boundary + "--\r\n").encode("ascii")
    return "multipart/form-data; boundary=" + boundary, prefix + content + suffix


def local_cover(args):
    """只读原图，在新路径保存不带 EXIF 的正方形 JPEG。"""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise ValueError("本地封面处理需要 Pillow 9.1+，可用 python -m pip install -U Pillow 安装") from None
    if not hasattr(Image, "Transform") or not hasattr(Image, "Resampling"):
        raise ValueError("本地封面处理需要 Pillow 9.1+")
    with Image.open(args.file) as source:
        if source.width * source.height > 40_000_000:
            raise ValueError("图片尺寸过大，请先缩小原图")
        image = ImageOps.exif_transpose(source).convert("RGBA")
    width, height = image.size
    if args.subject is not None:
        try:
            left, top, right, bottom = map(int, args.subject.split(","))
            if not (0 <= left < right <= 1000 and 0 <= top < bottom <= 1000):
                raise ValueError()
        except ValueError:
            raise ValueError("主体框格式为左,上,右,下，范围 0–1000 且宽高为正") from None
        center_x = (left + right) * width / 2000
        center_y = (top + bottom) * height / 2000
        side = max((right - left) * width, (bottom - top) * height) * 1.12 / 1000
    else:
        center_x, center_y, side = width / 2, height / 2, max(width, height)
    size = max(1, min(1024, round(side)))
    scale = side / size
    transform = (scale, 0, center_x - side / 2, 0, scale, center_y - side / 2)
    square = image.transform((size, size), Image.Transform.AFFINE, transform, resample=Image.Resampling.BICUBIC)
    result = Image.new("RGB", square.size, "white")
    result.paste(square, mask=square.getchannel("A"))
    with args.output.open("xb") as file:
        result.save(file, format="JPEG", quality=93)
    return {"file": str(args.output), "mimeType": "image/jpeg", "width": size, "height": size}


def call(args):
    if args.command == "cover-preview" and args.file:
        return local_cover(args)
    if args.command == "asset-image":
        if args.index < 0 or (args.kind == "cover" and args.index):
            raise ValueError("封面索引只能为 0，主图及附件索引从 0 开始")
        if args.kind in ("purchase", "sale") and not args.record_id:
            raise ValueError("交易图片需要 --record-id")
        if args.kind in ("cover", "gallery") and args.record_id:
            raise ValueError("封面和主图无需 --record-id")
    image_request = args.command in ("asset-image", "cover-preview", "mtphotos-thumbnail")
    base = os.environ.get("DIGILEDGER_API_URL", "").strip().rstrip("/")
    token = os.environ.get("DIGILEDGER_API_TOKEN", "").strip()
    parsed = urllib.parse.urlsplit(base)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment or not parsed.path.endswith("/api/open/v1")):
        raise ValueError("请设置 DIGILEDGER_API_URL 为 http(s)://你的系统地址/api/open/v1")
    if not token:
        raise ValueError("请设置 DIGILEDGER_API_TOKEN")
    values = vars(args)
    if not 1 <= values.get("page", 1) <= 1000000 or not 1 <= values.get("page_size", 20) <= 100:
        raise ValueError("page 需为 1–1000000，page-size 需为 1–100")
    path = args.path.format(**values)
    if args.command == "dict" and args.kind in ("categories", "tags"):
        path += "/tree"
    query = {key: values[key] for key in args.query_keys if values[key] is not None}
    if query:
        path += "?" + urllib.parse.urlencode(query)

    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    payload = None
    if hasattr(args, "json_file"):
        headers["Content-Type"] = "application/json"
        payload = read_json(args.json_file)
    elif args.command == "upload-image":
        headers["Content-Type"], payload = multipart(args.file)
    elif image_request:
        headers["Accept"] = "image/*, application/json"

    request = urllib.request.Request(base + path, data=payload, method=args.method, headers=headers)
    with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
        if image_request and response.headers.get_content_type() in IMAGE_TYPES:
            image = response.read(MAX_MULTIPART_BYTES + 1)
            if not image or len(image) > MAX_MULTIPART_BYTES:
                raise ValueError("图片为空或超过 5 MiB")
            if args.command == "cover-preview" and not image.startswith(b"\xff\xd8\xff"):
                raise ValueError("预览未返回 JPEG 图片")
            with args.output.open("xb") as file:
                file.write(image)
            return {"file": str(args.output), "mimeType": response.headers.get_content_type()}
        envelope = json.load(response)
    if not isinstance(envelope, dict):
        raise ValueError("响应结构错误")
    if envelope.get("code") != 200:
        raise ValueError("API 错误 {}：{}".format(envelope.get("code"), envelope.get("msg", "未知错误")))
    if image_request:
        raise ValueError("未返回图片，请核对服务版本和图片来源")
    return envelope.get("data")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args()
    try:
        print(json.dumps(call(args), ensure_ascii=False, indent=2))
        return 0
    except urllib.error.HTTPError as error:
        # 避免输出代理响应正文或请求头。
        hints = {401: "访问 Token 无效或缺失", 403: "开放 API 未启用或 Token 仅有只读权限"}
        print("HTTP {}：{}".format(error.code, hints.get(error.code, "调用失败；写请求请查询结果后再决定是否重试")), file=sys.stderr)
    except urllib.error.URLError:
        print("网络连接失败；写请求请查询结果后再决定是否重试", file=sys.stderr)
    except ValueError as error:
        secret = os.environ.get("DIGILEDGER_API_TOKEN", "").strip()
        message = str(error)
        if secret:
            message = message.replace(secret, "<Token 已隐藏>")
        print(message, file=sys.stderr)
    except FileExistsError:
        print("输出文件已存在，请指定新的 --output 路径", file=sys.stderr)
    except (OSError, TimeoutError):
        print("调用失败：请检查连接、Token、JSON 字段及系统 API 文档；写请求请先查询结果再重试", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
