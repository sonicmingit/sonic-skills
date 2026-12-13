#!/usr/bin/env python3
"""可移植的 DigiLedger 客户端，仅依赖 Python 标准库，凭据通过环境变量传入。"""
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
    command("get", "GET", "/assets/{id}", "查询物品及购买、出售详情", ids=("id",))
    command("create", "POST", "/assets", "新增物品", body=True)
    command("patch", "PATCH", "/assets/{id}", "局部编辑物品", ids=("id",), body=True)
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

    command("wishlist-list", "GET", "/wishlist", "查询心愿单", options=(
        ("--status", {"choices": ("未购买", "已购买")}),))
    command("wishlist-get", "GET", "/wishlist/{id}", "查询心愿详情", ids=("id",))
    command("wishlist-create", "POST", "/wishlist", "新增心愿", body=True)
    command("wishlist-patch", "PATCH", "/wishlist/{id}", "局部编辑心愿", ids=("id",), body=True)
    command("wishlist-price", "PATCH", "/wishlist/{id}/price", "记录关注价", ids=("id",), body=True)
    command("wishlist-price-history", "GET", "/wishlist/{id}/price-history", "查看关注价历史", ids=("id",))
    command("routes", "GET", "/upgrade-routes", "查询升级路线")
    command("route-graph", "GET", "/upgrade-routes/{id}/graph", "查询升级路线图", ids=("id",))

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


def call(args):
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
    elif args.command == "mtphotos-thumbnail":
        headers["Accept"] = "image/*, application/json"

    request = urllib.request.Request(base + path, data=payload, method=args.method, headers=headers)
    with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
        if args.command == "mtphotos-thumbnail" and response.headers.get_content_type() in IMAGE_TYPES:
            image = response.read(MAX_MULTIPART_BYTES + 1)
            if not image or len(image) > MAX_MULTIPART_BYTES:
                raise ValueError("缩略图为空或超过 5 MiB")
            with args.output.open("xb") as file:
                file.write(image)
            return {"file": str(args.output), "mimeType": response.headers.get_content_type()}
        envelope = json.load(response)
    if not isinstance(envelope, dict):
        raise ValueError("响应结构错误")
    if envelope.get("code") != 200:
        raise ValueError("API 错误 {}：{}".format(envelope.get("code"), envelope.get("msg", "未知错误")))
    if args.command == "mtphotos-thumbnail":
        raise ValueError("未返回缩略图")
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
    except (OSError, TimeoutError):
        print("调用失败：请检查连接、Token、JSON 字段及系统 API 文档；写请求请先查询结果再重试", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
