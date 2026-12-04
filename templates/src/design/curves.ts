import { Easing, interpolate } from "remotion";

export type EasingFn = (t: number) => number;

export const CURVES = {
  pico: Easing.bezier(0.85, 0.0, 0.15, 1.0),
  picoSuave: Easing.bezier(0.68, 0.0, 0.32, 1.0),
  arranqueTardio: Easing.bezier(0.90, 0.0, 0.55, 1.0),
  freioLongo: Easing.bezier(0.12, 0.88, 0.20, 1.0),
  geoAllDay: Easing.bezier(0.76, 0.0, 0.24, 1.0),
  whipPan: Easing.bezier(0.92, 0.0, 0.08, 1.0),
  overshootPop: Easing.out(Easing.back(1.75)),
  exitAccel: Easing.bezier(0.55, 0.0, 0.92, 0.25),
} as const;

export const clamp = (
  frame: number,
  inputRange: readonly number[],
  outputRange: readonly number[],
  easing?: EasingFn,
): number => {
  return interpolate(frame, inputRange, outputRange, {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    ...(easing ? { easing } : {}),
  });
};

export interface SquashScale {
  scaleX: number;
  scaleY: number;
}

export const squashImpact = (
  frame: number,
  impactFrame: number,
): SquashScale => {
  const local = frame - impactFrame;
  if (local < 0 || local >= 12) {
    return { scaleX: 1, scaleY: 1 };
  }
  if (local <= 4) {
    return {
      scaleX: clamp(local, [0, 4], [1.07, 0.97], CURVES.picoSuave),
      scaleY: clamp(local, [0, 4], [0.935, 1.03], CURVES.picoSuave),
    };
  }
  return {
    scaleX: clamp(local, [4, 12], [0.97, 1], CURVES.freioLongo),
    scaleY: clamp(local, [4, 12], [1.03, 1], CURVES.freioLongo),
  };
};

export const anticipateScale = (
  frame: number,
  impactFrame: number,
): number => {
  if (frame < impactFrame - 3 || frame >= impactFrame) {
    return 1;
  }
  return clamp(
    frame,
    [impactFrame - 3, impactFrame - 1],
    [1, 0.955],
    CURVES.picoSuave,
  );
};
