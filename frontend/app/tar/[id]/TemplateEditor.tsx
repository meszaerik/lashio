"use client";

import { Plus, Save, SlidersHorizontal, Trash2 } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { LashmapPreview } from "@/components/LashmapPreview";
import { readApiError } from "@/lib/api-errors";
import {
  type Lashmap,
  type LashmapSubzone,
  type LashmapTemplate,
  type LashmapZone,
} from "@/lib/lashmaps";
import {
  MAX_SUBZONES_PER_ZONE,
  curlOptions,
  deleteSubzoneFromZone,
  formatSubzoneLabel,
  formatZoneLabel,
  normalizeMainZones,
  readWholeNumber,
  renumberSubzones,
  sanitizeZones,
  validateZones,
} from "@/app/lashmaps/[id]/lashmap-editor-model";

type TemplateEditorProps = {
  initialTemplate: LashmapTemplate;
};

export function TemplateEditor({ initialTemplate }: TemplateEditorProps) {
  const router = useRouter();
  const [draft, setDraft] = useState<LashmapTemplate>(() =>
    normalizeTemplate(initialTemplate),
  );
  const [isSaving, setIsSaving] = useState(false);
  const [isError, setIsError] = useState(false);
  const [message, setMessage] = useState("Mentésre kész.");

  const zones = useMemo(() => normalizeMainZones(draft.zones), [draft.zones]);
  const previewLashmap = useMemo<Lashmap>(
    () => ({
      id: draft.id,
      workspace_id: 1,
      client_id: 1,
      name: draft.name,
      styling_type: draft.styling_type,
      source: "template",
      version: 1,
      notes: draft.map_notes,
      zones,
      is_asymmetric: false,
      left_zones: null,
      source_template_id: draft.id,
      source_analysis_id: null,
    }),
    [draft, zones],
  );

  function updateDraft(nextDraft: Partial<LashmapTemplate>) {
    setDraft((current) => ({
      ...current,
      ...nextDraft,
    }));
  }

  function updateZone(zoneIndex: number, patch: Partial<LashmapZone>) {
    setDraft((current) => ({
      ...current,
      zones: normalizeMainZones(current.zones).map((zone) =>
        zone.zone_index === zoneIndex
          ? {
              ...zone,
              ...patch,
            }
          : zone,
      ),
    }));
  }

  function addSubzone(zoneIndex: number) {
    setDraft((current) => ({
      ...current,
      zones: normalizeMainZones(current.zones).map((zone) => {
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
    }));
  }

  function updateSubzone(
    zoneIndex: number,
    subzoneIndex: number,
    patch: Partial<LashmapSubzone>,
  ) {
    setDraft((current) => ({
      ...current,
      zones: normalizeMainZones(current.zones).map((zone) =>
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
    }));
  }

  function deleteSubzone(zoneIndex: number, subzoneIndex: number) {
    setDraft((current) => ({
      ...current,
      zones: normalizeMainZones(current.zones).map((zone) =>
        zone.zone_index === zoneIndex
          ? deleteSubzoneFromZone(zone, subzoneIndex)
          : zone,
      ),
    }));
  }

  async function saveTemplate() {
    const name = draft.name.trim();
    const description = draft.description.trim();
    const rationale = draft.rationale.trim();
    const nextZones = sanitizeZones(draft.zones);
    const zoneError = validateZones(nextZones, "fő sablon");

    if (!name || !description || !rationale) {
      setIsError(true);
      setMessage("A név, leírás és indoklás kitöltése szükséges.");
      return;
    }

    if (zoneError) {
      setIsError(true);
      setMessage(zoneError);
      return;
    }

    setIsSaving(true);
    setIsError(false);
    setMessage("Mentés folyamatban...");

    try {
      const response = await fetch(`/api/templates/lashmaps/${draft.id}`, {
        body: JSON.stringify({
          name,
          description,
          rationale,
          map_notes: normalizeOptionalText(draft.map_notes),
          zones: nextZones,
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

      const updated = (await response.json()) as LashmapTemplate;
      setDraft(normalizeTemplate(updated));
      setMessage("Fő sablon mentve.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
    } finally {
      setIsSaving(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void saveTemplate();
  }

  return (
    <form className="lashmap-detail-grid lashmap-editor-grid" onSubmit={handleSubmit}>
      <div className="lashmap-preview-panel">
        <section className="lashmap-eye-preview" aria-label="Fő sablon lashmap">
          <LashmapPreview lashmap={previewLashmap} />
        </section>
      </div>

      <aside className="lashmap-zone-panel lashmap-editor-panel" aria-label="Fő sablon zónák és adatok">
        <section className="lashmap-eye-editor-section" aria-label="Zónák szerkesztése">
          <div className="lashmap-eye-editor-heading">
            <h3>Zónák</h3>
          </div>

          <div className="lashmap-editor-zone-list">
            {zones.map((zone) => (
              <article
                className="lashmap-zone-card lashmap-editor-zone"
                key={zone.zone_index}
              >
                <div className="lashmap-editor-zone-header">
                  <span>{formatZoneLabel(zone.zone_index)}</span>
                </div>

                <div className="lashmap-editor-controls">
                  {zone.subzones.length === 0 ? (
                    <>
                      <div className="lashmap-editor-control">
                        <label htmlFor={`template-zone-${zone.zone_index}-length`}>
                          Hossz
                        </label>
                        <input
                          id={`template-zone-${zone.zone_index}-length`}
                          inputMode="numeric"
                          max={25}
                          min={1}
                          onChange={(event) =>
                            updateZone(zone.zone_index, {
                              length_mm: readWholeNumber(
                                event.target.value,
                                zone.length_mm,
                              ),
                            })
                          }
                          step={1}
                          type="number"
                          value={zone.length_mm}
                        />
                      </div>

                      <div className="lashmap-editor-control">
                        <label htmlFor={`template-zone-${zone.zone_index}-curl`}>
                          Ív
                        </label>
                        <select
                          id={`template-zone-${zone.zone_index}-curl`}
                          onChange={(event) =>
                            updateZone(zone.zone_index, { curl: event.target.value })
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
                    <strong>Alzónák</strong>
                    <span>{zone.subzones.length}/{MAX_SUBZONES_PER_ZONE}</span>
                    <button
                      aria-label={`${zone.zone_index}. zónához alzóna hozzáadása`}
                      className="lashmap-icon-button"
                      disabled={isSaving || zone.subzones.length >= MAX_SUBZONES_PER_ZONE}
                      onClick={() => addSubzone(zone.zone_index)}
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
                              htmlFor={`template-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-length`}
                            >
                              Hossz
                            </label>
                            <input
                              id={`template-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-length`}
                              inputMode="numeric"
                              max={25}
                              min={1}
                              onChange={(event) =>
                                updateSubzone(zone.zone_index, subzone.subzone_index, {
                                  length_mm: readWholeNumber(
                                    event.target.value,
                                    subzone.length_mm,
                                  ),
                                })
                              }
                              step={1}
                              type="number"
                              value={subzone.length_mm}
                            />
                          </div>
                          <div className="lashmap-editor-control">
                            <label
                              htmlFor={`template-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-curl`}
                            >
                              Ív
                            </label>
                            <select
                              id={`template-zone-${zone.zone_index}-subzone-${subzone.subzone_index}-curl`}
                              onChange={(event) =>
                                updateSubzone(zone.zone_index, subzone.subzone_index, {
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
                            aria-label={`${formatSubzoneLabel(
                              zone.zone_index,
                              subzone.subzone_index,
                            )} alzóna törlése`}
                            className="lashmap-icon-button lashmap-icon-button-danger"
                            disabled={isSaving}
                            onClick={() =>
                              deleteSubzone(zone.zone_index, subzone.subzone_index)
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

        <div className="lashmap-editor-title">
          <SlidersHorizontal aria-hidden="true" size={18} strokeWidth={1.9} />
          <h2>Sablon adatai</h2>
        </div>

        <div className="review-field">
          <label htmlFor="template-name">Név</label>
          <input
            id="template-name"
            name="name"
            onChange={(event) => updateDraft({ name: event.target.value })}
            value={draft.name}
          />
        </div>

        <div className="review-field">
          <label htmlFor="template-description">Leírás</label>
          <textarea
            className="short-textarea"
            id="template-description"
            name="description"
            onChange={(event) => updateDraft({ description: event.target.value })}
            value={draft.description}
          />
        </div>

        <div className="review-field">
          <label htmlFor="template-rationale">Indoklás</label>
          <textarea
            className="short-textarea"
            id="template-rationale"
            name="rationale"
            onChange={(event) => updateDraft({ rationale: event.target.value })}
            value={draft.rationale}
          />
        </div>

        <div className="review-field">
          <label htmlFor="template-map-notes">Jegyzet</label>
          <textarea
            className="short-textarea"
            id="template-map-notes"
            name="map_notes"
            onChange={(event) => updateDraft({ map_notes: event.target.value })}
            value={draft.map_notes ?? ""}
          />
        </div>

        <div className="review-actions" aria-label="Fő sablon mentése">
          <button
            className="review-action-button review-action-primary"
            disabled={isSaving}
            type="submit"
          >
            <Save aria-hidden="true" size={17} strokeWidth={1.9} />
            Fő sablon mentése
          </button>
        </div>

        <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
          {message}
        </p>
      </aside>
    </form>
  );
}

function normalizeTemplate(template: LashmapTemplate): LashmapTemplate {
  return {
    ...template,
    map_notes: template.map_notes ?? "",
    zones: normalizeMainZones(template.zones),
    is_asymmetric: false,
    left_zones: null,
  };
}

function normalizeOptionalText(value: string | null): string | null {
  const text = value?.trim() ?? "";
  return text || null;
}
