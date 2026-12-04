import React from "react";
import { useCurrentFrame } from "remotion";
import { COLORS } from "../design/tokens";
import { CURVES, clamp } from "../design/curves";

export interface ArrowMarkProps {
  startFrame?: number;
  length?: number;
  strokeWidth?: number;
  color?: string;
}

export const ArrowMark: React.FC<ArrowMarkProps> = ({
  startFrame = 0,
  length = 64,
  strokeWidth = 3,
  color = COLORS.orange,
}) => {
  const frame = useCurrentFrame();
  const headSize = Math.max(9, strokeWidth * 3.2);
  const svgHeight = Math.ceil(headSize * 2 + strokeWidth * 2);
  const cy = svgHeight / 2;
  const startX = strokeWidth;
  const tipX = Math.max(startX + 12, length - strokeWidth);
  const shaftLength = tipX - startX;
  const headLength = 2 * Math.SQRT2 * headSize;

  const opacity = clamp(
    frame,
    [startFrame, startFrame + 2],
    [0, 1],
    CURVES.freioLongo,
  );
  const shaftProgress = clamp(
    frame,
    [startFrame, startFrame + 14],
    [0, 1],
    CURVES.freioLongo,
  );
  const headProgress = clamp(
    frame,
    [startFrame + 8, startFrame + 18],
    [0, 1],
    CURVES.freioLongo,
  );

  return (
    <svg
      width={length}
      height={svgHeight}
      viewBox={`0 0 ${length} ${svgHeight}`}
      fill="none"
      style={{ display: "block", opacity, overflow: "visible" }}
    >
      <line
        x1={startX}
        y1={cy}
        x2={tipX}
        y2={cy}
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={shaftLength}
        strokeDashoffset={shaftLength * (1 - shaftProgress)}
      />
      <path
        d={`M ${tipX - headSize} ${cy - headSize} L ${tipX} ${cy} L ${tipX - headSize} ${cy + headSize}`}
        stroke={color}
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray={headLength}
        strokeDashoffset={headLength * (1 - headProgress)}
      />
    </svg>
  );
};
