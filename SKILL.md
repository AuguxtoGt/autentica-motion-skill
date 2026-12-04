---
name: autentica-motion
description: Use when creating, editing, or rendering Instagram Reels, Feed, or institutional motion graphics videos for Autentica Engenharia, or when the user invokes /autentica-motion.
---

# Autentica Motion (Padrao Oficial de Video)

## Visao Geral

Kit completo e portavel (Windows e macOS) para produzir videos de motion graphics da **Autentica Engenharia** (`@autenticaengenharia`) em Remotion + TypeScript. Estetica **Clean Tech Industrial**: fundo branco puro dominante (`#FFFFFF`), tipografia `Poppins` grafite (`#161922`) com termos-chave em laranja oficial (`#F16122` / `#DA3D1D`) em italico bold/black, cenas reais de robos industriais sem logos de terceiros e audio clean-tech sincronizado ao frame.

**Arquivos embutidos nesta skill (100% auto-suficiente, sem depender de pastas externas):**
- `./templates/`: `package.json`, `tsconfig.json`, `remotion.config.ts` (auto-detecta Chrome no Windows e macOS) e `src/` (`design/tokens.ts`, `design/curves.ts`, `components/*`).
- `./resources/`: logos oficiais em PNG transparente (`autentica-logo-positivo.png` e `autentica-simbolo-a.png`).
- `./scripts/generate_audio_template.py`: motor completo de trilha clean-tech `120 BPM` + SFX sincronizados ao frame (`48 kHz`, `-14 LUFS`, zero API paga).

## Identidade Rapida (Inviolavel)

| Elemento | Valor Oficial |
| :--- | :--- |
| Formato padrao | `1080x1920` (9:16 Reels), `30 fps`, zona segura 4:5 em `y = 285..1635`, base Reels `y <= 1590`, margem lateral `76px` |
| Cores | Fundo `#FFFFFF`, Laranja `#F16122`, Acento `#DA3D1D`, Grafite `#161922`, Apoio `#626262`, Grid `#ECEEF2`, Superficie `#F7F7F9` |
| Fonte unica | `@remotion/google-fonts/Poppins` normal (`400..900`) + italico (`600..900`), subset `latin`. Sempre `paddingRight: 10..22` em italico |
| Logos oficiais | Em `./resources/` com compensacao de bbox transparente via CSS (ver `brand-system.md`) |
| Audio padrao | Instrumental clean-tech `120 BPM` (estilo Apple/Braun) + SFX ao frame (`-14 LUFS`, `48 kHz`) + versao muda (`-an`) |

Guias detalhados:
- Setup de ambiente e instalacao automatica (Windows/macOS): [references/setup-windows-mac.md](./references/setup-windows-mac.md)
- Brand system, crop-boxes, curvas e Zero-Logo: [references/brand-system.md](./references/brand-system.md)
- Audio, look-check e render duplo `yuv420p/bt709`: [references/audio-and-render.md](./references/audio-and-render.md)

## Fluxo Obrigatorio de Producao

0. **Preflight de Ambiente (Obrigatorio em maquina nova):** verificar `node`, `ffmpeg`, `ffprobe`, `python` + `numpy` e Chrome. Se qualquer item faltar (especialmente `FFmpeg` ou `Python + NumPy` para gerar o audio), siga [references/setup-windows-mac.md](./references/setup-windows-mac.md) para instalar automaticamente no Windows (`winget` / `pip`) ou macOS (`brew`).
1. **Alinhar briefing curto (se faltar tema/copy/formato):** confirmar tema, copy principal, formato (`9:16` padrao com zona 4:5) e entrega dupla (`com-audio` e `sem-audio`, padrao da marca).
2. **Montar projeto Remotion a partir de `./templates/`:** copiar `./templates/*` para o projeto, copiar `./resources/*.png` para `public/assets/`, copiar `./scripts/generate_audio_template.py` para `scripts/generate_audio.py` e rodar `npm install`.
3. **Curadoria de videos de robos (Gate Zero-Logo):** buscar clipes reais limpos (Mixkit/Pexels/Pixabay/Pinterest), extrair folha de contato de 6 frames por clipe e **inspecionar visualmente com `read_file`**. Rejeitar qualquer clipe com logos de fabricantes terceiros (`KUKA`, `ABB`, `FANUC`, `UR`, `Yaskawa`, `Kawasaki`, `Comau`, `Mazak`, `Mitsubishi`) ou marcas d'agua. Normalizar em `30 fps`, `yuv420p`, `-an`.
4. **Coreografia e Ritmo de Leitura:**
   - **Frame 0 nunca vazio:** abrir com simbolo **"A"** laranja ou elemento editorial ja visivel.
   - **Proibido easing linear** em camera, janelas, textos e logos (usar apenas `CURVES` de `src/design/curves.ts`; linear so em barras/contadores mecanicos).
   - **Ritmo confortavel de leitura:** cenas com frase editorial devem durar **`3.0s a 3.8s`** (`90 a 114` frames), com entrada agil das palavras (`stagger` de `4 a 6` frames), deixando `1.5s a 2.0s` estaveis para leitura. Cenas heroicas puras (ex.: numero/marco central) devem manter fundo branco limpo sem recortes estaticos desnecessarios.
   - **Zero sobreposicao em midpoints:** concluir o movimento de saida/deslocamento do elemento anterior antes de entrar o proximo.
5. **Audio Master (`120 BPM`, `48 kHz`, `-14 LUFS`, `<= -1.0 dBTP`):** adaptar `scripts/generate_audio.py` aos timestamps exatos da nova timeline e validar via `ffprobe` e `volumedetect`. Ver [references/audio-and-render.md](./references/audio-and-render.md).
6. **Look-Check Visual Obrigatorio:** rodar `npx tsc --noEmit`, gerar folha de contato (`10 a 20` quadros cobrindo frame 0, midpoints e todas as cenas) e inspecionar com `read_file` ANTES do render completo. Corrigir qualquer colisao ou corte antes de renderizar.
7. **Entrega Dupla em `Downloads` + Preview no Chat:** renderizar MP4 final normalizado para **`yuv420p` TV-range `bt709` `+faststart`**, salvar **versao com audio** e **versao sem audio (`-an`, 0 streams de audio)** na pasta `Downloads` do usuario (`$env:USERPROFILE\Downloads` no Windows ou `$HOME/Downloads` no macOS), auditar com `ffprobe` e disponibilizar preview em artifact. Limpar temporarios quando o usuario aprovar.

## Regras Inegociaveis (Red Flags)

- **Proibido:** emojis, travessoes (em-dash ou en-dash), fontes serifadas, baloes/pilulas (eyebrows) acima dos titulos, CSS `transition`/`animation`, lens flare/glow generico, logos de concorrentes em robos e `git commit`/`push` automatico.
- **Nunca entregar `yuvj420p`:** converter sempre com `scale=in_range=full:out_range=tv:in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p` para manter o branco `#FFFFFF` fiel no Instagram Reels, Android e iOS.
