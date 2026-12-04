import React from "react";
import { AbsoluteFill } from "remotion";
import { COLORS, HEIGHT, WIDTH } from "../design/tokens";

export interface TechGridProps {
  opacity?: number;
  offsetY?: number;
}

const STEP = 120;
const CROSS_ARM = 4.5;
const CROSS_COLOR = "#D8DCE5";

const COLS = Math.floor(WIDTH / STEP);
const ROWS = Math.floor(HEIGHT / STEP);

export const TechGrid: React.FC<TechGridProps> = ({
  opacity = 0.85,
  offsetY = 0,
}) => {
  const wrappedY = ((offsetY % STEP) + STEP) % STEP;
  const verticalLines: number[] = [];
  for (let c = 1; c < COLS; c++) {
    verticalLines.push(c * STEP);
  }

  const horizontalLines: number[] = [];
  for (let r = -1; r <= ROWS + 1; r++) {
    horizontalLines.push(r * STEP);
  }

  const crosses: Array<{ x: number; y: number }> = [];
  for (let c = 1; c < COLS; c += 2) {
    for (let r = 0; r <= ROWS + 1; r += 3) {
      crosses.push({ x: c * STEP, y: r * STEP });
    }
  }

  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity }}>
      <svg
        width={WIDTH}
        height={HEIGHT}
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        fill="none"
      >
        {verticalLines.map((x) => (
          <line
            key={`v-${x}`}
            x1={x}
            y1={0}
            x2={x}
            y2={HEIGHT}
            stroke={COLORS.gridLine}
            strokeWidth={1}
          />
        ))}
        <g transform={`translate(0, ${wrappedY})`}>
          {horizontalLines.map((y) => (
            <line
              key={`h-${y}`}
              x1={0}
              y1={y}
              x2={WIDTH}
              y2={y}
              stroke={COLORS.gridLine}
              strokeWidth={1}
            />
          ))}
          {crosses.map(({ x, y }) => (
            <g key={`c-${x}-${y}`} stroke={CROSS_COLOR} strokeWidth={1.2}>
              <line x1={x - CROSS_ARM} y1={y} x2={x + CROSS_ARM} y2={y} />
              <line x1={x} y1={y - CROSS_ARM} x2={x} y2={y + CROSS_ARM} />
            </g>
          ))}
        </g>
      </svg>
    </AbsoluteFill>
  );
};
