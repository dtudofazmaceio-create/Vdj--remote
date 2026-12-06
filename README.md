# VDJ Remote

Controladora virtual para o **VirtualDJ no Mac**, usada pelo **iPad** (ou qualquer navegador na mesma rede Wi-Fi).
Layout inspirado no VirtualDJ: Deck A (azul) · Mixer · Deck B (laranja).

## Sem licença Pro: modo teclado completo
Sem o plugin Network Control (exige Pro), o servidor entra em **modo teclado** (automático, ou force com `VDJ_MODE=keys`):
o iPad manda o toque ao Mac e o Mac pressiona uma tecla no VirtualDJ.

**1. Atalhos padrão** (já existem no VirtualDJ): play, cue, sync, loop (½, on/off, ×2), 8 pads/hot cues, crossfader ◀ A / B ▶, carregar faixa, navegar na lista.

**2. Teclas extras** (faders, EQ, gain, filtro, pitch, efeitos, jog, keylock, PFL, crossfader): precisam ser adicionadas ao mapeamento de teclado do VirtualDJ. Com o VirtualDJ **fechado**:
```bash
python install_mapper.py
```
Se o script disser que não achou um mapeamento personalizado: VirtualDJ → Configurações → CONTROLLERS → Teclado → mapeie qualquer tecla livre (ex.: F9 → `pause`), salve, feche o VirtualDJ e rode de novo. Depois abra o VirtualDJ e confira em CONTROLLERS → Teclado se o mapeamento personalizado está selecionado.
O script faz backup (`.bak`) e pode ser rodado várias vezes. Essas teclas são `ALT+SHIFT+letra/número` e `CTRL+ALT+letra/número` (no Mac, CTRL = Command, ALT = Option).

**Se só Play/Cue funcionam** (as teclas extras não): rode `python check_setup.py`. Ele mostra se o mapeamento foi instalado, se a Acessibilidade está liberada e se o VirtualDJ está aberto. Depois teste um controle isolado: `python check_setup.py press d1.volume.down 5` (o volume do Deck A deve descer). Se não descer, o VirtualDJ não reconhece a tecla: abra CONTROLLERS → Teclado, clique em *Key learn*, aperte Option+Shift+B e veja se aparece `ALT+SHIFT+B`.

**3. Como os controles contínuos funcionam:** o teclado só dá "passos" (±5% volume/EQ/gain/filtro, ±0,5% pitch, ±10% profundidade do efeito). O servidor lembra a posição que ele mesmo enviou e calcula quantos passos faltam. **Não há retorno do VirtualDJ:** se você mexer no VirtualDJ direto, o iPad não vê. Toque duplo num knob volta ao centro (calculado pelo servidor).
**Jog:** gire o disco no iPad; vira passos de 3% de volta (≈ 10 por segundo). Serve para ajuste fino/busca, não para scratch.
**Efeitos:** os 3 botões seguem a ordem dos slots do deck no VirtualDJ (ajuste os nomes em `FX` no `static/index.html`). Os botões − / + mudam o 1º parâmetro do efeito.
- Permissões no Mac: Ajustes → Privacidade e Segurança → **Acessibilidade** → adicione o **Terminal**.
- Deixe o VirtualDJ aberto. Os pads seguem a página de pads escolhida no VDJ (use a de Hot Cues).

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
