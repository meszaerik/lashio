import type { Lashmap, LashmapZone } from "@/lib/lashmaps";

type LashmapPreviewProps = {
  lashmap: Lashmap;
};

type Point = {
  x: number;
  y: number;
};

const VIEWBOX_WIDTH = 720;
const VIEWBOX_HEIGHT = 360;
const ARC_LEFT = 58;
const ARC_WIDTH = 604;
const ARC_BASE_Y = 246;
const ARC_HEIGHT = 108;
const LASH_SCALE = 8.4;

export function LashmapPreview({ lashmap }: LashmapPreviewProps) {
  const zones = [...lashmap.zones].sort((a, b) => a.zone_index - b.zone_index);
  const baselinePath = buildArcPath();

  return (
    <figure className="lashmap-preview" aria-label={`${lashmap.name} lashmap rajz`}>
      <div className="lashmap-preview-frame">
        <svg
          className="lashmap-svg"
          role="img"
          viewBox={`0 0 ${VIEWBOX_WIDTH} ${VIEWBOX_HEIGHT}`}
          aria-labelledby={`lashmap-${lashmap.id}-title lashmap-${lashmap.id}-desc`}
        >
          <title id={`lashmap-${lashmap.id}-title`}>{lashmap.name}</title>
          <desc id={`lashmap-${lashmap.id}-desc`}>
            Strukturalt lashmap rajz zonavonalakkal, hosszakal es ivekkel.
          </desc>

          <rect className="lashmap-canvas" x="0" y="0" width="720" height="360" rx="18" />
          <path className="lashmap-eye-fill" d={buildEyeFillPath()} />
          <path className="lashmap-baseline-shadow" d={baselinePath} />
          <path className="lashmap-baseline" d={baselinePath} />

          {zones.map((zone) => (
            <ZoneSegment key={zone.zone_index} zone={zone} />
          ))}
        </svg>
      </div>

      <figcaption className="lashmap-zone-list">
        {zones.map((zone) => (
          <div className="lashmap-zone-row" key={zone.zone_index}>
            <span>{zone.zone_index}</span>
            <strong>{zone.name}</strong>
            <small>
              {formatLength(zone.length_mm)} mm / {zone.curl}
            </small>
          </div>
        ))}
      </figcaption>
    </figure>
  );
}

function ZoneSegment({ zone }: { zone: LashmapZone }) {
  const start = pointAt(zone.start_percent);
  const end = pointAt(zone.end_percent);
  const centerPercent = (zone.start_percent + zone.end_percent) / 2;
  const center = pointAt(centerPercent);
  const labelY = 58 + (zone.zone_index % 2) * 31;
  const lineTopY = 112;
  const lashes = lashPercents(zone);

  return (
    <g className="lashmap-zone-segment">
      <path
        className="lashmap-zone-arc"
        d={`M ${start.x} ${start.y} Q ${center.x} ${center.y - 24} ${end.x} ${end.y}`}
      />
      <line
        className="lashmap-zone-boundary"
        x1={start.x}
        y1={lineTopY}
        x2={start.x}
        y2={start.y + 12}
      />
      <line
        className="lashmap-zone-boundary"
        x1={end.x}
        y1={lineTopY}
        x2={end.x}
        y2={end.y + 12}
      />

      {lashes.map((percent, index) => (
        <LashStroke
          key={`${zone.zone_index}-${index}-${percent}`}
          zone={zone}
          percent={percent}
          index={index}
        />
      ))}

      <circle className="lashmap-zone-point" cx={center.x} cy={center.y} r="4.5" />
      <text className="lashmap-zone-label" x={center.x} y={labelY}>
        {formatLength(zone.length_mm)} mm
      </text>
      <text className="lashmap-zone-curl" x={center.x} y={labelY + 19}>
        {zone.curl}
      </text>
    </g>
  );
}

function LashStroke({
  zone,
  percent,
  index,
}: {
  zone: LashmapZone;
  percent: number;
  index: number;
}) {
  const root = pointAt(percent);
  const length = zone.length_mm * LASH_SCALE * (index % 2 === 0 ? 1 : 0.94);
  const angle = ((percent - 50) / 100) * 74;
  const radians = (angle * Math.PI) / 180;
  const tip = {
    x: root.x + Math.sin(radians) * length,
    y: root.y - Math.cos(radians) * length,
  };
  const control = {
    x: root.x + Math.sin(radians) * length * 0.35,
    y: root.y - Math.cos(radians) * length * 0.62,
  };

  return (
    <path
      className="lashmap-lash-stroke"
      d={`M ${root.x.toFixed(1)} ${root.y.toFixed(1)} Q ${control.x.toFixed(1)} ${control.y.toFixed(1)} ${tip.x.toFixed(1)} ${tip.y.toFixed(1)}`}
    />
  );
}

function pointAt(percent: number): Point {
  const normalized = clamp(percent, 0, 100) / 100;
  const x = ARC_LEFT + normalized * ARC_WIDTH;
  const y = ARC_BASE_Y - Math.sin(normalized * Math.PI) * ARC_HEIGHT;
  return {
    x: Number(x.toFixed(1)),
    y: Number(y.toFixed(1)),
  };
}

function lashPercents(zone: LashmapZone): number[] {
  const width = zone.end_percent - zone.start_percent;
  const count = Math.max(3, Math.min(6, Math.round(width / 7)));
  return Array.from({ length: count }, (_, index) => {
    const step = width / (count + 1);
    return Number((zone.start_percent + step * (index + 1)).toFixed(2));
  });
}

function buildArcPath() {
  return `M ${ARC_LEFT} ${ARC_BASE_Y} C 184 130, 536 130, ${ARC_LEFT + ARC_WIDTH} ${ARC_BASE_Y}`;
}

function buildEyeFillPath() {
  return `M ${ARC_LEFT} ${ARC_BASE_Y} C 184 130, 536 130, ${ARC_LEFT + ARC_WIDTH} ${ARC_BASE_Y} C 526 286, 196 286, ${ARC_LEFT} ${ARC_BASE_Y} Z`;
}

function formatLength(length: number) {
  return Number.isInteger(length) ? String(length) : length.toFixed(1);
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(value, min), max);
}
