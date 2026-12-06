"""VDJ Remote - controladora virtual para o VirtualDJ (Mac) acessível pelo iPad.

Comandos: iPad -> servidor -> VirtualDJ (Network Control Plugin, /execute)
Estado:   VirtualDJ -> servidor (/query, polling) -> iPad (Server-Sent Events)
"""
import json
import os
import re
import socket
import subprocess
import threading

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

import keymap as km

VDJ_HOST = os.getenv("VDJ_HOST", "127.0.0.1")
VDJ_PORT = int(os.getenv("VDJ_PORT", "80"))
VDJ_PASSWORD = os.getenv("VDJ_PASSWORD", "")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))
HEADERS = {"Authorization": f"Bearer {VDJ_PASSWORD}"} if VDJ_PASSWORD else {}
BASE = f"http://{VDJ_HOST}:{VDJ_PORT}"

VERSION = "3.1 (jog + efeitos + diagnostico)"
app = Flask(__name__, static_folder="static", static_url_path="")


@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    return resp
session = requests.Session()

# ---------- estado compartilhado ----------
state = {"version": VERSION, "connected": False, "mode": "keys", "error": "", "xf": 0.5, "d1": {}, "d2": {}}
MODE = "keys"
cond = threading.Condition()
version = 0
refresh_now = threading.Event()

# campo -> (script, tipo)
FAST = {"playing": ("play", "bool"), "pos": ("get_position", "pos")}
SLOW = {
    "title": ("get_title", "str"), "artist": ("get_artist", "str"),
    "bpm": ("get_bpm", "float"),
    "volume": ("volume", "level"), "pitch": ("pitch", "level"),
    "gain": ("gain", "level"), "filter": ("filter", "level"),
    "eq_high": ("eq_high", "level"), "eq_mid": ("eq_mid", "level"), "eq_low": ("eq_low", "level"),
    "loop": ("loop", "bool"), "keylock": ("keylock", "bool"), "pfl": ("pfl", "bool"),
}


def query(script):
    r = session.get(f"{BASE}/query", params={"script": script}, headers=HEADERS, timeout=1.5)
    r.raise_for_status()
    return r.text.strip()


def parse(text, kind):
    if kind == "str":
        return text
    if kind == "bool":
        return text.lower() in ("on", "yes", "true", "1")
    pct = text.endswith("%")
    v = float(text.rstrip("%").strip())
    if kind == "float":
        return v
    if pct:
        v /= 100
    return round(min(1.0, max(0.0, v)), 3)


def update(target, key, value):
    global version
    if target.get(key) != value:
        target[key] = value
        with cond:
            version += 1
            cond.notify_all()


def set_connected(ok):
    global version
    with cond:
        if state["connected"] != ok:
            state["connected"] = ok
            version += 1
            cond.notify_all()


def poll_fields(target, deck, fields):
    for key, (script, kind) in fields.items():
        try:
            val = parse(query(f"deck {deck} {script}" if deck else script), kind)
        except ValueError:
            continue
        update(target, key, val)


def poller():
    tick = 0
    while True:
        try:
            for n in (1, 2):
                poll_fields(state[f"d{n}"], n, FAST)
            if tick % 5 == 0 or refresh_now.is_set():
                refresh_now.clear()
                for n in (1, 2):
                    poll_fields(state[f"d{n}"], n, SLOW)
                try:
                    update(state, "xf", parse(query("crossfader"), "level"))
                except ValueError:
                    pass
            set_connected(True)
            tick += 1
            refresh_now.wait(0.1)
        except requests.RequestException:
            set_connected(False)
            refresh_now.wait(1.0)



# ---------- modo teclado (sem licença Pro) ----------
# Teclas: ver keymap.py. Controles contínuos viram "passos" de tecla (sem retorno do VirtualDJ).
RE_CONT = re.compile(r"^deck (\d) (volume|gain|filter|eq_high|eq_mid|eq_low|pitch) (\d+)%$")
RE_XF = re.compile(r"^crossfader (\d+)%$")
RE_JOG = re.compile(r"^deck (\d) jogwheel ([+-]\d*\.?\d+)$")
lk = threading.Lock()
wake = threading.Event()
jog = {1: 0.0, 2: 0.0}
CONTROLS = {}
for _n in (1, 2):
    for _c, (_ui, _) in km.STEPS.items():
        CONTROLS[f"d{_n}.{_c}"] = {"step": _ui, "belief": 1.0 if _c == "volume" else 0.5, "target": None,
                                   "up": f"d{_n}.{_c}.up", "down": f"d{_n}.{_c}.down"}
CONTROLS["xf"] = {"step": km.XF_STEP, "belief": 0.5, "target": None, "up": "xf.up", "down": "xf.down"}


def press(key, mods, n=1):
    using = f" using {{{', '.join(mods)}}}" if mods else ""
    script = ('tell application "System Events"\n set frontmost of process "VirtualDJ" to true\n'
              f' repeat {n} times\n  key code {km.KC[key]}{using}\n  delay 0.02\n end repeat\nend tell')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "falha ao enviar tecla")


def publish(cid, value):
    if cid == "xf":
        update(state, "xf", round(value, 3))
    else:
        d, name = cid.split(".", 1)
        update(state["d" + d[1]], name, round(value, 3))


def next_job():
    with lk:
        for cid, c in CONTROLS.items():
            t = c["target"]
            if t is None:
                continue
            if cid == "xf" and t in (0.0, 1.0) and c["belief"] != t:
                return km.DEFAULT_XF[int(t)], 1, cid, t
            n = round((t - c["belief"]) / c["step"])
            if n == 0:
                c["target"] = None
                if t in (0.0, 1.0):
                    c["belief"] = t
                    return None, 0, cid, t
                continue
            n = max(-8, min(8, n))
            nb = min(1.0, max(0.0, c["belief"] + n * c["step"]))
            return km.CUSTOM_KEYS[c["up"] if n > 0 else c["down"]], abs(n), cid, nb
        for d in (1, 2):
            n = int(jog[d] / km.JOG_STEP)
            if n:
                n = max(-6, min(6, n))
                jog[d] -= n * km.JOG_STEP
                return km.CUSTOM_KEYS[f"d{d}.jog.{'fwd' if n > 0 else 'back'}"], abs(n), None, None
    return None


def worker():
    while True:
        wake.wait()
        wake.clear()
        while True:
            job = next_job()
            if not job:
                break
            key, n, cid, nb = job
            try:
                if key:
                    press(key[0], key[1], n)
                update(state, "error", "")
            except Exception as e:  # permissão de Acessibilidade, VirtualDJ fechado, etc.
                update(state, "error", str(e)[:140])
                with lk:
                    for c in CONTROLS.values():
                        c["target"] = None
                    jog[1] = jog[2] = 0.0
                break
            if cid:
                with lk:
                    CONTROLS[cid]["belief"] = nb
                publish(cid, nb)


def keys_script(script):
    m = RE_CONT.match(script)
    cid = f"d{m[1]}.{m[2]}" if m else ("xf" if (m := RE_XF.match(script)) else None)
    if cid:
        with lk:
            CONTROLS[cid]["target"] = int(m[m.lastindex]) / 100
        wake.set()
        return jsonify(ok=True)
    m = RE_JOG.match(script)
    if m:
        with lk:
            d = int(m[1])
            jog[d] = max(-0.4, min(0.4, jog[d] + float(m[2])))
        wake.set()
        return jsonify(ok=True)
    k = km.SCRIPT_KEYS.get(script)
    if not k:
        return jsonify(ok=False, unsupported=True)
    err = ""
    try:
        press(*k)
    except Exception as e:
        err = str(e)[:140]
    update(state, "error", err)
    return jsonify(ok=not err, error=err)


def detect_mode():
    m = os.getenv("VDJ_MODE", "auto").lower()
    if m in ("plugin", "keys"):
        return m
    try:
        query("deck 1 get_title")
        return "plugin"
    except Exception:
        return "keys"


# ---------- rotas ----------
@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.post("/api/script")
def api_script():
    script = (request.get_json(silent=True) or {}).get("script", "").strip()
    if not script or len(script) > 300:
        return jsonify(ok=False, error="script inválido"), 400
    if MODE == "keys":
        return keys_script(script)
    try:
        ok = session.get(f"{BASE}/execute", params={"script": script}, headers=HEADERS, timeout=1.5).ok
    except requests.RequestException as e:
        return jsonify(ok=False, error=str(e)), 502
    refresh_now.set()  # relê o estado logo após o comando
    return jsonify(ok=ok)


@app.get("/api/events")
def events():
    def gen():
        last = -1
        while True:
            with cond:
                cond.wait_for(lambda: version != last, timeout=15)
                v, data = version, json.dumps(state)
            if v != last:
                last = v
                yield f"data: {data}\n\n"
            else:
                yield ": ping\n\n"
    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/debug")
def debug():
    """Mostra a resposta bruta do VirtualDJ: /api/debug?script=deck 1 get_title"""
    try:
        return jsonify(response=query(request.args.get("script", "")))
    except requests.RequestException as e:
        return jsonify(error=str(e)), 502


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    MODE = detect_mode()
    state["mode"] = MODE
    state["connected"] = MODE == "keys"
    if MODE == "plugin":
        threading.Thread(target=poller, daemon=True).start()
    else:
        for _cid, _c in CONTROLS.items():
            publish(_cid, _c["belief"])
        threading.Thread(target=worker, daemon=True).start()
    print(f"\n  Modo: {'plugin Network Control (sincronizado)' if MODE == 'plugin' else 'teclado (sem licença Pro)'}")
    print(f"  VDJ Remote v{VERSION} rodando.\n  No iPad (mesma rede Wi-Fi) abra: http://{lan_ip()}:{WEB_PORT}\n")
    app.run(host="0.0.0.0", port=WEB_PORT, threaded=True)
