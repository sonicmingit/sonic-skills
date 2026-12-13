#!/usr/bin/env python3
"""Generate an image via an OpenAI-compatible API serving Gemini image models.

- Reads defaults from ~/openclaw/secrets.yaml: models.1821gemini.base_url + api_key
- Calls chat.completions.create(model=..., extra_body={"size": ...})
- Tries to extract an image from response.choices[0].message.content:
  - data URL (data:image/png;base64,....)
  - raw base64 (best-effort)
  - http(s) URL (downloads)

Never prints the API key.
"""

import argparse
import base64
import os
import re
import sys
import urllib.request
from pathlib import Path


def load_secrets():
    p = Path(os.getenv("SONIC_SECRETS_FILE", Path.home() / "openclaw" / "secrets.yaml")).expanduser()
    if not p.exists():
        return {}
    try:
        import yaml  # type: ignore
    except Exception:
        return {}

    try:
        with p.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def get_nested(d, path):
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def try_extract_data_url(s: str):
    m = re.search(r"data:image/(?P<fmt>png|jpeg|jpg|webp);base64,(?P<b64>[A-Za-z0-9+/=\n\r]+)", s)
    if not m:
        return None
    fmt = m.group("fmt").replace("jpg", "jpeg")
    b64 = m.group("b64")
    b = base64.b64decode(b64)
    return fmt, b


def try_extract_url(s: str):
    m = re.fullmatch(r"(?:!\[[^\]]*\]\((https://[^\s()]+)\)|(https://[^\s]+))", s.strip())
    return (m[1] or m[2]) if m else None


def try_extract_raw_base64(s: str):
    # Heuristic: a long base64-ish blob
    cand = re.sub(r"\s+", "", s)
    if len(cand) < 40:
        return None
    if not re.fullmatch(r"[A-Za-z0-9+/=]+", cand):
        return None
    try:
        b = base64.b64decode(cand)
    except Exception:
        return None
    return b


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "openclaw-sonic/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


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
    ap.add_argument("--out", required=True, help="Output image path, e.g. /tmp/openclaw/out.png")
    ap.add_argument("--size", default="1024x1024", help="e.g. 1024x1024, 1280x720, 720x1280")
    ap.add_argument("--model", default="gemini-3-pro-image")
    ap.add_argument("--base-url", dest="base_url", default="")
    ap.add_argument("--api-key", dest="api_key", default="")
    args = ap.parse_args()

    if not args.prompt.strip():
        raise SystemExit("提示词为空")
    secrets = {} if (args.api_key or os.getenv("SONIC_GEMINI_API_KEY")) and (args.base_url or os.getenv("SONIC_GEMINI_BASE_URL")) else load_secrets()
    base_url = args.base_url or os.getenv("SONIC_GEMINI_BASE_URL") or get_nested(secrets, ["models", "1821gemini", "base_url"]) or ""
    api_key = args.api_key or os.getenv("SONIC_GEMINI_API_KEY") or get_nested(secrets, ["models", "1821gemini", "api_key"]) or ""

    if not base_url:
        print("ERROR: base_url not provided and not found at secrets.yaml models.1821gemini.base_url", file=sys.stderr)
        sys.exit(2)
    if not api_key:
        print("ERROR: api_key not provided and not found at secrets.yaml models.1821gemini.api_key", file=sys.stderr)
        sys.exit(2)

    try:
        from openai import OpenAI  # type: ignore
    except Exception as e:
        print("ERROR: missing python package 'openai'. Install with: pip install openai", file=sys.stderr)
        print(str(e), file=sys.stderr)
        sys.exit(2)

    client = OpenAI(base_url=base_url, api_key=api_key, timeout=120, max_retries=0)

    resp = client.chat.completions.create(
        model=args.model,
        extra_body={"size": args.size},
        messages=[{"role": "user", "content": args.prompt}],
    )

    content = ""
    try:
        content = resp.choices[0].message.content or ""
    except Exception:
        content = ""

    if not content:
        print("ERROR: empty response content; cannot extract image", file=sys.stderr)
        sys.exit(1)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    got = try_extract_data_url(content)
    if got:
        fmt, data = got
        # if user provided extension mismatched, keep user choice
        save_image(out_path, data)
        print(str(out_path))
        return

    url = try_extract_url(content)
    if url:
        data = download(url)
        save_image(out_path, data)
        print(str(out_path))
        return

    b = try_extract_raw_base64(content)
    if b:
        save_image(out_path, b)
        print(str(out_path))
        return

    print("ERROR: response did not contain a recognizable image payload.", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        raise SystemExit("生成或保存失败，请核对请求状态和输出格式：" + type(exc).__name__) from None
