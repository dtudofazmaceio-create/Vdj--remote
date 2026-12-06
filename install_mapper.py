"""Adiciona ao mapeamento de teclado do VirtualDJ as teclas extras usadas pelo VDJ Remote
(faders, EQ, efeitos, jog, keylock, PFL). Rode UMA vez, com o VirtualDJ FECHADO."""
import glob
import os
import shutil
import sys
import xml.etree.ElementTree as ET

from keymap import mapper_entries

HELP = """Nenhum mapeamento de teclado personalizado encontrado.
Crie um assim e rode este script de novo:
 1. VirtualDJ -> Configurações (engrenagem) -> aba CONTROLLERS -> selecione o Teclado.
 2. Escolha qualquer tecla livre, ex.: pressione F9, e digite a ação "pause". Salve.
 3. Feche o VirtualDJ e rode: python install_mapper.py"""

folder = os.path.expanduser("~/Documents/VirtualDJ/Mappers")
files = sorted(glob.glob(os.path.join(folder, "Keyboard*.xml")), key=os.path.getmtime, reverse=True)
files = [f for f in files if not f.endswith(".bak")]
if not files:
    print(HELP)
    sys.exit(1)

path = files[0]
shutil.copy(path, path + ".bak")
tree = ET.parse(path)
root = tree.getroot()
if root.tag != "mapper":
    sys.exit(f"Arquivo inesperado: {path}")
for m in list(root.findall("map")):
    if m.get("name", "").startswith("VDJR"):
        root.remove(m)
entries = mapper_entries()
for value, action, name in entries:
    ET.SubElement(root, "map", {"value": value, "action": action, "name": name})
tree.write(path, encoding="UTF-8", xml_declaration=True)
print(f"OK: {len(entries)} teclas adicionadas em:\n  {path}\n(backup: {path}.bak)")
print("Abra o VirtualDJ -> Configurações -> CONTROLLERS -> Teclado e selecione este mapeamento.")
