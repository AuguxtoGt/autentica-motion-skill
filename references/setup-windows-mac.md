# Setup de Ambiente e Auto-Instalacao (Windows e macOS)

Antes de gerar audio ou renderizar qualquer video em uma maquina nova, execute este preflight. Se alguma ferramenta faltar, instale automaticamente (com o comando certo para o sistema operacional) antes de prosseguir.

## 1. Preflight Rapido

### Windows (PowerShell)
```powershell
node -v
npm -v
ffmpeg -version | Select-Object -First 1
ffprobe -version | Select-Object -First 1
python --version
python -c "import numpy; print('numpy', numpy.__version__)"
```
*(Se `python` nao responder, teste `py -3 --version` e `py -3 -c "import numpy; print(numpy.__version__)"`.)*

### macOS (zsh/bash)
```bash
node -v && npm -v && ffmpeg -version | head -n 1 && ffprobe -version | head -n 1
python3 --version && python3 -c "import numpy; print('numpy', numpy.__version__)"
```

---

## 2. O Que Cada Ferramenta Faz e Como Instalar Se Faltar

| Ferramenta | Para que serve neste fluxo | Instalar no Windows (PowerShell) | Instalar no macOS |
| :--- | :--- | :--- | :--- |
| **Node.js 20+ (LTS)** | Roda o Remotion (React + TypeScript) para renderizar quadros e videos | `winget install -e --id OpenJS.NodeJS.LTS` | `brew install node` |
| **FFmpeg + FFprobe** | Normaliza clipes de robos (Zero-Logo), masteriza audio em `-14 LUFS`, monta folhas de look-check e gera MP4 final `yuv420p/bt709` + versao muda (`-an`) | `winget install -e --id Gyan.FFmpeg` | `brew install ffmpeg` |
| **Python 3.10+ e NumPy** | Executa `scripts/generate_audio_template.py` para sintetizar a trilha instrumental clean-tech `120 BPM` + SFX sincronizados ao frame (zero API paga) | `winget install -e --id Python.Python.3.12` e depois `python -m pip install --upgrade numpy` | `brew install python@3.11` e depois `python3.11 -m pip install numpy` (ou `uv run --with numpy`) |
| **Google Chrome** | Usado pelo Remotion em modo `chrome-for-testing` (evita timeout de `requestAnimationFrame` no macOS ARM64 e garante estabilidade no Windows) | `winget install -e --id Google.Chrome` | `brew install --cask google-chrome` |

### Dica Critica no Windows (Atualizar PATH sem reiniciar)
Depois de instalar `Node.js`, `FFmpeg` ou `Python` via `winget` no Windows, recarregue o `PATH` na sessao atual do PowerShell antes de testar de novo:
```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
```

### Alternativa Rapida para Python/NumPy com `uv` (Zero conflito de ambiente)
Se `uv` estiver instalado (Windows ou macOS), voce pode rodar o motor de audio diretamente sem precisar instalar `numpy` globalmente:
```bash
uv run --with numpy python scripts/generate_audio.py
```

### Fallback de Audio (caso o computador nao permita instalar Python/NumPy)
Se por alguma restricao corporativa nao for possivel instalar Python + NumPy na maquina:
1. Avise o usuario que a sintese musical completa em Python requer `Python 3.10+` + `numpy`.
2. Como plano B imediato (usando apenas `FFmpeg` + arquivos baixados), baixe uma trilha instrumental clean-tech livre de direitos + os SFX oficiais da Remotion (`whoosh.wav`, `whip.wav`, `switch.wav`) e mixe com `ffmpeg -filter_complex amix` + `loudnorm=I=-14:TP=-1.1:LRA=8`.
3. Sempre gere mesmo assim a versao sem audio (`-an`), que nao depende de Python.

---

## 3. Como Inicializar um Novo Projeto a Partir desta Skill

A partir de qualquer pasta nova de projeto:
1. Copie `templates/package.json`, `templates/tsconfig.json`, `templates/remotion.config.ts` e toda a pasta `templates/src/` para o novo projeto.
2. Copie `resources/autentica-logo-positivo.png` e `resources/autentica-simbolo-a.png` para `public/assets/`.
3. Copie `scripts/generate_audio_template.py` para `scripts/generate_audio.py` e adapte os timestamps para a nova timeline.
4. Rode `npm install` (instala `remotion`, `@remotion/cli`, `@remotion/media`, `@remotion/google-fonts`, `react`, `typescript`).
5. Crie as novas cenas em `src/scenes/`, registre as 2 composicoes (`ComAudio` e `SemAudio`) em `src/Root.tsx` e siga o fluxo do `SKILL.md`.
