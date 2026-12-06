"""Tabela única de teclas.

Usada pelo servidor (para pressionar as teclas) e por install_mapper.py
(para gerar as entradas do mapeamento de teclado do VirtualDJ).
No Mac: ALT = Option, CTRL = Command (convenção do VirtualDJ).
"""
KC = {  # códigos de tecla do macOS (teclado físico ANSI)
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11,
    "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "4": 21,
    "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29, "o": 31, "u": 32,
    "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, ";": 41, ",": 43, "/": 44, "n": 45, "m": 46,
    ".": 47, "left": 123, "right": 124, "down": 125, "up": 126,
}
OPT, CMD, SHIFT = "option down", "command down", "shift down"
MODNAME = {CMD: "CTRL", OPT: "ALT", SHIFT: "SHIFT"}

# ---- atalhos padrão do VirtualDJ ("VirtualDJ Default") ----
DEFAULT = {
    "browser_scroll -1": ("up", ()), "browser_scroll +1": ("down", ()),
    "deck 1 load": ("left", (CMD,)), "deck 2 load": ("right", (CMD,)),
}
DEFAULT_XF = {0: ("left", (OPT,)), 1: ("right", (OPT,))}  # crossfader todo à esquerda/direita
for _n, _c in ((1, 0), (2, 1)):
    for _name, _k in {"play_pause": "17", "cue": "28", "loop": "40", "loop_half": "5-",
                      "loop_double": "6=", "sync": "qu"}.items():
        DEFAULT[f"deck {_n} {_name}"] = (_k[_c], (OPT,))
    for _i, _k in enumerate(("asdfzxcv", "jkl;m,./")[_c], start=1):
        DEFAULT[f"deck {_n} hot_cue {_i}"] = (_k, (OPT,))

# ---- controles contínuos, controlados por passos (id -> (passo na interface, passo no script)) ----
STEPS = {"volume": (0.05, "5%"), "gain": (0.05, "5%"), "filter": (0.05, "5%"),
         "eq_high": (0.05, "5%"), "eq_mid": (0.05, "5%"), "eq_low": (0.05, "5%"),
         "pitch": (0.03125, "0.5%")}
XF_STEP = 0.05
JOG_STEP = 0.03       # fração de volta por tecla
FX_SLOTS = (1, 2, 3)


def custom_actions():
    """Ações novas, ordenadas: [(id, script_do_virtualdj)]."""
    acts = []
    for n in (1, 2):
        for c, (_, txt) in STEPS.items():
            acts += [(f"d{n}.{c}.up", f"deck {n} {c} +{txt}"), (f"d{n}.{c}.down", f"deck {n} {c} -{txt}")]
        acts += [(f"d{n}.keylock", f"deck {n} keylock"), (f"d{n}.pfl", f"deck {n} pfl")]
        for s in FX_SLOTS:
            acts += [(f"d{n}.fx{s}", f"deck {n} effect_active {s} toggle"),
                     (f"d{n}.fx{s}.up", f"deck {n} effect_slider {s} 1 +10%"),
                     (f"d{n}.fx{s}.down", f"deck {n} effect_slider {s} 1 -10%")]
        acts += [(f"d{n}.jog.fwd", f"deck {n} jogwheel +{JOG_STEP}"),
                 (f"d{n}.jog.back", f"deck {n} jogwheel -{JOG_STEP}")]
    acts += [("xf.up", "crossfader +5%"), ("xf.down", "crossfader -5%")]
    return acts


def _pool():
    letters, digits = "abcdefghijklmnopqrstuvwxyz", "1234567890"
    for k in letters + digits:
        yield k, (OPT, SHIFT)
    # evita Cmd+Opt+D/H/M/W/I (atalhos do macOS)
    for k in "".join(c for c in letters if c not in "dhmwi") + digits:
        yield k, (CMD, OPT)


def _build():
    keys, acts = {}, custom_actions()
    pool = _pool()
    for aid, _ in acts:
        k, mods = next(pool)
        keys[aid] = (k, mods)
    return keys


CUSTOM_KEYS = _build()                                   # id -> (tecla, modificadores)
SCRIPT_KEYS = {**DEFAULT, **{s: CUSTOM_KEYS[i] for i, s in custom_actions()}}


def key_name(key, mods):
    order = [MODNAME[m] for m in (CMD, OPT, SHIFT) if m in mods]
    return "+".join(order + [key.upper()])


def mapper_entries():
    """[(value, action, name)] para o mapeamento de teclado do VirtualDJ."""
    return [(key_name(*CUSTOM_KEYS[i]), s, f"VDJR {i}") for i, s in custom_actions()]
