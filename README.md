# VDJ Remote

Controladora virtual para o **VirtualDJ no Mac**, usada pelo **iPad** (ou qualquer navegador na mesma rede Wi-Fi).
Layout inspirado no VirtualDJ: Deck A (azul) · Mixer · Deck B (laranja).

## Sem licença Pro: modo teclado
Sem o plugin Network Control (exige Pro), o servidor usa os **atalhos padrão do VirtualDJ** (mapeamento "VirtualDJ Default"). É automático: se o plugin não responder, entra em modo teclado (ou force com `VDJ_MODE=keys`).
- Funciona: Play, Cue, Sync, Loop (½, on/off, ×2), 8 pads/hot cues, crossfader (◀ A / B ▶), carregar nos decks, navegar na lista.
- **Não** funciona: faders, EQ, knobs, pitch, keylock, PFL e a sincronização de estado (o iPad não vê faixa/BPM).
- Permissões no Mac: Ajustes → Privacidade e Segurança → **Acessibilidade** → adicione o **Terminal** (e permita controlar "System Events" se pedir).
- Deixe o VirtualDJ aberto e no mapeamento de teclado padrão. Os pads seguem a página de pads escolhida no VDJ (use a de Hot Cues).
- A lista de navegação (▲▼) precisa estar com foco na lista de músicas (tecla Tab alterna).

## Sincronização (dois sentidos, só com o plugin / Pro)
- **iPad → VirtualDJ:** cada toque vira um comando de script (`/execute`).
- **VirtualDJ → iPad:** o servidor consulta o estado (`/query`) e envia ao iPad por SSE: play, faixa, artista, BPM, progresso, volume, pitch, EQ, loop, keylock, PFL e crossfader. Se alguém mexer no VirtualDJ ou em outra controladora, o iPad acompanha.
- Enquanto você mexe num fader/knob, o valor vindo do VDJ é ignorado por ~1 s para não "brigar" com o dedo.
- Se algum campo não atualizar, veja a resposta bruta: `http://IP:8080/api/debug?script=deck 1 play`.

## Como funciona
Mac (Python/Flask) → Network Control Plugin do VirtualDJ (HTTP, comandos de script).
iPad → abre a interface web servida pelo Mac.

## Instalação (Mac)
```bash
git clone <seu-repo> && cd vdj-remote
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python server.py
```
O terminal mostrará o endereço, ex.: `http://192.168.0.10:8080`.

## No VirtualDJ
Requer VirtualDJ 2023 ou mais novo e licença **Pro**.
1. Config (engrenagem) → **Extensions** → **Effects** → **Other** → instale **Network Control**.
2. No painel **Master**, abra o menu *Master Effect* → categoria **Auto-Start** → ative **Network Control**.
3. Clique na **engrenagem** do plugin para ver/ajustar a porta e a senha (opcional).
Se mudou porta ou senha: `VDJ_PORT=... VDJ_PASSWORD=... python server.py`.

## No iPad
1. Safari → abra o endereço mostrado no Mac.
2. Compartilhar → **Adicionar à Tela de Início**. Abre em tela cheia, como app.
3. Gire para paisagem.

## Controles
Play/Cue, Sync, Keylock, PFL, Pitch, 4 loops + toggle, 8 hot cues, Gain/Filtro/EQ (3 bandas), Volume, Crossfader, navegação no browser e carregar faixa nos decks. Toque duplo num knob/fader volta ao centro.

## Personalizar
Cada botão envia um script do VirtualDJ (ex.: `deck 1 play_pause`). Edite `static/index.html` para trocar comandos.

## Variáveis
`VDJ_HOST` (127.0.0.1) · `VDJ_PORT` (80) · `VDJ_PASSWORD` · `WEB_PORT` (8080)
