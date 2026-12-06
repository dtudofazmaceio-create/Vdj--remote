"""Diagnóstico do modo teclado.

  python check_setup.py                    -> verifica mapeamento, permissão e VirtualDJ
  python check_setup.py press d1.volume.down 5   -> aperta a tecla 5x (veja o fader do Deck 1 descer)
IDs: d1.volume.up/down, d1.gain.*, d1.filter.*, d1.eq_high.*, d1.eq_mid.*, d1.eq_low.*, d1.pitch.*,
     d1.fx1 (liga/desliga efeito 1), d1.fx1.up/down, d1.jog.fwd/back, d1.keylock, d1.pfl, xf.up/down (e d2.*)
"""
import glob
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import keymap as km


def osa(script):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=8)
    return r.returncode, (r.stdout + r.stderr).strip()


if len(sys.argv) >= 3 and sys.argv[1] == "press":
    aid = sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    if aid not in km.CUSTOM_KEYS:
        sys.exit("ID desconhecido. Veja a lista no topo deste arquivo.")
    key, mods = km.CUSTOM_KEYS[aid]
    using = f" using {{{', '.join(mods)}}}"
    rc, out = osa('tell application "System Events"\n set frontmost of process "VirtualDJ" to true\n delay 0.5\n'
                  f' repeat {n} times\n  key code {km.KC[key]}{using}\n  delay 0.15\n end repeat\nend tell')
    print(f"Tecla {km.key_name(key, mods)} enviada {n}x." if rc == 0 else f"ERRO: {out}")
    sys.exit()

total = len(km.custom_actions())
print("1) Mapeamento de teclado do VirtualDJ")
folder = os.path.expanduser("~/Documents/VirtualDJ/Mappers")
files = [f for f in glob.glob(os.path.join(folder, "Keyboard*.xml")) if not f.endswith(".bak")]
if not files:
    print("  ✗ Nenhum mapeamento de teclado personalizado. Siga o README (seção 'Teclas extras').")
for f in files:
    try:
        n = sum(1 for m in ET.parse(f).getroot().findall("map") if m.get("name", "").startswith("VDJR"))
    except ET.ParseError:
        n = -1
    mark = "✓" if n == total else "✗"
    print(f"  {mark} {os.path.basename(f)}: {n}/{total} teclas do VDJ Remote" + ("" if n == total else "  -> rode: python install_mapper.py (VirtualDJ fechado)"))

print("2) Permissão de Acessibilidade (Terminal)")
rc, out = osa('tell application "System Events" to get name of first process whose frontmost is true')
print("  ✓ ok" if rc == 0 else f"  ✗ {out}\n  -> Ajustes do Sistema > Privacidade e Segurança > Acessibilidade > ative o Terminal")

print("3) VirtualDJ aberto?")
rc, out = osa('tell application "System Events" to (name of processes) contains "VirtualDJ"')
print("  ✓ sim" if out == "true" else "  ✗ não encontrado: abra o VirtualDJ")
print("\nPróximo passo: python check_setup.py press d1.volume.down 5   (o volume do Deck A deve descer)")
