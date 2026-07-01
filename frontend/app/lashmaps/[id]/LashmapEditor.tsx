"use client";

import {
  CopyPlus,
  FileText,
  Plus,
  RefreshCw,
  Ruler,
  Save,
  SlidersHorizontal,
  Sparkles,
  Trash2,
} from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { LashmapPreview } from "@/components/LashmapPreview";
import {
  sourceLabelByValue,
  stylingLabelByValue,
  type Lashmap,
  type LashmapSubzone,
  type LashmapZone,
} from "@/lib/lashmaps";

type LashmapEditorProps = {
  initialLashmap: Lashmap;
};

type ValidationResult =
  | {
      ok: true;
      lashmap: Lashmap;
    }
  | {
      ok: false;
      message: string;
    };

type EyeSide = "right" | "left";

const CURL_OPTIONS = ["J", "B", "C", "CC", "D", "L", "M"];
const MAIN_ZONE_COUNT = 4;
const MAX_SUBZONES_PER_ZONE = 10;
const DEFAULT_MAIN_ZONE_SETTINGS = [
  { length_mm: 8, curl: "C" },
  { length_mm: 9, curl: "C" },
  { length_mm: 11, curl: "CC" },
  { length_mm: 10, curl: "C" },
] as const;
const EYE_SIDE_LABELS: Record<EyeSide, string> = {
  right: "Jobb szem",
  left: "Bal szem",
};

export function LashmapEditor({ initialLashmap }: LashmapEditorProps) {
  const router = useRouter();
  const [draft, setDraft] = useState<Lashmap>(() => normalizeLashmap(initialLashmap));
  const [isSaving, setIsSaving] = useState(false);
  const [isError, setIsError] = useState(false);
  const [message, setMessage] = useState("Mentesre kesz.");

  const rightZones = useMemo(
    () => normalizeMainZones(draft.zones),
    [draft.zones],
  );
  const leftZones = useMemo(
    () =>
      draft.is_asymmetric
        ? normalizeMainZones(draft.left_zones ?? cloneZones(rightZones))
        : null,
    [draft.is_asymmetric, draft.left_zones, rightZones],
  );
  const rightPreviewLashmap = useMemo(
    () => ({
      ...draft,
      name: `${draft.name} jobb szem`,
      zones: rightZones,
    }),
    [draft, rightZones],
  );
  const leftPreviewLashmap = useMemo(
    () =>
      leftZones
        ? {
            ...draft,
            name: `${draft.name} bal szem`,
            zones: leftZones,
          }
        : null,
    [draft, leftZones],
  );

  function updateDraft(nextDraft: Partial<Lashmap>) {
    setDraft((current) => ({
      ...current,
      ...nextDraft,
    }));
  }

  function updateZone(
    side: EyeSide,
    zoneIndex: number,
    patch: Partial<LashmapZone>,
  ) {
    setDraft((current) =>
      updateZonesForSide(current, side, (zones) =>
        zones.map((zone) =>
          zone.zone_index === zoneIndex
            ? {
                ...zone,
                ...patch,
              }
            : zone,
        ),
      ),
    );
  }

  function addSubzone(side: EyeSide, zoneIndex: number) {
    setDraft((current) =>
      updateZonesForSide(current, side, (zones) =>
        zones.map((zone) => {
          if (zone.zone_index !== zoneIndex) {
            return zone;
          }

          const subzones = zone.subzones ?? [];
          if (subzones.length >= MAX_SUBZONES_PER_ZONE) {
            return zone;
          }

          if (subzones.length === 0) {
            return {
              ...zone,
              subzones: [
                {
                  subzone_index: 1,
                  length_mm: zone.length_mm,
                  curl: zone.curl,
                },
                {
                  subzone_index: 2,
                  length_mm: zone.length_mm,
                  curl: zone.curl,
                },
              ],
            };
          }

          const lastSubzone = subzones[subzones.length - 1];
          return {
            ...zone,
            subzones: renumberSubzones([
              ...subzones,
              {
                subzone_index: subzones.length + 1,
                length_mm: lastSubzone?.length_mm ?? zone.length_mm,
                curl: lastSubzone?.curl ?? zone.curl,
              },
            ]),
          };
        }),
      ),
    );
  }

  function updateSubzone(
    side: EyeSide,
    zoneIndex: number,
    subzoneIndex: number,
    patch: Partial<LashmapSubzone>,
  ) {
    setDraft((current) =>
      updateZonesForSide(current, side, (zones) =>
        zones.map((zone) =>
          zone.zone_index === zoneIndex
            ? {
                ...zone,
                subzones: (zone.subzones ?? []).map((subzone) =>
                  subzone.subzone_index === subzoneIndex
                    ? {
                        ...subzone,
                        ...patch,
                      }
                    : subzone,
                ),
              }
            : zone,
        ),
      ),
    );
  }

  function deleteSubzone(side: EyeSide, zoneIndex: number, subzoneIndex: number) {
    setDraft((current) =>
      updateZonesForSide(current, side, (zones) =>
        zones.map((zone) =>
          zone.zone_index === zoneIndex
            ? deleteSubzoneFromZone(zone, subzoneIndex)
            : zone,
        ),
      ),
    );
  }

  function toggleAsymmetry(isAsymmetric: boolean) {
    setDraft((current) => {
      const rightEyeZones = normalizeMainZones(current.zones);
      return {
        ...current,
        is_asymmetric: isAsymmetric,
        left_zones: isAsymmetric
          ? normalizeMainZones(current.left_zones ?? cloneZones(rightEyeZones))
          : null,
      };
    });
  }

  function syncLeftEye() {
    setDraft((current) => ({
      ...current,
      is_asymmetric: true,
      left_zones: cloneZones(normalizeMainZones(current.zones)),
    }));
  }

  async function saveToClient() {
    const validation = validateDraft(draft);
    if (!validation.ok) {
      setIsError(true);
      setMessage(validation.message);
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Mentes folyamatban...");

    try {
      const response = await fetch(`/api/lashmaps/${draft.id}`, {
        body: JSON.stringify({
          name: validation.lashmap.name,
          notes: validation.lashmap.notes,
          zones: validation.lashmap.zones,
          is_asymmetric: validation.lashmap.is_asymmetric,
          left_zones: validation.lashmap.left_zones,
        }),
        headers: {
          "Content-Type": "application/json",
        },
        method: "PATCH",
      });

      if (!response.ok) {
        setIsError(true);
        setMessage(await readApiError(response));
        return;
      }

      const updated = (await response.json()) as Lashmap;
      setDraft(normalizeLashmap(updated));
      setMessage("Lashmap mentve a vendeghez.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem valaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  async function saveAsTemplate() {
    const validation = validateDraft(draft);
    if (!validation.ok) {
      setIsError(true);
      setMessage(validation.message);
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Sablon mentese folyamatban...");

    try {
      const response = await fetch("/api/lashmaps", {
        body: JSON.stringify({
          workspace_id: validation.lashmap.workspace_id,
          client_id: validation.lashmap.client_id,
          name: `${validation.lashmap.name} sablon`,
          styling_type: validation.lashmap.styling_type,
          source: "template",
          version: 1,
          notes: validation.lashmap.notes,
          zones: validation.lashmap.zones,
          is_asymmetric: validation.lashmap.is_asymmetric,
          left_zones: validation.lashmap.left_zones,
        }),
        headers: {
          "Content-Type": "application/json",
        },
        method: "POST",
      });

      if (!response.ok) {
        setIsError(true);
        setMessage(await readApiError(response));
        return;
      }

      const created = (await response.json()) as Lashmap;
      setMessage(`Sablon mentve: #${created.id}.`);
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem valaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void saveToClient();
  }

  function renderEyeEditor(side: EyeSide, zones: LashmapZone[]) {
    const sideLabel = EYE_SIDE_LABELS[side];

    return (
      <section className="lashmap-eye-editor-section" aria-label={`${sideLabel} szerkesztese`}>
        <div className="lashmap-eye-editor-heading">
          <h3>{sideLabel}</h3>
        </div>

        <div className="lashmap-editor-zone-list">
          {zones.map((zone) => (
            <article
              className="lashmap-zone-card lashmap-editor-zone"
              key={`${side}-${zone.zone_index}`}
            >
              <div className="lashmap-editor-zone-header">
                <span>{formatZoneLabel(zone.zone_index)}</span>
              </div>

              <div className="lashmap-editor-controls">
                {zone.subzones.length === 0 ? (
                  <>
                    <div className="lashmap-editor-control">
                      <label htmlFor={`${side}-zone-${zone.zone_index}-length`}>
                        Hossz
                      </label>
                      <input
                        id={`${side}-zone-${zone.zone_index}-length`}
                        inputMode="numeric"
                        max={25}
                        min={1}
                        onChange={(event) =>
                          updateZone(side, zone.zone_index, {
                            length_mm: readWholeNumber(event.target.value, zone.length_mm),
                          })
                        }
                        step={1}
                        type="number"
                        value={zone.length_mm}
                      />
                    </div>

                    <div className="lashmap-editor-control">
                      <label htmlFor={`${side}-zone-${zone.zone_index}-curl`}>
                        Iv
                      </label>
                      <select
                        id={`${side}-zone-${zone.zone_index}-curl`}
                        onChange={(event) =>
                          updateZone(side, zone.zone_index, { curl: event.target.value })
                        }
                        value={zone.curl}
                      >
                        {curlOptions(zone.curl).map((curl) => (
                          <option key={curl} value={curl}>
                            {curl}
                          </option>
                        ))}
                      </select>
                    </div>
                  </>
                ) : null}
              </div>

              <div className="lashmap-subzone-panel">
                <div className="lashmap-subzone-topline">
                  <strong>Alzonak</strong>
                  <span>{zone.subzones.length}/{MAX_SUBZONES_PER_ZONE}</span>
                  <button
                    aria-label={`${sideLabel} ${zone.zone_index}. zonahoz alzona hozzaadasa`}
                    className="lashmap-icon-button"
                    disabled={isSaving || zone.subzones.length >= MAX_SUBZONES_PER_ZONE}
                    onClick={() => addSubzone(side, zone.zone_index)}
                    type="button"
                  >
                    <Plus aria-hidden="true" size={16} strokeWidth={2} />
                  </button>
                </div>

                {zone.subzones.length > 0 ? (
                  <div className="lashmap-subzone-list">
                    {zone.subzones.map((subzone) => (
                      <div className="lashmap-subzone-row" key={subzone.subzone_index}>
                        <span>{formatSubzoneLabel(zone.zone_index, subzone.subzone_index)}</span>
                        <div className="lashmap-editor-control">
                          <label
                            htmlFor={`${side}-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-length`}
                          >
                            Hossz
                          </label>
                          <input
                            id={`${side}-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-length`}
                            inputMode="numeric"
                            max={25}
                            min={1}
                            onChange={(event) =>
                              updateSubzone(side, zone.zone_index, subzone.subzone_index, {
                                length_mm: readWholeNumber(event.target.value, subzone.length_mm),
                              })
                            }
                            step={1}
                            type="number"
                            value={subzone.length_mm}
                          />
                        </div>
                        <div className="lashmap-editor-control">
                          <label
                            htmlFor={`${side}-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-curl`}
                          >
                            Iv
                          </label>
                          <select
                            id={`${side}-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-curl`}
                            onChange={(event) =>
                              updateSubzone(side, zone.zone_index, subzone.subzone_index, {
                                curl: event.target.value,
                              })
                            }
                            value={subzone.curl}
                          >
                            {curlOptions(subzone.curl).map((curl) => (
                              <option key={curl} value={curl}>
                                {curl}
                              </option>
                            ))}
                          </select>
                        </div>
                        <button
                          aria-label={`${sideLabel} ${formatSubzoneLabel(
                            zone.zone_index,
                            subzone.subzone_index,
                          )} alzona torlese`}
                          className="lashmap-icon-button lashmap-icon-button-danger"
                          disabled={isSaving}
                          onClick={() =>
                            deleteSubzone(side, zone.zone_index, subzone.subzone_index)
                          }
                          type="button"
                        >
                          <Trash2 aria-hidden="true" size={15} strokeWidth={2} />
                        </button>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      </section>
    );
  }

  return (
    <form className="lashmap-detail-grid lashmap-editor-grid" onSubmit={handleSubmit}>
      <div className="lashmap-preview-panel">
        <div className="lashmap-summary-strip">
          <span>
            <Sparkles aria-hidden="true" size={15} strokeWidth={1.9} />
            {stylingLabelByValue[draft.styling_type]}
          </span>
          <span>
            <FileText aria-hidden="true" size={15} strokeWidth={1.9} />
            {sourceLabelByValue[draft.source]}
          </span>
          <span>
            <Ruler aria-hidden="true" size={15} strokeWidth={1.9} />
            v{draft.version}
          </span>
        </div>

        <div className="lashmap-preview-stack">
          <section className="lashmap-eye-preview" aria-label="Jobb szem lashmap">
            <h3 className="lashmap-eye-heading">Jobb szem</h3>
            <LashmapPreview lashmap={rightPreviewLashmap} />
          </section>

          {leftPreviewLashmap ? (
            <section className="lashmap-eye-preview" aria-label="Bal szem lashmap">
              <h3 className="lashmap-eye-heading">Bal szem</h3>
              <LashmapPreview lashmap={leftPreviewLashmap} />
            </section>
          ) : null}
        </div>
      </div>

      <aside className="lashmap-zone-panel lashmap-editor-panel" aria-label="Lashmap szerkeszto">
        <div className="lashmap-editor-title">
          <SlidersHorizontal aria-hidden="true" size={18} strokeWidth={1.9} />
          <h2>Szerkesztes</h2>
        </div>

        <div className="review-field">
          <label htmlFor="lashmap-name">Nev</label>
          <input
            id="lashmap-name"
            name="name"
            onChange={(event) => updateDraft({ name: event.target.value })}
            value={draft.name}
          />
        </div>

        <div className="review-field">
          <label htmlFor="lashmap-notes">Jegyzet</label>
          <textarea
            className="short-textarea"
            id="lashmap-notes"
            name="notes"
            onChange={(event) => updateDraft({ notes: event.target.value })}
            value={draft.notes ?? ""}
          />
        </div>

        {renderEyeEditor("right", rightZones)}

        <div className="lashmap-asymmetry-panel">
          <label className="lashmap-checkbox-row" htmlFor="lashmap-asymmetry">
            <input
              checked={draft.is_asymmetric}
              id="lashmap-asymmetry"
              onChange={(event) => toggleAsymmetry(event.target.checked)}
              type="checkbox"
            />
            <span>Aszimmetria</span>
          </label>

          {draft.is_asymmetric ? (
            <button
              className="review-action-button"
              disabled={isSaving}
              onClick={syncLeftEye}
              type="button"
            >
              <RefreshCw aria-hidden="true" size={16} strokeWidth={1.9} />
              Szinkronizal
            </button>
          ) : null}
        </div>

        {leftZones ? renderEyeEditor("left", leftZones) : null}

        <div className="review-actions" aria-label="Lashmap mentese">
          <button
            className="review-action-button review-action-primary"
            disabled={isSaving}
            type="submit"
          >
            <Save aria-hidden="true" size={17} strokeWidth={1.9} />
            Mentes vendeghez
          </button>
          <button
            className="review-action-button"
            disabled={isSaving}
            onClick={() => void saveAsTemplate()}
            type="button"
          >
            <CopyPlus aria-hidden="true" size={17} strokeWidth={1.9} />
            Sablonkent mentes
          </button>
        </div>

        <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
          {message}
        </p>
      </aside>
    </form>
  );
}

function normalizeLashmap(lashmap: Lashmap): Lashmap {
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

function validateDraft(draft: Lashmap): ValidationResult {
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

function sanitizeZones(zones: LashmapZone[]): LashmapZone[] {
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

function validateZones(zones: LashmapZone[], sideLabel: string): string | null {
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

function normalizeOptionalText(value: string | null): string | null {
  const text = value?.trim() ?? "";
  return text || null;
}

function normalizeMainZones(zones: LashmapZone[]): LashmapZone[] {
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

function updateZonesForSide(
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

function cloneZones(zones: LashmapZone[]): LashmapZone[] {
  return zones.map((zone) => ({
    ...zone,
    subzones: (zone.subzones ?? []).map((subzone) => ({
      ...subzone,
    })),
  }));
}

function formatZoneLabel(zoneIndex: number) {
  return `${zoneIndex}. zona`;
}

function formatSubzoneLabel(zoneIndex: number, subzoneIndex: number) {
  return `${zoneIndex}.${subzoneIndex}`;
}

function renumberSubzones(subzones: LashmapSubzone[]): LashmapSubzone[] {
  return [...subzones]
    .sort((a, b) => a.subzone_index - b.subzone_index)
    .map((subzone, index) => ({
      ...subzone,
      subzone_index: index + 1,
    }));
}

function deleteSubzoneFromZone(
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

function curlOptions(currentCurl: string) {
  return CURL_OPTIONS.includes(currentCurl)
    ? CURL_OPTIONS
    : [currentCurl, ...CURL_OPTIONS];
}

function readWholeNumber(value: string | number, fallback: number) {
  const nextValue = Number(value);
  return Number.isFinite(nextValue) ? Math.round(nextValue) : fallback;
}

async function readApiError(response: Response) {
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (data.detail) {
      return JSON.stringify(data.detail);
    }
  }

  const text = await response.text();
  return text || `API valasz: ${response.status}`;
}
