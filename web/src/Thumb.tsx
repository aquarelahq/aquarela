import { memo, useState } from "react";
import { thumbnailUrl, type GridImage, type Shape } from "./api";
import { STATUS_LABEL } from "./gridMemory";
import { Link } from "./route";

const NEUTRAL = "#8a8a93";

function Outlines({ shapes, colors, scale }: { shapes: Shape[]; colors: Map<string, string>; scale: number }) {
  return (
    <>
      {shapes.map((s) => {
        const color = colors.get(s.class_id) ?? NEUTRAL;
        if (s.type === "box") {
          return <rect key={s.id} x={s.x} y={s.y} width={s.w} height={s.h} fill="none" stroke={color} strokeWidth={1.5} vectorEffect="non-scaling-stroke" />;
        }
        if (s.type === "polygon") {
          return <polygon key={s.id} points={s.points.map((p) => p.join(",")).join(" ")} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />;
        }
        return <circle key={s.id} cx={s.x} cy={s.y} r={2 / scale} fill={color} />;
      })}
    </>
  );
}

function BrokenIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <circle cx="9" cy="10" r="1.6" />
      <path d="M4 18l5-5 3 3M15 13l5 5M13 6l-2 4 3 2-2 4" />
    </svg>
  );
}

type Props = {
  image: GridImage;
  href: string;
  size: number;
  colors: Map<string, string> | null;
  flash: boolean;
  onOpen: (image: GridImage) => void;
};

function ThumbView({ image, href, size, colors, flash, onOpen }: Props) {
  const [failed, setFailed] = useState(false);
  const scale = Math.min(size / image.width, size / image.height);
  const label = STATUS_LABEL[image.status];
  return (
    <Link to={href} className={`tile${flash ? " flash" : ""}`} aria-label={`${image.name}, ${label}`} title={image.name} onClick={() => onOpen(image)} draggable={false}>
      {failed ? (
        <span className="broken">
          <BrokenIcon />
          <b>{image.name}</b>
        </span>
      ) : (
        <span className="fit" style={{ width: image.width * scale, height: image.height * scale }}>
          <img src={thumbnailUrl(image.id)} alt="" decoding="async" draggable={false} onError={() => setFailed(true)} />
          {colors && (
            <svg viewBox={`0 0 ${image.width} ${image.height}`} preserveAspectRatio="none" aria-hidden="true">
              <Outlines shapes={image.shapes} colors={colors} scale={scale} />
            </svg>
          )}
        </span>
      )}
      <i className={`sdot ${image.status}`} role="img" aria-label={label} title={label} />
    </Link>
  );
}

export const Thumb = memo(ThumbView);
