# Brand System, Curvas e Curadoria Zero-Logo (Autentica Engenharia)

## 1. Design Tokens Oficiais (`src/design/tokens.ts`)

```ts
import { loadFont } from "@remotion/google-fonts/Poppins";

const poppinsNormal = loadFont("normal", {
  weights: ["400", "500", "600", "700", "800", "900"],
  subsets: ["latin"],
});

loadFont("italic", {
  weights: ["600", "700", "800", "900"],
  subsets: ["latin"],
});

export const FONT_FAMILY = poppinsNormal.fontFamily;
export const WIDTH = 1080;
export const HEIGHT = 1920;
export const FPS = 30;

export const COLORS = {
  bg: "#FFFFFF",
  surface: "#F7F7F9",
  surfaceWarm: "#FFF6F2",
  gridLine: "#ECEEF2",
  orange: "#F16122",
  orangeDeep: "#DA3D1D",
  orangeSoft: "rgba(241, 97, 34, 0.14)",
  ink: "#161922",
  inkPure: "#0D0F14",
  muted: "#626262",
} as const;

export const SAFE = {
  x: 76,
  top45: 285,
  bottom45: 1635,
  reelsBottom: 1590,
  reelsRight: 112,
} as const;
```

### Regras Tipograficas
- **Hierarquia:** Titulos em `#161922` (`700`/`800`, `letterSpacing: "-0.03em"`), termos-chave de impacto em `#F16122` (`800`/`900` **Italic** com `paddingRight: 10..22` para evitar recorte do italico), apoio em `#626262` (`400`/`500`).
- **Gradiente heroico (numeros/marcos):** `linear-gradient(135deg, #F16122 0%, #DA3D1D 100%)` com `WebkitBackgroundClip: "text"`, `color: "transparent"`.
- **Assinatura grafica da marca:** Canto diagonal laranja `#F16122` no topo direito (com filete paralelo de opacidade `0.24`), seta minimalista SVG `ArrowMark`, grid arquitetonico super sutil `TechGrid` (`#ECEEF2`, cruzetas `#D8DCE5`, opacidade `0.28..0.50`) e cantoneiras tecnicas `2.5px` laranja em `MediaFrame`.

---

## 2. Logos Oficiais e Compensacao de Margem Transparente

Os arquivos oficiais ja ficam salvos localmente em `../resources/` (e tem backup remoto no site oficial):

| Asset | Arquivo em `resources/` | URL Remota Oficial | Dimensoes | BBox Util (`left, top, w, h`) |
| :--- | :--- | :--- | :--- | :--- |
| Logo horizontal positiva | `autentica-logo-positivo.png` | `https://autenticaengenharia.com/wp-content/uploads/2025/08/AUTENTICA_LOGO_MARCA_POSITIVO_%C2%AE.png` | `822x312` | `(113, 88, 613, 137)` |
| Simbolo "A" isolado | `autentica-simbolo-a.png` | `https://autenticaengenharia.com/wp-content/uploads/2025/12/AUTENTICA_MARCA_F_CINZA_%C2%AE.png` | `1538x1538` | `(296, 335, 1053, 868)` |

### Formula de Crop Otico (sem editar o PNG)
Para renderizar com largura visual exata `displayWidth` sem espaco transparente sobrando:
- `ratio = displayWidth / cropW`
- Container: `position: "relative"`, `width: displayWidth`, `height: Math.round(cropH * ratio)`, `overflow: "hidden"`
- `<Img>`: `position: "absolute"`, `left: -cropLeft * ratio`, `top: -cropTop * ratio`, `width: naturalW * ratio`, `height: naturalH * ratio`, `maxWidth: "none"`

---

## 3. Editor de Curvas (`src/design/curves.ts`)

| Preset | Formula Remotion | Uso na Autentica |
| :--- | :--- | :--- |
| `pico` | `Easing.bezier(0.85, 0.0, 0.15, 1.0)` | Abertura/subida do simbolo "A", zooms heroicos |
| `picoSuave` | `Easing.bezier(0.68, 0.0, 0.32, 1.0)` | Ken Burns continuo (`1.03 -> 1.10`), respiracao sutil em holds |
| `arranqueTardio` | `Easing.bezier(0.90, 0.0, 0.55, 1.0)` | Contadores e odometros segurando tensao antes do impacto |
| `freioLongo` | `Easing.bezier(0.12, 0.88, 0.20, 1.0)` | Entrada padrao de textos mascarados, `MediaFrame`, setas e logo final |
| `geoAllDay` | `Easing.bezier(0.76, 0.0, 0.24, 1.0)` | Deslocamentos estruturais de blocos |
| `whipPan` | `Easing.bezier(0.92, 0.0, 0.08, 1.0)` | `DiagonalWipe` de `14 frames` cruzando cortes entre cenas |
| `overshootPop` | `Easing.out(Easing.back(1.75))` | Travamento tatil de numeros/marcos principais |
| `exitAccel` | `Easing.bezier(0.55, 0.0, 0.92, 0.25)` | Saida limpa de subcenas antes de cortes internos |

Combinar impacto heroico com `anticipateScale` (3 frames de recuo para `0.955`) + `squashImpact` (12 frames preservando area `scaleX * scaleY ~ 1`: `1.07/0.935 -> 0.97/1.03 -> 1/1`).

---

## 4. Curadoria de Clipes de Robos e Gate Zero-Logo

### Regras Obrigatorias
1. **Zero logos de terceiros:** descartar imediatamente qualquer trecho que mostre `KUKA`, `ABB`, `FANUC`, `Universal Robots`, `Yaskawa`, `Kawasaki`, `Comau`, `Mazak`, `Mitsubishi` ou marcas d'agua (`Shutterstock`, `Getty`, `iStock`, overlays `1x/2x`).
2. **Estetica compativel:** priorizar iluminacao branca/limpa, metal escovado/aco inox ou bracos laranja industrial que conversem com `#FFFFFF` e `#F16122`. Evitar ambientes escuros/sujos ou baixa resolucao.
3. **Auditoria visual obrigatoria:** extrair 6 frames espacados de cada candidato em uma contact sheet e inspecionar com `read_file` antes de aprovar:
   ```bash
   ffmpeg -y -i <raw> -vf "fps=1.2,scale=640:-2,tile=3x2:margin=6:padding=6:color=0x161922" -frames:v 1 audit_<nome>.jpg -loglevel error
   ```
4. **Normalizacao FFmpeg para `public/clips/`:**
   ```bash
   ffmpeg -y -ss <start> -t 5.0 -i <raw> \
     -vf "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,eq=contrast=1.06:brightness=0.03:saturation=1.06,unsharp=3:3:0.35" \
     -r 30 -c:v libx264 -crf 18 -pix_fmt yuv420p -an -movflags +faststart public/clips/robot-N.mp4
   ```
5. **Componentes base prontos na skill:** toda a biblioteca de componentes (`TechGrid`, `BrandHeader`, `MediaFrame`, `DiagonalWipe`, `ArrowMark`, `Odometer10k`) ja esta embutida em `../templates/src/` para copia imediata em qualquer computador.

### Contrato de Ritmo e Composicao
- **Duracao alvo padrao (Reels):** `15s a 22s` (`450 a 660` frames a `30 fps`), divididos em `4 a 6` cenas com troca de ritmo/enquadramento a cada `2.6s a 3.8s`.
- Alternar posicao do `MediaFrame` (`928x650..675`, `borderRadius: 24`, `accentCorner: true`) entre cenas consecutivas (video em cima / texto embaixo -> texto em cima / video embaixo) para evitar monotonia visual.
- Para fundo atmosferico editorial (como em cenas de gratidao/manifesto): `<Video>` na metade inferior com `opacity <= 0.48`, `filter: "brightness(1.12) contrast(0.95)"` e gradiente vertical `#FFFFFF` cobrindo 100% da area do texto.
- Nao inserir fotos estaticas recortadas abaixo de headlines heroicas limpas salvo pedido explicito do usuario.
