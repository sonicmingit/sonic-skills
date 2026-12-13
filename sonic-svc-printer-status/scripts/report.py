"""查询两台打印机；仅输出状态，不发送消息。"""
import json
import os
import tempfile
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ENTITIES = ['sensor.h2c_31b8dp5c0700638_print_progress', 'sensor.h2c_31b8dp5c0700638_remaining_time', 'sensor.h2c_31b8dp5c0700638_current_layer', 'sensor.h2c_31b8dp5c0700638_nozzle_temperature', 'sensor.h2c_31b8dp5c0700638_bed_temperature', 'binary_sensor.bambu_a1mini_online', 'sensor.bambu_a1mini_current_stage', 'sensor.bambu_a1mini_print_progress', 'sensor.bambu_a1mini_nozzle_temperature', 'sensor.bambu_a1mini_bed_temperature']

def summarize(values):
    p, remaining, layer, nozzle, bed, online, stage, a, n, b = values
    try:
        progress = float(p)
        estimate = int(0 < progress < 100) if 0 <= progress <= 100 else None
    except (ValueError, TypeError):
        estimate = None
    active = 0 if online == "off" else None
    if online == "on":
        active = {"idle":0, "running":1}.get(stage)
    return dict(h2c=dict(progress=p,remaining_min=remaining,layer=layer,nozzle_temp=nozzle,
                         bed_temp=bed,printing=estimate,estimated=True,image=None),
                a1mini=dict(online=online,stage=stage,progress=a,nozzle_temp=n,bed_temp=b,
                            printing=active,image=None))


def main():
    token = os.getenv("SONIC_HA_TOKEN")
    if not token:
        try:
            import yaml
            path = Path(os.getenv("SONIC_SECRETS_FILE","~/openclaw/secrets.yaml")).expanduser()
            token = yaml.safe_load(path.read_text("utf-8-sig"))["homeassistant"]["token"]
        except Exception:
            raise SystemExit("请提供 SONIC_HA_TOKEN 或检查 PyYAML 和配置文件") from None
    if not token:
        raise SystemExit("未配置 HA")
    host = os.getenv("SONIC_HA_URL","http://10.0.0.88:8124").rstrip("/")
    root = Path(os.getenv("SONIC_HA_WORKSPACE","~/openclaw-workspaces/hass")).expanduser()

    def get(path):
        req = urllib.request.Request(host+"/api/"+path,headers={"Authorization":"Bearer "+token})
        with urllib.request.urlopen(req,timeout=10) as response:
            return response.read()

    def state(entity):
        try:
            value = json.loads(get("states/"+entity))["state"]
            return value if isinstance(value,str) else "unknown"
        except Exception:
            return "error"

    with ThreadPoolExecutor(max_workers=4) as pool:
        values = list(pool.map(state, ENTITIES))
    result = summarize(values)
    files = []
    for name, camera in [("h2c","h2c_31b8dp5c0700638"),("a1mini","bambu_a1mini")]:
        if result[name]["printing"]:
            try:
                data = get("camera_proxy/camera."+camera+"_camera")
                if not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
                    raise ValueError()
                root.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=root,prefix="printer_"+name,suffix=".jpg",delete=False) as f:
                    files.append(f.name)
                    f.write(data)
                result[name]["image"] = f.name
            except Exception:
                result[name]["image_error"] = True
    result.update(_cleanup=" ".join(files) or "(无)",cleanup_files=files)
    print(json.dumps(result,ensure_ascii=False))
    return int(all(v=="error" for v in values))


if __name__ == "__main__":
    raise SystemExit(main())
