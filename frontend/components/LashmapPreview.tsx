import type { Lashmap, LashmapZone } from "@/lib/lashmaps";

type LashmapPreviewProps = {
  eyeSide?: "right" | "left";
  lashmap: Lashmap;
};

type Point = {
  x: number;
  y: number;
};

type LashSegment = {
  segment_index: number;
  start_percent: number;
  end_percent: number;
  length_mm: number;
  curl: string;
};

const VIEWBOX_WIDTH = 720;
const VIEWBOX_HEIGHT = 360;
const ARC_LEFT = 58;
const ARC_WIDTH = 604;
const ARC_BASE_Y = 246;
const ARC_HEIGHT = 108;

export function LashmapPreview({ eyeSide = "right", lashmap }: LashmapPreviewProps) {
  const zones = [...lashmap.zones].sort((a, b) => a.zone_index - b.zone_index);
  const baselinePath = buildArcPath();
  const isMirrored = eyeSide === "left";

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
            Strukturált lashmap rajz zónavonalakkal, hosszakkal és ívekkel.
          </desc>

          <rect className="lashmap-canvas" x="0" y="0" width="720" height="360" rx="18" />
          <path className="lashmap-eye-fill" d={buildEyeFillPath()} />
          <path className="lashmap-baseline-shadow" d={baselinePath} />
          <path className="lashmap-baseline" d={baselinePath} />

          {zones.map((zone) => (
            <ZoneSegment
              isMirrored={isMirrored}
              key={zone.zone_index}
              zone={zone}
            />
          ))}

          <text
            className="lashmap-corner-label"
            x={isMirrored ? ARC_LEFT + ARC_WIDTH : ARC_LEFT}
            y={ARC_BASE_Y + 40}
            textAnchor={isMirrored ? "end" : "start"}
          >
            Belső
          </text>
          <text
            className="lashmap-corner-label"
            x={isMirrored ? ARC_LEFT : ARC_LEFT + ARC_WIDTH}
            y={ARC_BASE_Y + 40}
            textAnchor={isMirrored ? "start" : "end"}
          >
            Külső
          </text>
        </svg>
      </div>

    </figure>
  );
}

function ZoneSegment({
  isMirrored,
  zone,
}: {
  isMirrored: boolean;
  zone: LashmapZone;
}) {
  const segments = buildLashSegments(zone);
  const hasSubzones = segments.length > 1;

  return (
    <g className="lashmap-zone-segment">
      {zone.zone_index === 1 ? (
        <BoundaryLine
          className="lashmap-zone-boundary"
          isMirrored={isMirrored}
          percent={zone.start_percent}
        />
      ) : null}
      <BoundaryLine
        className="lashmap-zone-boundary"
        isMirrored={isMirrored}
        percent={zone.end_percent}
      />

      {hasSubzones
        ? segments.slice(1).map((segment) => (
            <BoundaryLine
              className="lashmap-subzone-boundary"
              isMirrored={isMirrored}
              key={`${zone.zone_index}-subzone-boundary-${segment.segment_index}`}
              percent={segment.start_percent}
            />
          ))
        : null}

      {segments.map((segment) => (
        <SegmentLabel
          curl={segment.curl}
          className={hasSubzones ? "lashmap-subzone-length-label" : "lashmap-zone-label"}
          isMirrored={isMirrored}
          length={segment.length_mm}
          key={`${zone.zone_index}-length-${segment.segment_index}`}
          percent={(segment.start_percent + segment.end_percent) / 2}
        />
      ))}
    </g>
  );
}

function BoundaryLine({
  className,
  isMirrored,
  percent,
}: {
  className: string;
  isMirrored: boolean;
  percent: number;
}) {
  const { bottom, top } = guideLineAt(percent, isMirrored);

  return (
    <line
      className={className}
      x1={top.x}
      y1={top.y}
      x2={bottom.x}
      y2={bottom.y}
    />
  );
}

function SegmentLabel({
  className,
  curl,
  isMirrored,
  length,
  percent,
}: {
  className: string;
  curl: string;
  isMirrored: boolean;
  length: number;
  percent: number;
}) {
  const position = labelPointAt(percent, isMirrored);
  const rotation = guideAngleAt(percent, isMirrored);

  return (
    <text
      className={className}
      transform={`rotate(${rotation.toFixed(1)} ${position.x} ${position.y})`}
      x={position.x}
      y={position.y}
    >
      <tspan x={position.x} dy="0">
        {formatLength(length)}
      </tspan>
      <tspan className="lashmap-curl-label" x={position.x} dy="17">
        {curl}
      </tspan>
    </text>
  );
}

function buildLashSegments(zone: LashmapZone): LashSegment[] {
  const subzones = [...(zone.subzones ?? [])].sort(
    (a, b) => a.subzone_index - b.subzone_index,
  );

  if (subzones.length === 0) {
    return [
      {
        segment_index: 1,
        start_percent: zone.start_percent,
        end_percent: zone.end_percent,
        length_mm: zone.length_mm,
        curl: zone.curl,
      },
    ];
  }

  const zoneWidth = zone.end_percent - zone.start_percent;
  return subzones.map((subzone, index) => {
    const startPercent = zone.start_percent + (zoneWidth * index) / subzones.length;
    const endPercent =
      index === subzones.length - 1
        ? zone.end_percent
        : zone.start_percent + (zoneWidth * (index + 1)) / subzones.length;

    return {
      segment_index: subzone.subzone_index,
      start_percent: Number(startPercent.toFixed(2)),
      end_percent: Number(endPercent.toFixed(2)),
      length_mm: subzone.length_mm,
      curl: subzone.curl,
    };
  });
}

function pointAt(percent: number, isMirrored: boolean): Point {
  const normalized = visualPercent(percent, isMirrored) / 100;
  const x = ARC_LEFT + normalized * ARC_WIDTH;
  const y = ARC_BASE_Y - Math.sin(normalized * Math.PI) * ARC_HEIGHT;
  return {
    x: Number(x.toFixed(1)),
    y: Number(y.toFixed(1)),
  };
}

function guideLineAt(
  percent: number,
  isMirrored: boolean,
): { bottom: Point; root: Point; top: Point } {
  const root = pointAt(percent, isMirrored);
  const radians = (guideAngleAt(percent, isMirrored) * Math.PI) / 180;
  const topLength = 116;
  const bottomLength = 12;
  return {
    bottom: {
      x: root.x - Math.sin(radians) * bottomLength,
      y: root.y + Math.cos(radians) * bottomLength,
    },
    root,
    top: {
      x: root.x + Math.sin(radians) * topLength,
      y: root.y - Math.cos(radians) * topLength,
    },
  };
}

function labelPointAt(percent: number, isMirrored: boolean): Point {
  const { root, top } = guideLineAt(percent, isMirrored);
  return {
    x: Number((root.x + (top.x - root.x) * 0.76).toFixed(1)),
    y: Number((root.y + (top.y - root.y) * 0.76).toFixed(1)),
  };
}

function guideAngleAt(percent: number, isMirrored: boolean) {
  return ((visualPercent(percent, isMirrored) - 50) / 50) * 26;
}

function visualPercent(percent: number, isMirrored: boolean) {
  const clamped = clamp(percent, 0, 100);
  return isMirrored ? 100 - clamped : clamped;
}

function buildArcPath() {
  return `M ${ARC_LEFT} ${ARC_BASE_Y} C 184 130, 536 130, ${ARC_LEFT + ARC_WIDTH} ${ARC_BASE_Y}`;
}

function buildEyeFillPath() {
  return `M ${ARC_LEFT} ${ARC_BASE_Y} C 184 130, 536 130, ${ARC_LEFT + ARC_WIDTH} ${ARC_BASE_Y} C 526 286, 196 286, ${ARC_LEFT} ${ARC_BASE_Y} Z`;
}

function formatLength(length: number) {
  return String(Math.round(length));
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(value, min), max);
}
