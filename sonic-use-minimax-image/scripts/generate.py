#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""MiniMax Image Generation (T2I/I2I)

Defaults:
- secrets: ~/openclaw/secrets.yaml
  - models.minimax.base_url e.g. https://api.minimaxi.com/v1
  - models.minimax.api_key

Note: This skill follows 方案B: base_url includes /v1 and we call {base_url}/image_generation.

Writes the first returned image to --out.
"""

import argparse
import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

import requests
import yaml


def load_secrets() -> Dict[str, Any]:
    p = Path(os.getenv("SONIC_SECRETS_FILE", Path.home() / "openclaw" / "secrets.yaml")).expanduser()
    if not p.exists():
        return {}
    with p.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def infer_ext_from_out(out_path: str, default_ext: str) -> str:
    ext = Path(out_path).suffix.lower().lstrip(".")
    if ext:
        return ext
    return default_ext


def save_image(path, data):
    import tempfile
    valid = (data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82")
             or data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")
             or data.startswith(b"RIFF") and data[8:12] == b"WEBP" and len(data)==int.from_bytes(data[4:8],"little")+8)
    if len(data)<32 or not valid:
        raise ValueError("图片格式错误或内容不完整")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        name = tmp.name
    try:
        Path(name).write_bytes(data)
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="image-01")
    ap.add_argument("--aspect-ratio", default="1:1")
    ap.add_argument("--response-format", default="base64", choices=["base64"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--api-key", default=None)

    # optional I2I
    ap.add_argument("--ref-image-url", default=None)
    ap.add_argument("--ref-type", default="character", choices=["character", "style", "subject"])

    args = ap.parse_args()

    if not args.prompt.strip():
        raise SystemExit("提示词为空")
    secrets = {} if (args.api_key or os.getenv("SONIC_MINIMAX_API_KEY")) and (args.base_url or os.getenv("SONIC_MINIMAX_BASE_URL")) else load_secrets()
    mm = ((secrets.get("models") or {}).get("minimax") or {}) if isinstance(secrets, dict) else {}

    base_url = (args.base_url or os.getenv("SONIC_MINIMAX_BASE_URL") or mm.get("base_url") or "").rstrip("/")
    api_key = args.api_key or os.getenv("SONIC_MINIMAX_API_KEY") or mm.get("api_key")

    if not base_url:
        raise SystemExit("Missing base_url. Set models.minimax.base_url in ~/openclaw/secrets.yaml")
    if not api_key:
        raise SystemExit("Missing api_key. Set models.minimax.api_key in ~/openclaw/secrets.yaml")

    if not base_url.endswith("/v1"):
        base_url += "/v1"
    url = f"{base_url}/image_generation"

    payload: Dict[str, Any] = {
        "model": args.model,
        "prompt": args.prompt,
        "aspect_ratio": args.aspect_ratio,
        "response_format": args.response_format,
    }

    if args.ref_image_url:
        payload["subject_reference"] = [
            {"type": args.ref_type, "image_file": args.ref_image_url}
        ]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    r = requests.post(url, headers=headers, json=payload, timeout=args.timeout)
    # Avoid printing secrets; ok to print limited error context
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code}")

    j = r.json()
    if not isinstance(j,dict) or (j.get("base_resp") or {}).get("status_code",0) != 0:
        raise SystemExit("图片服务返回异常")
    images = (((j.get("data") or {}).get("image_base64")) if isinstance(j, dict) else None)
    if not images or not isinstance(images, list) or not images[0]:
        raise SystemExit(f"No image_base64 found in response")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Determine extension
    ext = infer_ext_from_out(str(out_path), "jpg")
    if out_path.suffix == "":
        out_path = out_path.with_suffix("." + ext)

    save_image(out_path, base64.b64decode(images[0]))

    meta = {
        "request": {k: payload.get(k) for k in ["model", "aspect_ratio", "response_format"]},
        "endpoint": url,
        "out": str(out_path),
        "id": j.get("id") if isinstance(j, dict) else None,
    }
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("生成或保存失败，请核对请求状态和输出格式：" + type(exc).__name__) from None
