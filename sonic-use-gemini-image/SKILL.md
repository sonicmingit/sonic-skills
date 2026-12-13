---
name: sonic-use-Gemini图片生成
description: 用户指定 Gemini 图片模型或自有 OpenAI 兼容图片网关时，按提示词和尺寸生成本地图片。
---

# sonic-use-Gemini图片生成

使用 Python、openai 和 PyYAML。配置 SONIC_GEMINI_BASE_URL、SONIC_GEMINI_API_KEY，或从 SONIC_SECRETS_FILE（默认 ~/openclaw/secrets.yaml）读取 models.1821gemini 下的 base_url 与 api_key。地址需包含实际网关路径。不要把密钥写入命令历史。
运行 `python scripts/generate_image.py --prompt "画面描述" --size 1024x1024 --out result.png`。默认模型 gemini-3-pro-image，可用 --model、--base-url 覆盖，尺寸以网关支持为准。
支持 data URL、纯 Base64、独立 HTTPS 链接和 Markdown 图片。只使用可信网关，先校验 PNG、JPEG 或 WebP 文件特征再替换目标。交付前打开核对内容、格式和尺寸，必要时修正扩展名。超时或响应缺图先核实计费和请求状态，不自动重试。
