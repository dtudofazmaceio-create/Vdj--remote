"""VDJ Remote - controladora virtual para o VirtualDJ (Mac) acessível pelo iPad.

Comandos: iPad -> servidor -> VirtualDJ (Network Control Plugin, /execute)
Estado:   VirtualDJ -> servidor (/query, polling) -> iPad (Server-Sent Events)
"""
import json
import os
import socket
import subprocess
import threading

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

VDJ_HOST = os.getenv("VDJ_HOST", "127.0.0.1")
VDJ_PORT = int(os.getenv("VDJ_PORT", "80"))
VDJ_PASSWORD = os.getenv("VDJ_PASSWORD", "")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))
HEADERS = {"Authorization": f"Bearer {VDJ_PASSWORD}"} if VDJ_PASSWORD else {}
BASE = f"http://{VDJ_HOST}:{VDJ_PORT}"

app = Flask(__name__, static_folder="static", static_url_path="")
session = requests.Session()

# ---------- estado compartilhado ----------
state = {"connected": False, "mode": "keys", "error": "", "xf": 0.5, "d1": {}, "d2": {}}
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
# Atalhos padrão do VirtualDJ ("VirtualDJ Default"): ALT = OPTION no Mac, CTRL = CMD.
KC = {"1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25, "0": 29,
      "-": 27, "=": 24, "q": 12, "w": 13, "u": 32, "a": 0, "s": 1, "d": 2, "f": 3, "z": 6, "x": 7,
      "c": 8, "v": 9, "j": 38, "k": 40, "l": 37, ";": 41, "m": 46, ",": 43, ".": 47, "/": 44,
      "left": 123, "right": 124, "down": 125, "up": 126}
OPT, CMD = "option down", "command down"
KEYMAP = {
    "crossfader 0%": ("left", (OPT,)), "crossfader 100%": ("right", (OPT,)),
    "browser_scroll -1": ("up", ()), "browser_scroll +1": ("down", ()),
    "deck 1 load": ("left", (CMD,)), "deck 2 load": ("right", (CMD,)),
}
for _n, _col in ((1, 0), (2, 1)):
    for _name, _keys in {"play_pause": "17", "cue": "28", "loop": "40", "loop_half": "5-", "loop_double": "6=", "sync": "qu"}.items():
        KEYMAP[f"deck {_n} {_name}"] = (_keys[_col], (OPT,))
    for _i, _k in enumerate(("asdfzxcv", "jkl;m,./")[_col], start=1):
        KEYMAP[f"deck {_n} hot_cue {_i}"] = (_k, (OPT,))


def press(key, mods):
    using = f" using {{{', '.join(mods)}}}" if mods else ""
    script = ('tell application "System Events"\n set frontmost of process "VirtualDJ" to true\n'
              f' key code {KC[key]}{using}\nend tell')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=3)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "falha ao enviar tecla")


def keys_script(script):
    k = KEYMAP.get(script)
    if not k:
        return jsonify(ok=False, unsupported=True)
    err = ""
    try:
        press(*k)
    except Exception as e:  # permissão de Acessibilidade, VirtualDJ fechado, etc.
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
    print(f"\n  Modo: {'plugin Network Control (sincronizado)' if MODE == 'plugin' else 'teclado (sem licença Pro)'}")
    print(f"  VDJ Remote rodando.\n  No iPad (mesma rede Wi-Fi) abra: http://{lan_ip()}:{WEB_PORT}\n")
    app.run(host="0.0.0.0", port=WEB_PORT, threaded=True)
