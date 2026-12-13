#!/usr/bin/env python3
# sonic-svc-spoolman - 添加新耗材/线轴记录
# 用法: python3 add_filament.py --brand "点维" --name "哑光苏军绿" --material "PETG" --color "哑光苏军绿" --price 18 --location "拼多多"

import json
import sys
import os
import argparse
import spoolman_api
import io
import contextlib

COLORS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "colors.json")
TYPES_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "filament_types.json")
BRANDS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "brand_mapping.json")

# ============ 扩展颜色映射（colors.json 补充） ============
# 注意：key 越精确越长越优先，模糊匹配按顺序进行
EXTRA_COLORS = {
    # 精确颜色名（越长越优先匹配）
    "哑光苏军绿": "#4B5320",
    "丝绸苏军绿": "#4B5320",
    "苏军绿": "#4B5320",
    "银河宝石蓝": "#4169E1",
    "极光蓝": "#00BFFF",
    "冰晶蓝": "#B0E0E6",
    "马卡龙蓝": "#A2C2E0",
    "樱花粉": "#FADADD",
    "玫瑰金": "#B76E79",
    "抹茶绿": "#A3C9A8",
    "莫兰迪绿": "#8F9D8B",
    "莫兰迪蓝": "#7B9DBA",
    "莫兰迪灰": "#A9A9A9",
    "莫兰迪粉": "#D4A5A5",
    "莫兰迪紫": "#B4A7C7",
    "奶茶色": "#D2B48C",
    "奶咖色": "#C4A484",
    "焦糖色": "#8B4513",
    "琥珀色": "#FFBF00",
    "蜜瓜绿": "#93C572",
    "活力橙": "#FF8C00",
    "珊瑚橙": "#FF7F50",
    "香芋紫": "#DA70D6",
    "雾霾紫": "#9B7FA6",
    "薰衣草": "#E6E6FA",
    "冰川蓝": "#AFEEEE",
    "湖水蓝": "#20B2AA",
    "深空蓝": "#191970",
    "星空紫": "#483D8B",
    "幻影灰": "#C0C0C0",
    "钢琴黑": "#0D0D0D",
    "日落橙": "#FD5E53",
    "苹果绿": "#8DB600",
    "翡翠绿": "#50C878",
    "鼠尾草绿": "#8F9D8B",
    "蓝灰": "#64748B",
    "天青蓝": "#007FFF",
    "普鲁士蓝": "#003153",
    "电光紫": "#8B00FF",
    "幻彩紫": "#9B59B6",
    "糖果粉": "#FF69B4",
    "蜜桃粉": "#FFCBA4",
    "人鱼姬": "#F7CAC9",
    "贝壳粉": "#FFE4E1",
    "草莓粉": "#FC5A8D",
    "西瓜红": "#FF6B6B",
    "石榴红": "#E25822",
    "复古红": "#C41E3A",
    "铁锈红": "#B7410E",
    "珊瑚红": "#FF6F61",
    "可可棕": "#D2691E",
    "摩卡棕": "#6F4E37",
    "焦糖棕": "#A0522D",
    "红棕": "#964B00",
    "朱古力": "#7B3F00",
    "杏黄": "#FFAF60",
    "霓虹绿": "#39FF14",
    "松石绿": "#40E0D0",
    "绿松石": "#40E0D0",
    "翠绿": "#00FA9A",
    "墨绿": "#014421",
    "朱砂红": "#8B0000",
    "酱红色": "#800000",
    "中国红": "#DE2910",
    "正红": "#FF0000",
    "胭脂红": "#DC143C",
    "桔红": "#FF2400",
    "芒果黄": "#FF8243",
    "蛋黄色": "#FFD700",
    "秋香色": "#808000",
    "卯石色": "#BC8F8F",
    "藕荷色": "#C9A9C9",
    "藤色": "#C9A9C9",
    "栗棕色": "#781F16",
    "梨黄": "#C8A84B",
    "烟灰蓝": "#708090",
    "雾霾蓝": "#98AFC7",
    "牛油果绿": "#9DC183",
    "古铜色": "#8B4513",
    "苔藓绿": "#8A9A5B",
    "宇宙蓝": "#003366",
    "海洋蓝": "#006994",
    "钴蓝": "#0047AB",
    "藏青": "#1B3A5F",
    "靛蓝": "#4B0082",
    "烟紫": "#9370DB",
    "西柚粉": "#FFC0CB",
    "可可棕": "#D2691E",
    # 短颜色名（用于模糊兜底，越靠后越不精确）
    "苏军绿": "#4B5320",
    "军绿色": "#4B5320",
    "暗夜绿": "#3D4B3D",
    "琥珀": "#FFBF00",
    "焦糖": "#8B4513",
    "摩卡": "#6F4E37",
    "翡翠": "#50C878",
    "墨绿": "#014421",
    "雪白": "#FFFAFA",
    "纯白": "#FFFFFF",
    "纯黑": "#000000",
    "象牙白": "#FFFFF0",
    "米白": "#F5F5DC",
    "月白": "#E8F0F5",
    "浅粉": "#FADADD",
    "浅橙": "#FFDAB9",
    "浅黄": "#FFFFE0",
    "浅绿": "#90EE90",
    "浅蓝": "#ADD8E6",
    "浅紫": "#E6E6FA",
    "浅棕": "#A52A2A",
    "浅灰": "#D3D3D3",
    "深灰": "#696969",
    "深紫": "#663399",
    "深绿": "#006400",
    "深黄": "#B8860B",
    "深棕": "#5C4033",
    "深红": "#8B0000",
    "深橙": "#FF8C00",
    "深粉": "#FF1493",
    "暗红": "#8B0000",
    "暗绿": "#006400",
    "暗蓝": "#00008B",
    "暗紫": "#663399",
    "暗灰": "#696969",
    "暗黄": "#B8860B",
    "暗棕": "#5C4033",
    "暗橙": "#FF8C00",
    "暗粉": "#FF1493",
}

# ============ 工具函数 ============
def load_colors():
    """加载颜色映射表"""
    try:
        with open(COLORS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"WARNING: 无法加载颜色文件: {e}", file=sys.stderr)
        return {}

def load_filament_types():
    """加载耗材类型映射表"""
    try:
        with open(TYPES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"WARNING: 无法加载耗材类型文件: {e}", file=sys.stderr)
        return {}

def load_brands():
    """加载品牌映射表"""
    try:
        with open(BRANDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"WARNING: 无法加载品牌映射文件: {e}", file=sys.stderr)
        return {}

def resolve_brand(brand_input):
    """解析品牌名称，支持映射"""
    brands_map = load_brands()
    if brand_input in brands_map:
        resolved = brands_map[brand_input]
        print(f"🏭 品牌映射: '{brand_input}' -> '{resolved}'")
        return resolved
    return brand_input

def resolve_filament_type(name, material_hint):
    """解析耗材类型（材料+表面处理），映射为英文"""
    types_map = load_filament_types()
    
    if not name:
        return material_hint
    
    name_lower = name.lower()
    
    # 1. 先在 types_map 中精确匹配
    sorted_keys = sorted(types_map.keys(), key=len, reverse=True)
    for key in sorted_keys:
        if key in name_lower:
            resolved = types_map[key]
            print(f"🔧 耗材类型映射: '{name}' -> '{resolved}'")
            return resolved
    
    # 2. 从名称中提取材料类型
    material_keywords = {
        "petg": "PETG", "pla": "PLA", "abs": "ABS", "tpu": "TPU",
        "尼龙": "Nylon", "nylon": "Nylon", "asa": "ASA", "pc": "PC",
    }
    base_material = "PLA"
    for kw, mat in material_keywords.items():
        if kw in name_lower:
            base_material = mat
            break
    
    # 3. 提取表面处理
    finish = ""
    finish_map = {
        "哑光": "Matte", "磨砂": "Matte",
        "丝绸": "Silk", "丝滑": "Silk", "闪丝": "Silk",
        "丝绒": "Velvet",
        "珠光": "Pearl",
        "透明": "Translucent",
        "韧性+": "Tough+", "韧性": "Tough",
        "高速": "HF",
        "碳纤": "CF",
        "金属": "Metal",
        "基本": "Basic",
    }
    for kw, f in finish_map.items():
        if kw in name_lower:
            finish = f
            break
    
    result = f"{base_material} {finish}" if finish else base_material
    print(f"🔧 材料类型解析: '{name}' -> '{result}'")
    return result

def color_to_hex(color_name, colors_map):
    """将颜色名称转换为 HEX 值
    
    查找顺序：
    1. 精确匹配 EXTRA_COLORS（优先，因为更精确）
    2. 精确匹配 colors_map（忽略大小写）
    3. 模糊匹配 EXTRA_COLORS
    4. 模糊匹配 colors_map（包含关系）
    5. 视为 HEX 值（以 # 开头）
    6. 返回 (None, original_name)
    """
    if not color_name:
        return None, color_name
    
    color_name = color_name.strip()
    original_name = color_name
    color_lower = color_name.lower()
    
    # 1. 精确匹配 EXTRA_COLORS
    if color_lower in EXTRA_COLORS and EXTRA_COLORS[color_lower] is not None:
        return EXTRA_COLORS[color_lower].upper(), color_name
    
    # 2. 精确匹配 colors_map（忽略大小写）
    for name_key, hex_val in colors_map.items():
        if name_key.lower() == color_lower:
            return hex_val.upper(), color_name
    
    # 3. 模糊匹配 EXTRA_COLORS（颜色名包含关键词，且 EXTRA_COLORS 中的 key 更短或相等）
    for name_key, hex_val in EXTRA_COLORS.items():
        if hex_val is None:
            continue
        # 只有当 EXTRA_COLORS 中的颜色名是 color_name 的子串时才匹配
        # 避免 "军绿色" 错误匹配到 "哑光苏军绿"
        if name_key in color_name:
            return hex_val.upper(), color_name
    
    # 4. 模糊匹配 colors_map（包含关系，且 key 是 color_name 的子串优先）
    for name_key, hex_val in colors_map.items():
        if name_key in color_name and len(name_key) >= 2:
            return hex_val.upper(), color_name
    
    # 5. 已经是 HEX 值
    if color_name.startswith("#") and len(color_name) in [4, 7]:
        return color_name.upper(), color_name
    
    # 6. 未找到
    return None, original_name

def extract_color_name(name, colors_map):
    """从耗材名称中提取纯颜色名（去掉材料前缀）
    
    规则：
    - 如果名称中含颜色，从材料名后开始截取
    - 保留表面处理描述（如"哑光"）+ 颜色名
    - 例如 "PETG哑光苏军绿" -> "哑光苏军绿"
    """
    if not name:
        return name
    
    # 材料前缀列表
    mat_prefixes = ["PETG", "PLA", "ABS", "TPU", "Nylon", "ASA", "PC", "PVA", "BVOH"]
    mat_prefixes_lower = [p.lower() for p in mat_prefixes]
    
    # 表面处理关键词
    finish_patterns = ["哑光", "磨砂", "丝绸", "丝滑", "闪丝", "丝绒", "珠光", "透明"]
    
    # 合并所有颜色映射
    all_colors = dict(colors_map)
    for k, v in EXTRA_COLORS.items():
        if v is not None:
            all_colors[k] = v
    
    # 优先匹配已知颜色名（从长到短）
    color_candidates = []
    for color_key in all_colors.keys():
        if color_key and len(color_key) >= 2 and color_key.strip() not in finish_patterns:
            if color_key in name:
                color_candidates.append(color_key)
    
    color_candidates.sort(key=len, reverse=True)
    
    if color_candidates:
        matched = color_candidates[0]
        idx = name.index(matched)
        before = name[:idx].strip()
        after = name[idx + len(matched):].strip()
        
        # 去掉材料前缀
        before_lower = before.lower()
        prefix_removed = False
        for p, p_lower in zip(mat_prefixes, mat_prefixes_lower):
            if before == p or before_lower == p_lower:
                before = ""
                prefix_removed = True
                break
            if before_lower.startswith(p_lower + " ") or before_lower.startswith(p_lower + "-"):
                before = before[len(p):].strip()
                prefix_removed = True
                break
        
        result = f"{before}{matched}{after}".strip()
        result = result.replace("--", "-").replace(" - ", "-").replace(" ", "")
        
        # 如果结果不以表面处理词开头且 before 被去掉了，补上
        has_finish = any(fp in name for fp in finish_patterns)
        if has_finish and not any(result.startswith(fp) for fp in finish_patterns):
            for fp in finish_patterns:
                if fp in name and fp not in result:
                    result = fp + result
                    break
        
        return result if result else name
    
    # 如果没匹配到已知颜色，提取"哑光"等描述 + 剩余部分
    finish_extracted = ""
    remaining = name
    for fp in finish_patterns:
        if fp in remaining:
            finish_extracted = fp
            remaining = remaining.replace(fp, "").strip()
            break
    
    for p, p_lower in zip(mat_prefixes, mat_prefixes_lower):
        if remaining.startswith(p) or remaining.lower().startswith(p_lower):
            remaining = remaining[len(p):].strip()
            break
        if remaining.endswith(p) or remaining.lower().endswith(p_lower):
            remaining = remaining[:-len(p)].strip()
            break
    
    remaining = remaining.strip(" -_").strip()
    
    if finish_extracted and remaining:
        return f"{finish_extracted}{remaining}"
    elif remaining:
        return remaining
    elif finish_extracted:
        return finish_extracted
    else:
        return name

def call(method,path,body=None,key=None):
    payload = json.dumps(body,allow_nan=False).encode() if body is not None else None
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        rc = spoolman_api.request(method,path,payload,key)
    if rc:
        raise SystemExit(buf.getvalue() or "请求失败，请先核对状态")
    return json.loads(buf.getvalue())["data"]


def main():
    parser = argparse.ArgumentParser(description="添加新耗材/线轴到 Spoolman")
    parser.add_argument("--brand", required=True, help="品牌/供应商名称")
    parser.add_argument("--name", required=True, help="耗材名称（颜色+表面处理，如 哑光苏军绿、红色银河宝石蓝）")
    parser.add_argument("--material", required=True, help="材料类型 (PLA, PETG, ABS, TPU 等)")
    parser.add_argument("--color", help="颜色名称（可选，会从 name 中提取）")
    parser.add_argument("--price", type=float, required=True, help="购买价格")
    parser.add_argument("--location", required=True, help="存放/购买位置")
    parser.add_argument("--weight", type=float, default=1000, help="线轴初始重量 (默认 1000g)")
    parser.add_argument("--date", help="购买日期 (格式: YYYY-MM-DD，默认今天)")
    
    parser.add_argument("--shop",help="购买渠道；提供时 location 表示存放位置，否则沿用旧用法作为渠道")
    parser.add_argument("--key",help="明确确认提交时提供同一操作的幂等键")
    args = parser.parse_args()
    call("GET","/capabilities")
    body = dict(vendor=args.brand,name=args.name,material=args.material,
                price=args.price,initialWeight=args.weight,shop=args.shop or args.location,quantity=1)
    if args.color:
        body["colorName"] = args.color
    if args.shop:
        body["location"] = args.location
    if args.date:
        body["purchaseDate"] = args.date
    preview = call("POST","/intake/preview",body)
    print(json.dumps(preview,ensure_ascii=False))
    if args.key:
        if preview.get("status") != "ready":
            raise SystemExit("预检未就绪，未提交")
        print(json.dumps(call("POST","/intake",body,args.key),ensure_ascii=False))


if __name__ == "__main__":
    main()
