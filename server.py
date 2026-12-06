# Telefon pulti - kompyuter tomoni (Windows). Ishga tushirish: BOSHLASH.bat
import os, sys, json, socket, subprocess, secrets, ctypes, glob, time, threading, uuid, webbrowser, ipaddress, shutil, logging, urllib.request
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from werkzeug.serving import make_server
import psutil

FROZEN = getattr(sys, "frozen", False)
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))      # index.html shu yerda
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))  # adb shu yerda
DATA = os.path.join(os.environ.get("APPDATA", APP_DIR), "Pult") if FROZEN else APP_DIR            # sozlamalar
os.makedirs(DATA, exist_ok=True)
CFG_FILE = os.path.join(DATA, "config.json")
APPS_FILE = os.path.join(DATA, "apps.json")
logging.getLogger("werkzeug").setLevel(logging.ERROR)

def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(default, f, ensure_ascii=False, indent=2)
    return default

CFG = load_json(CFG_FILE, {})
_changed = False
if "token" not in CFG:
    CFG["token"] = str(CFG.get("pin", "")) or secrets.token_urlsafe(12)
    _changed = True
if CFG.pop("pin", None) is not None:
    _changed = True
for _k, _v in (("id", uuid.uuid4().hex), ("name", socket.gethostname()), ("port", 8765), ("pair_key", secrets.token_urlsafe(9))):
    if _k not in CFG:
        CFG[_k] = _v
        _changed = True
if _changed:
    with open(CFG_FILE, "w", encoding="utf-8") as _f:
        json.dump(CFG, _f, ensure_ascii=False, indent=2)

DEFAULT_APPS = [
    {"name": "YouTube", "target": "https://www.youtube.com"},
    {"name": "OBS Studio", "target": r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"},
    {"name": "Spotify", "target": "spotify:"},
    {"name": "Steam", "target": "steam://open/main"},
    {"name": "Discord", "target": "discord://"},
]
load_json(APPS_FILE, DEFAULT_APPS)

# Tugma -> klaviatura kombinatsiyasi. Kerak bo'lsa shu yerda o'zgartiring.
KEYS = {
    "screenshot": ["win", "prtsc"],
    "record": ["win", "alt", "r"],      # Xbox Game Bar: yozishni boshlash/to'xtatish
    "clip": ["win", "alt", "g"],        # Xbox Game Bar: oxirgi 30 soniyani saqlash
    "mic": ["ctrl", "shift", "m"],      # Discord'da shu tugmani Mute uchun belgilang
    "prev": ["prevtrack"], "playpause": ["playpause"], "next": ["nexttrack"],
    "alttab": ["alt", "tab"], "desktop": ["win", "d"], "mute": ["volumemute"],
    "esc": ["esc"], "enter": ["enter"], "space": ["space"],
}
POWER = {
    "sleep": "rundll32.exe powrprof.dll,SetSuspendState 0,1,0",
    "lock": "rundll32.exe user32.dll,LockWorkStation",
    "restart": "shutdown /r /t 5",
    "shutdown": "shutdown /s /t 5",
}
GROUPS = {"discord": ("discord.exe",), "music": ("spotify.exe", "chrome.exe", "msedge.exe", "firefox.exe")}

VK = {"win": 0x5B, "alt": 0x12, "ctrl": 0x11, "shift": 0x10, "tab": 0x09, "esc": 0x1B, "enter": 0x0D, "space": 0x20,
      "d": 0x44, "r": 0x52, "g": 0x47, "m": 0x4D, "prtsc": 0x2C, "volumemute": 0xAD, "prevtrack": 0xB1,
      "nexttrack": 0xB0, "playpause": 0xB3}
EXT = {"win", "prtsc", "volumemute", "prevtrack", "nexttrack", "playpause"}

def hotkey(*names):
    u = ctypes.windll.user32
    for n in names:
        u.keybd_event(VK[n], 0, 1 if n in EXT else 0, 0)
    for n in reversed(names):
        u.keybd_event(VK[n], 0, (1 if n in EXT else 0) | 2, 0)

app = Flask(__name__)
psutil.cpu_percent(interval=None)

def need_pin(f):
    @wraps(f)
    def w(*a, **k):
        if not secrets.compare_digest((request.headers.get("X-Token") or request.headers.get("X-Pin", "")).encode("utf-8"), str(CFG["token"]).encode("utf-8")):
            return jsonify(error="pin"), 401
        return f(*a, **k)
    return w

def gpu():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu,utilization.gpu", "--format=csv,noheader,nounits"],
            timeout=2, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).decode().split(",")
        return int(out[0]), int(out[1])
    except Exception:
        return None, None

def active_window():
    try:
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        n = u.GetWindowTextLengthW(h)
        b = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, b, n + 1)
        return b.value
    except Exception:
        return ""

def _audio():
    import comtypes
    comtypes.CoInitialize()
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    from ctypes import cast, POINTER
    return AudioUtilities, IAudioEndpointVolume, CLSCTX_ALL, cast, POINTER

def _endpoint():
    AU, IEV, CTX, cast, POINTER = _audio()
    dev = AU.GetSpeakers()
    if hasattr(dev, "EndpointVolume"):
        return dev.EndpointVolume
    return cast(dev.Activate(IEV._iid_, CTX, None), POINTER(IEV))

def _sessions(group):
    AU = _audio()[0]
    out = []
    for s in AU.GetAllSessions():
        try:
            if s.Process and s.Process.name().lower() in GROUPS[group]:
                out.append(s.SimpleAudioVolume)
        except Exception:
            pass
    return out

def set_volume(target, v):
    v = max(0.0, min(1.0, float(v)))
    if target == "master":
        _endpoint().SetMasterVolumeLevelScalar(v, None)
    elif target in GROUPS:
        for s in _sessions(target):
            s.SetMasterVolume(v, None)

def get_volumes():
    res = {"master": None, "discord": None, "music": None}
    try:
        res["master"] = round(_endpoint().GetMasterVolumeLevelScalar(), 2)
    except Exception:
        pass
    for g in GROUPS:
        try:
            ss = _sessions(g)
            if ss:
                res[g] = round(ss[0].GetMasterVolume(), 2)
        except Exception:
            pass
    return res

def launch(target):
    if os.path.isfile(target) and target.lower().endswith(".exe"):
        subprocess.Popen([target], cwd=os.path.dirname(target))
    else:
        os.startfile(target)

def installed():
    roots = [os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
             os.path.expandvars(r"%AppData%\Microsoft\Windows\Start Menu\Programs")]
    res = {}
    for r in roots:
        for p in glob.glob(os.path.join(r, "**", "*.lnk"), recursive=True):
            n = os.path.splitext(os.path.basename(p))[0]
            if "uninstall" not in n.lower():
                res[n] = p
    return [{"name": k, "target": v} for k, v in sorted(res.items(), key=lambda x: x[0].lower())]

def save_apps(apps):
    with open(APPS_FILE, "w", encoding="utf-8") as f:
        json.dump(apps, f, ensure_ascii=False, indent=2)

PORT = CFG.get("port", 8765)
PAIR_KEY = CFG["pair_key"]
USB = {"state": "noadb"}
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def lan_hosts():
    cand = [local_ip()]
    for addrs in psutil.net_if_addrs().values():
        for a in addrs:
            if a.family == socket.AF_INET:
                cand.append(a.address)
    out = []
    for h in cand:
        try:
            ip = ipaddress.ip_address(h)
        except ValueError:
            continue
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and h not in out:
            out.append(h)
    return out[:6]

def find_adb():
    for p in (os.path.join(APP_DIR, "platform-tools", "adb.exe"), os.path.join(APP_DIR, "adb.exe")):
        if os.path.isfile(p):
            return p
    return shutil.which("adb")

def adb(path, *args):
    return subprocess.run([path, *args], capture_output=True, text=True, timeout=10,
                          creationflags=CREATE_NO_WINDOW).stdout

def usb_loop():
    # USB kabel: telefon ichidagi 127.0.0.1:PORT ni kompyuterga yo'naltiradi (adb reverse)
    path = find_adb()
    if not path:
        USB["state"] = "noadb"
        return
    while True:
        try:
            lines = adb(path, "devices").strip().splitlines()[1:]
            devs = [l.split("\t") for l in lines if "\t" in l]
            ready = [d[0] for d in devs if d[1] == "device"]
            if ready:
                for s in ready:
                    if f"tcp:{PORT}" not in adb(path, "-s", s, "reverse", "--list"):
                        adb(path, "-s", s, "reverse", f"tcp:{PORT}", f"tcp:{PORT}")
                USB["state"] = "ok"
            elif any(d[1] == "unauthorized" for d in devs):
                USB["state"] = "unauthorized"
            else:
                USB["state"] = "nodevice"
        except Exception:
            USB["state"] = "error"
        time.sleep(3)

@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Token, X-Pin"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, DELETE, OPTIONS"
    return resp

@app.route("/api/hello")
def hello():
    return jsonify(app="pult", id=CFG["id"], name=CFG["name"])

@app.route("/api/info")
@need_pin
def info():
    return jsonify(name=CFG["name"], usb=USB["state"], hosts=lan_hosts())

@app.route("/pair")
def pair():
    if request.args.get("k") != PAIR_KEY:
        return "Ruxsat yo'q", 403
    payload = json.dumps({"v": 1, "id": CFG["id"], "name": CFG["name"], "token": CFG["token"],
                          "port": PORT, "hosts": lan_hosts()}, separators=(",", ":"))
    try:
        import segno
        svg = segno.make(payload, error="m").svg_inline(scale=7, border=3, dark="#000", light="#fff")
    except Exception:
        svg = "<p>QR yaratilmadi. Buyruq: pip install segno</p>"
    page = """<!doctype html><meta charset="utf-8"><title>Pult - juftlash</title>
<body style="margin:0;background:#0B0716;color:#F1F3F5;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;gap:18px;padding:32px">
<h1 style="margin:0;font-family:Consolas,monospace;letter-spacing:4px;color:#3DF5D0">PULT</h1>
<div style="background:#fff;padding:12px;line-height:0">__SVG__</div>
<div style="max-width:420px;text-align:center;line-height:1.6">Telefondagi Pult ilovasini oching va <b>QR-kodni skanerlash</b> tugmasini bosing.<br>
Kompyuter: <b>__NAME__</b><br><span style="color:#9A92B5">Qo'lda ulash uchun kod: __TOKEN__ &nbsp; Manzil: __HOSTS__</span></div></body>"""
    for a, b in (("__SVG__", svg), ("__NAME__", CFG["name"]), ("__TOKEN__", CFG["token"]), ("__HOSTS__", ", ".join(lan_hosts()))):
        page = page.replace(a, b)
    return page

@app.route("/")
def index():
    return send_from_directory(RES, "index.html")

@app.route("/jsQR.js")
def jsqr():
    return send_from_directory(RES, "jsQR.js")

@app.route("/manifest.json")
def manifest():
    return jsonify(name="Telefon pulti", short_name="Pult", start_url="/", display="fullscreen",
                   orientation="portrait", background_color="#0B0716", theme_color="#0B0716")

@app.route("/api/auth")
@need_pin
def auth():
    return jsonify(ok=True)

@app.route("/api/status")
@need_pin
def status():
    vm = psutil.virtual_memory()
    t, l = gpu()
    return jsonify(cpu=round(psutil.cpu_percent(interval=None)), ram=round(vm.percent),
                   ram_gb=round(vm.used / 1024 ** 3, 1), gpu_temp=t, gpu_load=l, window=active_window())

@app.route("/api/key", methods=["POST"])
@need_pin
def key():
    k = KEYS.get((request.json or {}).get("id"))
    if not k:
        return jsonify(error="unknown"), 400
    hotkey(*k)
    return jsonify(ok=True)

@app.route("/api/volume", methods=["GET", "POST"])
@need_pin
def volume():
    if request.method == "GET":
        return jsonify(get_volumes())
    d = request.json or {}
    try:
        set_volume(d.get("target"), d.get("level", 0))
        return jsonify(ok=True)
    except Exception as e:
        return jsonify(error=str(e)), 500

@app.route("/api/power", methods=["POST"])
@need_pin
def power():
    cmd = POWER.get((request.json or {}).get("action"))
    if not cmd:
        return jsonify(error="unknown"), 400
    subprocess.Popen(cmd, shell=True)
    return jsonify(ok=True)

@app.route("/api/apps", methods=["GET", "POST"])
@need_pin
def apps():
    lst = load_json(APPS_FILE, DEFAULT_APPS)
    if request.method == "GET":
        return jsonify(lst)
    d = request.json or {}
    if d.get("name") and d.get("target"):
        lst.append({"name": d["name"][:30], "target": d["target"]})
        save_apps(lst)
    return jsonify(lst)

@app.route("/api/apps/<int:i>/launch", methods=["POST"])
@need_pin
def app_launch(i):
    lst = load_json(APPS_FILE, DEFAULT_APPS)
    if 0 <= i < len(lst):
        try:
            launch(lst[i]["target"])
        except Exception as e:
            return jsonify(error=str(e)), 500
    return jsonify(ok=True)

@app.route("/api/apps/<int:i>", methods=["DELETE"])
@need_pin
def app_delete(i):
    lst = load_json(APPS_FILE, DEFAULT_APPS)
    if 0 <= i < len(lst):
        lst.pop(i)
        save_apps(lst)
    return jsonify(lst)

@app.route("/api/installed")
@need_pin
def api_installed():
    return jsonify(installed())

def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

def autostart_cmd():
    return f'"{sys.executable}"' if FROZEN else f'"{sys.executable}" "{os.path.abspath(__file__)}"'

def autostart_get():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, "Pult")
            return True
    except Exception:
        return False

def autostart_set(on):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, "Pult", 0, winreg.REG_SZ, autostart_cmd())
        else:
            try:
                winreg.DeleteValue(key, "Pult")
            except FileNotFoundError:
                pass

def pair_url():
    return f"http://127.0.0.1:{PORT}/pair?k={PAIR_KEY}"

def already_running():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/hello", timeout=1) as r:
            return json.loads(r.read()).get("id") == CFG["id"]
    except Exception:
        return False

def main():
    if already_running():          # ikkinchi marta bosilsa: faqat QR oynasini ochadi
        webbrowser.open(pair_url())
        return
    srv = make_server("0.0.0.0", PORT, app, threaded=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=usb_loop, daemon=True).start()
    if not CFG.get("opened"):      # faqat birinchi ishga tushishda QR oynasi o'zi ochiladi
        CFG["opened"] = True
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(CFG, f, ensure_ascii=False, indent=2)
        threading.Timer(1.5, lambda: webbrowser.open(pair_url())).start()
    try:
        import pystray
        from icon_art import draw
    except Exception:
        print("Pult ishlayapti. QR sahifa:", pair_url())
        while True:
            time.sleep(3600)
    def toggle_auto(icon, item):
        autostart_set(not autostart_get())
    menu = pystray.Menu(
        pystray.MenuItem("QR-kodni ko'rsatish", lambda i, it: webbrowser.open(pair_url()), default=True),
        pystray.MenuItem("Windows bilan ishga tushirish", toggle_auto, checked=lambda it: autostart_get()),
        pystray.MenuItem("Chiqish", lambda i, it: i.stop()))
    pystray.Icon("Pult", draw(64), "Pult: ishlayapti", menu).run()
    srv.shutdown()
    os._exit(0)

if __name__ == "__main__":
    main()
