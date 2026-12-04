import React from "react";
import { useCurrentFrame } from "remotion";
import { COLORS, FONT_FAMILY } from "../design/tokens";
import { CURVES, anticipateScale, clamp, squashImpact } from "../design/curves";

export interface Odometer10kProps {
  startFrame: number;
  impactFrame: number;
  scaleMultiplier?: number;
}

const formatPtBrThousands = (value: number): string => {
  const safe = Math.max(0, Math.round(value));
  return `${Math.floor(safe / 1000)}.${String(safe % 1000).padStart(3, "0")}`;
};

const RING_BOX = 720;
const RING_CENTER = RING_BOX / 2;

export const Odometer10k: React.FC<Odometer10kProps> = ({
  startFrame,
  impactFrame,
  scaleMultiplier = 1,
}) => {
  const frame = useCurrentFrame();
  const isLocked = frame >= impactFrame;

  const enterOpacity = clamp(frame, [startFrame, startFrame + 5], [0, 1], CURVES.freioLongo);
  const countProgress = clamp(
    frame,
    [startFrame, Math.max(startFrame + 1, impactFrame - 1)],
    [0, 1],
    CURVES.arranqueTardio,
  );
  const currentCount = Math.min(9999, Math.round(9000 + countProgress * 999));

  const recoil = anticipateScale(frame, impactFrame);
  const popScale = clamp(frame, [impactFrame, impactFrame + 14], [0.92, 1], CURVES.overshootPop);
  const squash = squashImpact(frame, impactFrame);

  const ringActive = frame >= impactFrame && frame <= impactFrame + 22;
  const ringRadius = clamp(frame, [impactFrame, impactFrame + 22], [130, 340], CURVES.freioLongo);
  const ringOpacity = clamp(frame, [impactFrame, impactFrame + 22], [0.35, 0], CURVES.freioLongo);

  const lockedTransform = `scale(${scaleMultiplier}) scaleX(${popScale * squash.scaleX}) scaleY(${popScale * squash.scaleY})`;
  const countingTransform = `scale(${scaleMultiplier * recoil})`;

  return (
    <div
      style={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        minHeight: Math.round(204 * scaleMultiplier),
        opacity: enterOpacity,
      }}
    >
      {ringActive ? (
        <svg
          width={RING_BOX}
          height={RING_BOX}
          viewBox={`0 0 ${RING_BOX} ${RING_BOX}`}
          fill="none"
          style={{
            position: "absolute",
            left: "50%",
            top: "50%",
            transform: `translate(-50%, -50%) scale(${scaleMultiplier})`,
            pointerEvents: "none",
          }}
        >
          <circle
            cx={RING_CENTER}
            cy={RING_CENTER}
            r={ringRadius}
            stroke={COLORS.orange}
            strokeWidth={1.5}
            opacity={ringOpacity}
          />
        </svg>
      ) : null}

      {isLocked ? (
        <div
          style={{
            fontFamily: FONT_FAMILY,
            fontSize: 214,
            fontWeight: 900,
            fontStyle: "italic",
            lineHeight: 0.94,
            letterSpacing: "-0.04em",
            whiteSpace: "nowrap",
            padding: "0 28px",
            backgroundImage: `linear-gradient(135deg, ${COLORS.orange} 0%, ${COLORS.orangeDeep} 100%)`,
            WebkitBackgroundClip: "text",
            backgroundClip: "text",
            color: "transparent",
            WebkitTextFillColor: "transparent",
            transform: lockedTransform,
            transformOrigin: "center center",
          }}
        >
          10 MIL
        </div>
      ) : (
        <div
          style={{
            fontFamily: FONT_FAMILY,
            fontSize: 176,
            fontWeight: 900,
            fontStyle: "italic",
            fontVariantNumeric: "tabular-nums",
            lineHeight: 0.96,
            letterSpacing: "-0.03em",
            whiteSpace: "nowrap",
            padding: "0 20px",
            color: COLORS.orange,
            transform: countingTransform,
            transformOrigin: "center center",
          }}
        >
          {formatPtBrThousands(currentCount)}
        </div>
      )}
    </div>
  );
};
