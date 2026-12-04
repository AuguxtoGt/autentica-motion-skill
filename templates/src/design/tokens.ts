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
export const TOTAL_FRAMES = 558;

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

export const SCENE_TIMING = {
  scene1: { from: 0, duration: 78 },
  scene2: { from: 78, duration: 90 },
  scene3: { from: 168, duration: 204 },
  scene4: { from: 372, duration: 96 },
  scene5: { from: 468, duration: 90 },
} as const;

export const ASSETS = {
  logoPositivo: "assets/autentica-logo-positivo.png",
  simboloA: "assets/autentica-simbolo-a.png",
  orvionHero: "assets/orvion-hero.png",
  orvion2: "assets/orvion-2.png",
  orvionAlt: "assets/orvion-alt.png",
  clip1: "clips/robot-1.mp4",
  clip2: "clips/robot-2.mp4",
  clip3: "clips/robot-3.mp4",
  audioMaster: "audio/autentica-10k-master.wav",
} as const;
