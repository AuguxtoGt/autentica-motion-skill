# Motor de Audio Clean-Tech, Config Remotion e Pipeline de Render (Windows e macOS)

## 1. Especificacao de Audio Clean-Tech (`public/audio/`)

- **Estetica:** Apple Keynote / Braun Clean Tech (nunca EDM brega, nunca 8-bit/chiptune, nunca apitos agudos).
- **Parametros de master:** `48000 Hz`, `2 canais` (stereo com sub-bass mono `< 125 Hz`), duracao exata igual a `TOTAL_FRAMES / 30`, `-14.0 LUFS` (`+/- 0.8 LU`), true peak `<= -1.0 dBTP`, `0` amostras clipadas, fade-out `hsin` nos ultimos `0.15s`.
- **Andamento e tonalidade de referencia:** `120 BPM` (`0.500s` por beat = `15 frames` @ `30 fps`), **La Maior / Fa# menor** com acordes abertos (`add9`, `maj9`, `sus4`), felt-plucks com ping-pong delay (`375 ms`), reverb stereo plate/hall e sidechain limpo no kick/sub-impacto.
- **Sound Design sincronizado ao frame:**
  - Combinar sintese DSP limpa em Python (`NumPy`) com camadas filtradas da biblioteca oficial Remotion (`https://remotion.media/whoosh.wav`, `https://remotion.media/whip.wav`, `https://remotion.media/switch.wav`, evitando `ding.wav` metalico).
  - Mapear cada transicao (`DiagonalWipe`), tick mecanico de contador, sub-impacto do climax, micro-cliques de palavras em sequencia e chime harmonico quente no pouso da logo final.
- **Script pronto embutido na skill:** `../scripts/generate_audio_template.py` (masterizacao 2-pass `ffmpeg loudnorm=I=-14:TP=-1.1:LRA=8:linear=true`). Copie para `scripts/generate_audio.py`, ajuste `DURATION`, `chord_plan`, `drop_motif`, `bass_events`, `hard_kicks` e os timestamps de `sfx_bus`, e rode:
  - **Windows:** `python scripts/generate_audio.py` (ou `py -3 scripts/generate_audio.py` / `uv run --with numpy python scripts/generate_audio.py`)
  - **macOS:** `python3 scripts/generate_audio.py` (ou `uv run --with numpy python scripts/generate_audio.py`)
  - Se `Python`, `NumPy` ou `FFmpeg` nao estiverem instalados na maquina, execute primeiro o guia [setup-windows-mac.md](./setup-windows-mac.md).

---

## 2. Configuracao Multiplataforma do Remotion (`remotion.config.ts`)

Use diretamente `../templates/remotion.config.ts`: ele detecta automaticamente o Google Chrome local no **Windows** (`Program Files` / `LocalAppData`) e no **macOS** (`/Applications/Google Chrome.app/...`), ativando `chrome-for-testing` (o que evita timeouts de `requestAnimationFrame` do `chrome-headless-shell` no macOS ARM64 e garante estabilidade no Windows).

Registre sempre **duas composicoes** no `src/Root.tsx` compartilhando a mesma arvore visual via prop `withAudio: boolean`:
- `<Nome>ComAudio` (`defaultProps={{ withAudio: true }}`)
- `<Nome>SemAudio` (`defaultProps={{ withAudio: false }}`)

---

## 3. Look-Check Visual Obrigatorio (Antes do Render Final)

Sempre faca bundle uma vez e renderize `10 a 20` quadros cobrindo `frame 0`, todos os midpoints de transicao e pontos de leitura de cada cena.

### Windows (PowerShell)
```powershell
npx tsc --noEmit
$SCRATCH = Join-Path $env:TEMP "autentica-lookcheck"
Remove-Item -Recurse -Force $SCRATCH -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$SCRATCH\stills" | Out-Null
npx remotion bundle src/index.ts --out-dir "$SCRATCH\bundle" --log=error
$frames = @(0, 18, 42, 75, 118, 145, 195, 265, 288, 355, 420, 520)
foreach ($f in $frames) {
  $fp = "{0:D3}" -f $f
  npx remotion still "$SCRATCH\bundle" <CompSemAudio> "$SCRATCH\stills\f_$fp.jpg" --frame=$f --scale=0.5 --image-format=jpeg --jpeg-quality=88 --log=error
}
ffmpeg -y -framerate 1 -i "$SCRATCH\stills\f_%03d.jpg" -vf "scale=360:640,tile=4x3:margin=8:padding=8:color=0x161922" "$SCRATCH\lookcheck-sheet.jpg" -loglevel error
```
*(No Windows, se os arquivos tiverem numeros nao sequenciais como `f_000`, `f_018`, use uma lista `concat` ou renomeie para `s_01.jpg..s_12.jpg` antes de passar ao `ffmpeg -i s_%02d.jpg`.)*

### macOS (zsh/bash)
```bash
npx tsc --noEmit
npx remotion bundle src/index.ts --out-dir "$SCRATCH/bundle" --log=error
FRAMES=(0 18 42 75 118 145 195 265 288 355 420 520)
i=0
for f in "${FRAMES[@]}"; do
  fp=$(printf "%03d" "$f")
  npx remotion still "$SCRATCH/bundle" <CompSemAudio> "$SCRATCH/stills/f_${fp}.jpg" \
    --frame="$f" --scale=0.5 --image-format=jpeg --jpeg-quality=88 --log=error &
  i=$((i+1)); if (( i % 4 == 0 )); then wait; fi
done; wait
ffmpeg -y -pattern_type glob -i "$SCRATCH/stills/f_*.jpg" \
  -vf "scale=360:640,tile=4x3:margin=8:padding=8:color=0x161922" \
  "$SCRATCH/lookcheck-sheet.jpg" -loglevel error
```

Inspecione `lookcheck-sheet.jpg` com `read_file`. Reprove e ajuste antes do render se detectar:
- Frame 0 em branco vazio.
- Colisao ou sobreposicao de elementos em midpoints de transicao.
- Texto italico cortado na borda direita ou invadindo a base do Reels (`y > 1590`).
- Qualquer logo de terceiro visivel em clipe de robo.

---

## 4. Render Duplo na Pasta `Downloads` (`yuv420p` TV-Range `bt709`)

`Config.setVideoImageFormat("jpeg")` gera `yuvj420p` (full-range), que pode alterar o branco `#FFFFFF` no iOS/Instagram. Sempre normalize com FFmpeg para **`yuv420p` TV-range `bt709` `+faststart`** e gere a versao muda com `-an` (0 streams de audio):

### Windows (PowerShell)
```powershell
$OUT_BASE = "<slug-do-video>"
$DOWNLOADS = Join-Path $env:USERPROFILE "Downloads"

npx remotion render "$SCRATCH\bundle" <CompComAudio> "$SCRATCH\$OUT_BASE-raw.mp4" --codec=h264 --pixel-format=yuv420p --crf=17 --audio-codec=aac --audio-bitrate=192k

ffmpeg -y -i "$SCRATCH\$OUT_BASE-raw.mp4" -vf "scale=in_range=full:out_range=tv:in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a copy -movflags +faststart "$DOWNLOADS\$OUT_BASE-com-audio.mp4" -loglevel error

ffmpeg -y -i "$DOWNLOADS\$OUT_BASE-com-audio.mp4" -c:v copy -an -movflags +faststart "$DOWNLOADS\$OUT_BASE-sem-audio.mp4" -loglevel error
```

### macOS (zsh/bash)
```bash
OUT_BASE="<slug-do-video>"

npx remotion render "$SCRATCH/bundle" <CompComAudio> "$SCRATCH/${OUT_BASE}-raw.mp4" \
  --codec=h264 --pixel-format=yuv420p --crf=17 --audio-codec=aac --audio-bitrate=192k

ffmpeg -y -i "$SCRATCH/${OUT_BASE}-raw.mp4" \
  -vf "scale=in_range=full:out_range=tv:in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p" \
  -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
  -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a copy -movflags +faststart "$HOME/Downloads/${OUT_BASE}-com-audio.mp4" -loglevel error

ffmpeg -y -i "$HOME/Downloads/${OUT_BASE}-com-audio.mp4" \
  -c:v copy -an -movflags +faststart \
  "$HOME/Downloads/${OUT_BASE}-sem-audio.mp4" -loglevel error
```

### Auditoria Tecnica Final Obrigatoria
Rodar nos dois arquivos de `Downloads`:
```bash
ffprobe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_range,color_space,sample_rate,channels -of compact "<path>-com-audio.mp4"
ffmpeg -i "<path>-com-audio.mp4" -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume"
ffprobe -v error -show_entries format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_range,color_space -of compact "<path>-sem-audio.mp4"
```
Confirmar:
- Ambos: `1080x1920`, `30/1 fps`, `h264`, `pix_fmt=yuv420p`, `color_range=tv`, `color_space=bt709`.
- `com-audio.mp4`: stream `aac` `48000 Hz`, `2` canais, `max_volume <= -1.0 dB`.
- `sem-audio.mp4`: exatamente `1` stream (`video`), **0 streams de audio**.

### Entrega no Chat e Limpeza
- Copie as versoes finais para `<artifactDir>` (usando sufixo `-v2`, `-v3` em revisoes para evitar cache do player) e crie/atualize um artifact `UserFacing: true` incorporando ambos com `![titulo](/caminho/absoluto.mp4)` + links clicaveis para a pasta `Downloads`.
- Quando o usuario aprovar e pedir limpeza, remova `$SCRATCH`, caches temporarios (`autentica_remotion_sfx` em TEMP), pasta duplicada `out/` e `node_modules/.remotion`, preservando os MP4 finais em `Downloads` e o codigo-fonte editavel.
