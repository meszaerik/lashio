import type { Lashmap, LashmapSubzone, LashmapZone } from "@/lib/lashmaps";

export type EyeSide = "right" | "left";

export type ValidationResult =
  | {
      ok: true;
      lashmap: Lashmap;
    }
  | {
      ok: false;
      message: string;
    };

export const CURL_OPTIONS = ["J", "B", "C", "CC", "D", "L", "M"];
export const MAX_SUBZONES_PER_ZONE = 10;
export const EYE_SIDE_LABELS: Record<EyeSide, string> = {
  right: "Jobb szem",
  left: "Bal szem",
};

const MAIN_ZONE_COUNT = 4;
const DEFAULT_MAIN_ZONE_SETTINGS = [
  { length_mm: 8, curl: "C" },
  { length_mm: 9, curl: "C" },
  { length_mm: 11, curl: "CC" },
  { length_mm: 10, curl: "C" },
] as const;

export function normalizeLashmap(lashmap: Lashmap): Lashmap {
  const rightZones = normalizeMainZones(lashmap.zones);
  const isAsymmetric = Boolean(lashmap.is_asymmetric);
  return {
    ...lashmap,
    is_asymmetric: isAsymmetric,
    notes: lashmap.notes ?? "",
    zones: rightZones,
    left_zones: isAsymmetric
      ? normalizeMainZones(lashmap.left_zones ?? cloneZones(rightZones))
      : null,
  };
}

export function validateDraft(draft: Lashmap): ValidationResult {
  const name = draft.name.trim();
  if (!name) {
    return {
      ok: false,
      message: "A lashmap neve nem lehet ures.",
    };
  }

  const zones = sanitizeZones(draft.zones);
  const isAsymmetric = Boolean(draft.is_asymmetric);
  const leftZones = isAsymmetric
    ? sanitizeZones(draft.left_zones ?? cloneZones(zones))
    : null;
  const rightError = validateZones(zones, "jobb szem");
  if (rightError) {
    return {
      ok: false,
      message: rightError,
    };
  }

  if (leftZones) {
    const leftError = validateZones(leftZones, "bal szem");
    if (leftError) {
      return {
        ok: false,
        message: leftError,
      };
    }
  }

  return {
    ok: true,
    lashmap: {
      ...draft,
      is_asymmetric: isAsymmetric,
      left_zones: leftZones,
      name,
      notes: normalizeOptionalText(draft.notes),
      zones,
    },
  };
}

export function sanitizeZones(zones: LashmapZone[]): LashmapZone[] {
  return normalizeMainZones(
    zones.map((zone) => ({
      ...zone,
      curl: zone.curl.trim(),
      length_mm: Math.round(Number(zone.length_mm)),
      subzones: renumberSubzones(zone.subzones ?? []).map((subzone) => ({
        ...subzone,
        curl: subzone.curl.trim(),
        length_mm: Math.round(Number(subzone.length_mm)),
      })),
    })),
  ).sort((a, b) => a.zone_index - b.zone_index);
}

export function validateZones(
  zones: LashmapZone[],
  sideLabel: string,
): string | null {
  if (zones.length !== MAIN_ZONE_COUNT) {
    return `A ${sideLabel} lashmap pontosan 4 fozonabol all.`;
  }

  for (const zone of zones) {
    if (!zone.curl) {
      return `A ${sideLabel} minden fozonajahoz iv szukseges.`;
    }
    if (zone.start_percent < 0 || zone.end_percent > 100) {
      return `A ${sideLabel} zonahatarainak 0 es 100 kozott kell maradniuk.`;
    }
    if (zone.end_percent <= zone.start_percent) {
      return `A ${sideLabel} minden zonajanak vege nagyobb legyen a kezdetenel.`;
    }
    if (zone.length_mm <= 0 || zone.length_mm > 25) {
      return `A ${sideLabel} hossza 0 es 25 mm kozott lehet.`;
    }

    if (zone.subzones.length > MAX_SUBZONES_PER_ZONE) {
      return `A ${sideLabel} egy fozonajaban maximum 10 alzona lehet.`;
    }
    if (zone.subzones.length === 1) {
      return `A ${sideLabel} alzonazasanal legalabb 2 alzona szukseges.`;
    }

    for (const subzone of zone.subzones) {
      if (!subzone.curl) {
        return `A ${sideLabel} minden alzonajahoz iv szukseges.`;
      }
      if (subzone.length_mm <= 0 || subzone.length_mm > 25) {
        return `A ${sideLabel} alzona hossza 0 es 25 mm kozott lehet.`;
      }
    }
  }

  return null;
}

export function normalizeMainZones(zones: LashmapZone[]): LashmapZone[] {
  const zonesByIndex = new Map<number, LashmapZone>();
  [...zones]
    .sort((a, b) => a.zone_index - b.zone_index)
    .forEach((zone) => {
      if (!zonesByIndex.has(zone.zone_index)) {
        zonesByIndex.set(zone.zone_index, zone);
      }
    });

  return Array.from({ length: MAIN_ZONE_COUNT }, (_, index) => {
    const zoneIndex = index + 1;
    const zone = zonesByIndex.get(zoneIndex);
    const fallback = DEFAULT_MAIN_ZONE_SETTINGS[index];
    const startPercent = Math.round((index / MAIN_ZONE_COUNT) * 100);
    const endPercent =
      index === MAIN_ZONE_COUNT - 1
        ? 100
        : Math.round(((index + 1) / MAIN_ZONE_COUNT) * 100);

    return {
      zone_index: zoneIndex,
      name: formatZoneLabel(zoneIndex),
      start_percent: startPercent,
      end_percent: endPercent,
      length_mm: readWholeNumber(zone?.length_mm ?? fallback.length_mm, fallback.length_mm),
      curl: (zone?.curl ?? fallback.curl).trim() || fallback.curl,
      notes: null,
      subzones: renumberSubzones(zone?.subzones ?? []).map((subzone) => ({
        ...subzone,
        length_mm: readWholeNumber(subzone.length_mm, fallback.length_mm),
        curl: subzone.curl.trim() || fallback.curl,
      })),
    };
  });
}

export function updateZonesForSide(
  lashmap: Lashmap,
  side: EyeSide,
  updater: (zones: LashmapZone[]) => LashmapZone[],
): Lashmap {
  const sourceZones =
    side === "right"
      ? lashmap.zones
      : lashmap.left_zones ?? cloneZones(lashmap.zones);
  const nextZones = updater(normalizeMainZones(sourceZones));

  if (side === "right") {
    return {
      ...lashmap,
      zones: nextZones,
    };
  }

  return {
    ...lashmap,
    is_asymmetric: true,
    left_zones: nextZones,
  };
}

export function cloneZones(zones: LashmapZone[]): LashmapZone[] {
  return zones.map((zone) => ({
    ...zone,
    subzones: (zone.subzones ?? []).map((subzone) => ({
      ...subzone,
    })),
  }));
}

export function formatZoneLabel(zoneIndex: number) {
  return `${zoneIndex}. zona`;
}

export function formatSubzoneLabel(zoneIndex: number, subzoneIndex: number) {
  return `${zoneIndex}.${subzoneIndex}`;
}

export function renumberSubzones(subzones: LashmapSubzone[]): LashmapSubzone[] {
  return [...subzones]
    .sort((a, b) => a.subzone_index - b.subzone_index)
    .map((subzone, index) => ({
      ...subzone,
      subzone_index: index + 1,
    }));
}

export function deleteSubzoneFromZone(
  zone: LashmapZone,
  subzoneIndex: number,
): LashmapZone {
  const subzones = zone.subzones ?? [];
  if (subzones.length <= 2) {
    return {
      ...zone,
      subzones: [],
    };
  }

  return {
    ...zone,
    subzones: renumberSubzones(
      subzones.filter((subzone) => subzone.subzone_index !== subzoneIndex),
    ),
  };
}

export function curlOptions(currentCurl: string) {
  return CURL_OPTIONS.includes(currentCurl)
    ? CURL_OPTIONS
    : [currentCurl, ...CURL_OPTIONS];
}

export function readWholeNumber(value: string | number, fallback: number) {
  const nextValue = Number(value);
  return Number.isFinite(nextValue) ? Math.round(nextValue) : fallback;
}

function normalizeOptionalText(value: string | null): string | null {
  const text = value?.trim() ?? "";
  return text || null;
}
