import React from "react";
import { Video } from "@remotion/media";
import { staticFile, useCurrentFrame } from "remotion";
import { COLORS } from "../design/tokens";
import { CURVES, clamp } from "../design/curves";

export type RevealDirection = "up" | "left" | "right" | "scale";

export interface MediaFrameProps {
  src: string;
  width: number;
  height: number;
  enterFrame?: number;
  revealDirection?: RevealDirection;
  trimBefore?: number;
  playbackRate?: number;
  borderRadius?: number;
  zoomFrom?: number;
  zoomTo?: number;
  accentCorner?: boolean;
  style?: React.CSSProperties;
}

const getRevealStyle = (
  dir: RevealDirection,
  p: number,
  r: number,
): { clipPath: string; transform: string } => {
  const hide = (1 - p) * 100;
  if (dir === "left") {
    return { clipPath: `inset(0% ${hide}% 0% 0% round ${r}px)`, transform: `translateX(${-(1 - p) * 24}px)` };
  }
  if (dir === "right") {
    return { clipPath: `inset(0% 0% 0% ${hide}% round ${r}px)`, transform: `translateX(${(1 - p) * 24}px)` };
  }
  if (dir === "scale") {
    const pad = (1 - p) * 16;
    return { clipPath: `inset(${pad}% ${pad}% ${pad}% ${pad}% round ${r}px)`, transform: `scale(${0.93 + p * 0.07})` };
  }
  return { clipPath: `inset(${hide}% 0% 0% 0% round ${r}px)`, transform: `translateY(${(1 - p) * 26}px)` };
};

export const MediaFrame: React.FC<MediaFrameProps> = ({
  src,
  width,
  height,
  enterFrame = 0,
  revealDirection = "up",
  trimBefore,
  playbackRate = 1,
  borderRadius = 24,
  zoomFrom = 1.04,
  zoomTo = 1.12,
  accentCorner = true,
  style,
}) => {
  const frame = useCurrentFrame();
  const progress = clamp(frame, [enterFrame, enterFrame + 20], [0, 1], CURVES.freioLongo);
  const opacity = clamp(frame, [enterFrame, enterFrame + 6], [0, 1], CURVES.freioLongo);
  const zoom = clamp(frame, [enterFrame, enterFrame + 96], [zoomFrom, zoomTo], CURVES.picoSuave);
  const { clipPath, transform } = getRevealStyle(revealDirection, progress, borderRadius);
  const inset = Math.max(14, Math.round(borderRadius * 0.65));
  const arm = 22;

  return (
    <div style={{ width, height, position: "relative", ...style }}>
      <div
        style={{
          position: "relative",
          width: "100%",
          height: "100%",
          borderRadius,
          overflow: "hidden",
          backgroundColor: COLORS.surface,
          border: `1.5px solid ${COLORS.gridLine}`,
          boxShadow: "0 18px 46px rgba(22, 25, 34, 0.08)",
          opacity,
          clipPath,
          transform,
          transformOrigin: "center center",
        }}
      >
        <Video
          src={staticFile(src)}
          muted
          loop
          objectFit="cover"
          playbackRate={playbackRate}
          {...(trimBefore !== undefined ? { trimBefore } : {})}
          style={{ width: "100%", height: "100%", transform: `scale(${zoom})`, transformOrigin: "center center" }}
        />
        {accentCorner ? (
          <svg
            width={width}
            height={height}
            viewBox={`0 0 ${width} ${height}`}
            fill="none"
            style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity: progress }}
          >
            <path
              d={`M ${inset} ${inset + arm} L ${inset} ${inset} L ${inset + arm} ${inset}`}
              stroke={COLORS.orange}
              strokeWidth={2.5}
              strokeLinecap="square"
            />
            <path
              d={`M ${width - inset - arm} ${height - inset} L ${width - inset} ${height - inset} L ${width - inset} ${height - inset - arm}`}
              stroke={COLORS.orange}
              strokeWidth={2.5}
              strokeLinecap="square"
            />
          </svg>
        ) : null}
      </div>
    </div>
  );
};
