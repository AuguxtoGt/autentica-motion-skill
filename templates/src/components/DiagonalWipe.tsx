import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { COLORS, HEIGHT, WIDTH } from "../design/tokens";
import { CURVES, clamp } from "../design/curves";

export type WipeDirection = "left-to-right" | "right-to-left" | "bottom-to-top";

export interface DiagonalWipeProps {
  startFrame: number;
  duration?: number;
  direction?: WipeDirection;
}

const SLANT_X = 260;
const MAIN_W = 1560;
const GAP = 12;
const ACCENT_W = 120;
const TOTAL_W = MAIN_W + GAP + ACCENT_W;

const SLANT_Y = 220;
const MAIN_H = 2420;
const ACCENT_H = 140;
const TOTAL_H = MAIN_H + GAP + ACCENT_H;

export const DiagonalWipe: React.FC<DiagonalWipeProps> = ({
  startFrame,
  duration = 12,
  direction = "left-to-right",
}) => {
  const frame = useCurrentFrame();
  if (frame < startFrame || frame > startFrame + duration) {
    return null;
  }

  let mainPoints = "";
  let accentPoints = "";

  if (direction === "left-to-right") {
    const leadX = clamp(
      frame,
      [startFrame, startFrame + duration],
      [-20, WIDTH + SLANT_X + TOTAL_W + 40],
      CURVES.whipPan,
    );
    const mRightTop = leadX;
    const mLeftTop = leadX - MAIN_W;
    const mRightBot = leadX - SLANT_X;
    const mLeftBot = mLeftTop - SLANT_X;
    mainPoints = `${mLeftTop},0 ${mRightTop},0 ${mRightBot},${HEIGHT} ${mLeftBot},${HEIGHT}`;

    const aRightTop = mLeftTop - GAP;
    const aLeftTop = aRightTop - ACCENT_W;
    const aRightBot = aRightTop - SLANT_X;
    const aLeftBot = aLeftTop - SLANT_X;
    accentPoints = `${aLeftTop},0 ${aRightTop},0 ${aRightBot},${HEIGHT} ${aLeftBot},${HEIGHT}`;
  } else if (direction === "right-to-left") {
    const leadX = clamp(
      frame,
      [startFrame, startFrame + duration],
      [WIDTH + 20, -(SLANT_X + TOTAL_W + 40)],
      CURVES.whipPan,
    );
    const mLeftTop = leadX;
    const mRightTop = leadX + MAIN_W;
    const mLeftBot = leadX + SLANT_X;
    const mRightBot = mRightTop + SLANT_X;
    mainPoints = `${mLeftTop},0 ${mRightTop},0 ${mRightBot},${HEIGHT} ${mLeftBot},${HEIGHT}`;

    const aLeftTop = mRightTop + GAP;
    const aRightTop = aLeftTop + ACCENT_W;
    const aLeftBot = aLeftTop + SLANT_X;
    const aRightBot = aRightTop + SLANT_X;
    accentPoints = `${aLeftTop},0 ${aRightTop},0 ${aRightBot},${HEIGHT} ${aLeftBot},${HEIGHT}`;
  } else {
    const leadY = clamp(
      frame,
      [startFrame, startFrame + duration],
      [HEIGHT + 20, -(SLANT_Y + TOTAL_H + 40)],
      CURVES.whipPan,
    );
    const mTopRight = leadY;
    const mTopLeft = leadY + SLANT_Y;
    const mBotRight = leadY + MAIN_H;
    const mBotLeft = mTopLeft + MAIN_H;
    mainPoints = `0,${mTopLeft} ${WIDTH},${mTopRight} ${WIDTH},${mBotRight} 0,${mBotLeft}`;

    const aTopRight = mBotRight + GAP;
    const aTopLeft = mBotLeft + GAP;
    const aBotRight = aTopRight + ACCENT_H;
    const aBotLeft = aTopLeft + ACCENT_H;
    accentPoints = `0,${aTopLeft} ${WIDTH},${aTopRight} ${WIDTH},${aBotRight} 0,${aBotLeft}`;
  }

  return (
    <AbsoluteFill style={{ pointerEvents: "none", overflow: "hidden" }}>
      <svg
        width={WIDTH}
        height={HEIGHT}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        fill="none"
      >
        <polygon points={mainPoints} fill={COLORS.orange} />
        <polygon points={accentPoints} fill={COLORS.orangeDeep} />
      </svg>
    </AbsoluteFill>
  );
};
