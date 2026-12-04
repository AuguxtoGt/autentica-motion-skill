# Autentica Motion Skill (`/autentica-motion`)

Skill oficial do **Antigravity** para criar videos de motion graphics (Reels, Feed e institucionais) no padrao visual, ritmico e sonoro da **Autentica Engenharia** (`@autenticaengenharia`).

## O que vem dentro desta skill
- **Identidade visual completa (`references/brand-system.md`):** paleta HEX oficial (`#FFFFFF`, `#F16122`, `#DA3D1D`, `#161922`, `#626262`), tipografia unica `Poppins` (normal + bold/black italico), zonas seguras 9:16 + 4:5, Editor de Curvas e protocolo obrigatorio Zero-Logo para clipes de robos.
- **Logos oficiais embutidas (`resources/`):** `autentica-logo-positivo.png` e `autentica-simbolo-a.png` prontas em PNG transparente (com formula de recorte otico exata).
- **Templates Remotion prontos (`templates/`):** `package.json`, `tsconfig.json`, `remotion.config.ts` (multiplataforma Windows + macOS), `tokens.ts`, `curves.ts` e todos os componentes base (`TechGrid`, `BrandHeader`, `MediaFrame`, `DiagonalWipe`, `ArrowMark`, `Odometer10k`).
- **Motor de audio clean-tech (`scripts/generate_audio_template.py`):** gera trilha instrumental `120 BPM` estilo Apple/Braun + sound design sincronizado ao frame e masterizado em `-14 LUFS` / `48 kHz` (sem API paga).
- **Auto-setup de ambiente (`references/setup-windows-mac.md`):** se o seu computador nao tiver `Node.js`, `FFmpeg`, `Python + NumPy` ou `Chrome`, o agente detecta e instala automaticamente antes de renderizar.

---

## Como instalar no Antigravity (Windows)

### Opcao 1 (Mais facil: peca para o proprio Antigravity instalar)
Abra o Antigravity e mande esta mensagem colando o link deste repositorio:

> Instale esta skill globalmente no meu Antigravity clonando o repositorio `https://github.com/AuguxtoGt/autentica-motion-skill.git` em `%USERPROFILE%\.gemini\config\skills\autentica-motion`.

### Opcao 2 (1 comando no PowerShell)
Abra o **PowerShell** no Windows e rode:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.gemini\config\skills" | Out-Null
git clone https://github.com/AuguxtoGt/autentica-motion-skill.git "$env:USERPROFILE\.gemini\config\skills\autentica-motion"
```

*(Opcional: se tambem usar Claude Code / Codex, copie ou crie um link da mesma pasta em `$env:USERPROFILE\.agents\skills\autentica-motion`.)*

---

## Como instalar no Antigravity (macOS)

```bash
mkdir -p ~/.gemini/config/skills
git clone https://github.com/AuguxtoGt/autentica-motion-skill.git ~/.gemini/config/skills/autentica-motion
ln -sfn ~/.gemini/config/skills/autentica-motion ~/.agents/skills/autentica-motion
```

---

## Como usar depois de instalar

Abra uma conversa nova no Antigravity dentro da pasta onde voce quer salvar o projeto do video e digite `/autentica-motion` junto com o briefing. Exemplos:

- `/autentica-motion Crie um Reels de 18s divulgando o novo robo colaborativo de paletizacao Orvion, com versao com audio e sem audio na minha pasta Downloads.`
- `/autentica-motion Crie um motion de case mostrando integracao de celula robotizada de solda, mantendo o padrao branco e laranja e clipes de robos sem logos de terceiros.`
- `/autentica-motion Crie um video curto institucional comemorando 17 anos da Autentica Engenharia.`

O agente vai automaticamente:
1. Conferir se `Node.js`, `FFmpeg`, `Python + NumPy` e `Chrome` estao prontos (e instalar o que faltar).
2. Copiar os templates da marca, logos oficiais e motor de audio para o projeto.
3. Buscar e auditar clipes reais de robos garantindo **zero logos de marcas terceiras**.
4. Fazer look-check visual antes do render final.
5. Entregar as duas versoes finais (`-com-audio.mp4` e `-sem-audio.mp4`) em `Downloads` e no player do chat.

---

## Pre-requisitos (instalados automaticamente pela skill se faltarem)
- **Node.js 20+ (LTS)** (Remotion)
- **FFmpeg + FFprobe** (clipes, masterizacao `-14 LUFS` e exportacao `yuv420p/bt709`)
- **Python 3.10+ e NumPy** (sintese de trilha e sound design em `scripts/generate_audio_template.py`)
- **Google Chrome** (renderizacao do Remotion)
