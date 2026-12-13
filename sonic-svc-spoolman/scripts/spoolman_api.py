#!/usr/bin/env python3
"""Spoolman 开放 API 标准库客户端：密钥只从环境取；写操作要求显式幂等键，禁止自动换键重试。"""

import argparse
import ipaddress
import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """拒绝重定向，防止 Bearer 凭据被带到服务器提供的其他地址。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("API 重定向已拒绝，请核实配置的服务地址")


def connection():
    """校验显式配置；公网必须 HTTPS，HTTP 只允许 localhost 或字面量私网 IP。"""
    base = os.environ.get("SPOOLMAN_API_BASE_URL", "").rstrip("/")
    token = os.environ.get("SPOOLMAN_API_TOKEN", "")
    if not base or not token:
        raise ValueError("请先配置 SPOOLMAN_API_BASE_URL 和 SPOOLMAN_API_TOKEN 环境变量")
    parsed = urllib.parse.urlsplit(base)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path != "/api/v1/open":
        raise ValueError("API 地址必须完整到 /api/v1/open，不能含凭据、查询或片段")
    private = parsed.hostname in ("localhost", "127.0.0.1", "::1")
    try:
        private = private or ipaddress.ip_address(parsed.hostname).is_private
    except ValueError:
        pass
    if not parsed.hostname or parsed.scheme not in ("http", "https") or (parsed.scheme == "http" and not private):
        raise ValueError("公网 API 必须使用 HTTPS；HTTP 仅允许本机或字面量私网 IP")
    if len(token) < 32 or "\r" in token or "\n" in token:
        raise ValueError("API 密钥必须至少 32 字符且不含换行")
    return base, token


def request(method, path, payload=None, key=None, content_type="application/json"):
    """调用库存和设备记录的开放白名单；非 2xx 或 success=false 均返回非零退出码。"""
    base, token = connection()
    route = urllib.parse.urlsplit(path)
    if route.scheme or route.netloc or route.fragment or not re.fullmatch(
        # consume 仅通过开放库存路由写正式台账，不放行旧站内 usage-records 接口。
        r"/(capabilities|vendors|filaments(?:/\d+(?:/review|/test-images)?)?|spools(?:/\d+(?:/consume)?|/actions)?|intake(?:/preview)?|inventory/restock|device-records/(?:printers|accessory-types|accessories|accessory|maintenance-board|maintenance-projects|maintenance-library|maintenance-records|maintenance-record|repairs|repair|printer-summary|actions))",
        route.path,
    ):
        raise ValueError("请求路径不在开放 API 白名单中")
    # 新设备接口查询只允许 GET，动作只允许 POST；不把旧站内路径加入客户端白名单。
    if route.path.startswith('/device-records/') and method != ('POST' if route.path.endswith('/actions') else 'GET'):
        raise ValueError("设备记录查询使用 GET，写入动作使用 POST")
    # 对查询中的中文和特殊字符重新编码，避免原始非ASCII参数被HTTP客户端拒绝。
    query = urllib.parse.urlencode(urllib.parse.parse_qsl(route.query, keep_blank_values=True))
    path = route.path + ("?" + query if query else "")
    if route.path in ("/intake", "/intake/preview") and method != "POST":
        raise ValueError("入库和预检仅支持 POST")
    if method != "GET" and route.path != "/intake/preview" and not key:
        raise ValueError("写操作必须提供 --key；网络重试必须沿用原键")
    if key and not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", key):
        raise ValueError("--key 必须为 8~128 位字母、数字或 ._:-")
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = content_type
    if key:
        headers["Idempotency-Key"] = key
    req = urllib.request.Request(base + path, data=payload, headers=headers, method=method)
    try:
        response = urllib.request.build_opener(NoRedirect()).open(req, timeout=60)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            # 不回显未知网关页面，避免异常响应包含代理凭据或任意指令。
            result = {"success": False, "message": "服务端未返回 JSON，请检查地址与网关", "httpStatus": response.code}
        if not isinstance(result, dict):
            result = {"success": False, "message": "服务端 JSON 响应结构错误", "httpStatus": response.code}
        if not 200 <= response.code < 300:
            result = {"success": False, "httpStatus": response.code, "message": "请核对权限、请求和实际写入状态"}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if 200 <= response.code < 300 and result.get("success") is True else 1


def upload_payload(file_path):
    """构造确定字段名的 multipart；文件在请求前做大小限制，真实格式由服务器验证。"""
    path = Path(file_path)
    if not path.is_file() or path.stat().st_size == 0 or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("图片不存在、为空或超过 10MiB")
    mime = mimetypes.guess_type(path.name)[0]
    if mime not in ("image/png", "image/jpeg"):
        raise ValueError("图片仅支持 .png/.jpg/.jpeg")
    boundary = "spoolman-" + uuid.uuid4().hex
    # 文件名采用固定 ASCII，防止引号/换行注入 multipart；同一文件不同 boundary 不影响服务端内容摘要。
    filename = "test-sample.png" if mime == "image/png" else "test-sample.jpg"
    prefix = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
              f"Content-Type: {mime}\r\n\r\n").encode("ascii")
    payload = prefix + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("ascii")
    return payload, "multipart/form-data; boundary=" + boundary


def main():
    """api 接收 UTF-8 JSON 文件；upload 接收本地图片。错误输出不包含密钥、请求头或响应原文。"""
    parser = argparse.ArgumentParser(description="Spoolman 耗材库开放 API 客户端")
    commands = parser.add_subparsers(dest="command", required=True)
    api = commands.add_parser("api", help="调用开放 API")
    api.add_argument("method", choices=["GET", "POST", "PATCH"])
    api.add_argument("path", help="例如 /spools?opened=true")
    api.add_argument("--body-file", help="UTF-8 JSON 请求体文件")
    api.add_argument("--key", help="独立操作的 UUID；重试沿用")
    upload = commands.add_parser("upload", help="上传并关联测试件图片")
    upload.add_argument("filament_id", type=int)
    upload.add_argument("file")
    upload.add_argument("--key", required=True)
    args = parser.parse_args()
    try:
        if args.command == "upload":
            if args.filament_id <= 0:
                raise ValueError("耗材 ID 必须为正整数")
            payload, content_type = upload_payload(args.file)
            return request("POST", f"/filaments/{args.filament_id}/test-images", payload, args.key, content_type)
        payload = None
        if args.body_file:
            body = json.loads(Path(args.body_file).read_text(encoding="utf-8-sig"))
            if not isinstance(body, dict):
                raise ValueError("请求体必须为 JSON 对象")
            payload = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
        if args.method != "GET" and payload is None:
            raise ValueError("POST/PATCH 必须提供 --body-file")
        if args.method == "GET" and payload is not None:
            raise ValueError("GET 不接受请求体，请使用查询参数")
        return request(args.method, args.path, payload, args.key)
    except (ValueError, OSError, urllib.error.URLError):
        # 不打印异常的网络内部地址/密钥；本地参数错误单独返回描述，网络失败保留重试说明。
        exc = sys.exc_info()[1]
        message = str(exc) if isinstance(exc, ValueError) else "连接或文件读取失败；若写请求已发出，请沿用原 --key 重试"
        print(json.dumps({"success": False, "message": message}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
