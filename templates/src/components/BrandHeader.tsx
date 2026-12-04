import React from "react";
import { Img, staticFile } from "remotion";
import { ASSETS, SAFE } from "../design/tokens";

export interface BrandHeaderProps {
  variant: "logo" | "symbol";
  top?: number;
  width?: number;
  opacity?: number;
  translateY?: number;
  scale?: number;
}

interface AssetCropSpec {
  src: string;
  naturalW: number;
  naturalH: number;
  cropLeft: number;
  cropTop: number;
  cropW: number;
  cropH: number;
  defaultWidth: number;
}

const BRAND_SPECS: Record<BrandHeaderProps["variant"], AssetCropSpec> = {
  logo: {
    src: ASSETS.logoPositivo,
    naturalW: 822,
    naturalH: 312,
    cropLeft: 113,
    cropTop: 88,
    cropW: 613,
    cropH: 137,
    defaultWidth: 260,
  },
  symbol: {
    src: ASSETS.simboloA,
    naturalW: 1538,
    naturalH: 1538,
    cropLeft: 296,
    cropTop: 335,
    cropW: 1053,
    cropH: 868,
    defaultWidth: 88,
  },
};

export const BrandHeader: React.FC<BrandHeaderProps> = ({
  variant,
  top = SAFE.top45,
  width,
  opacity = 1,
  translateY = 0,
  scale = 1,
}) => {
  const spec = BRAND_SPECS[variant];
  const displayWidth = width ?? spec.defaultWidth;
  const ratio = displayWidth / spec.cropW;
  const displayHeight = spec.cropH * ratio;

  return (
    <div
      style={{
        position: "absolute",
        top,
        left: 0,
        right: 0,
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        opacity,
        transform: `translateY(${translateY}px) scale(${scale})`,
        transformOrigin: "center center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          position: "relative",
          width: displayWidth,
          height: displayHeight,
          overflow: "hidden",
        }}
      >
        <Img
          src={staticFile(spec.src)}
          style={{
            position: "absolute",
            left: -spec.cropLeft * ratio,
            top: -spec.cropTop * ratio,
            width: spec.naturalW * ratio,
            height: spec.naturalH * ratio,
            maxWidth: "none",
          }}
        />
      </div>
    </div>
  );
};
