"use client";

import {
  CopyPlus,
  FileText,
  Ruler,
  Save,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { LashmapPreview } from "@/components/LashmapPreview";
import {
  sourceLabelByValue,
  stylingLabelByValue,
  type Lashmap,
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

const CURL_OPTIONS = ["J", "B", "C", "CC", "D", "L", "M"];

export function LashmapEditor({ initialLashmap }: LashmapEditorProps) {
  const router = useRouter();
  const [draft, setDraft] = useState<Lashmap>(() => normalizeLashmap(initialLashmap));
  const [isSaving, setIsSaving] = useState(false);
  const [isError, setIsError] = useState(false);
  const [message, setMessage] = useState("Mentesre kesz.");

  const sortedZones = useMemo(
    () => [...draft.zones].sort((a, b) => a.zone_index - b.zone_index),
    [draft.zones],
  );
  const previewLashmap = useMemo(
    () => ({
      ...draft,
      zones: sortedZones,
    }),
    [draft, sortedZones],
  );

  function updateDraft(nextDraft: Partial<Lashmap>) {
    setDraft((current) => ({
      ...current,
      ...nextDraft,
    }));
  }

  function updateZone(zoneIndex: number, patch: Partial<LashmapZone>) {
    setDraft((current) => ({
      ...current,
      zones: current.zones.map((zone) =>
        zone.zone_index === zoneIndex
          ? {
              ...zone,
              ...patch,
            }
          : zone,
      ),
    }));
  }

  function updateZoneBoundary(
    zoneIndex: number,
    field: "start_percent" | "end_percent",
    rawValue: number,
  ) {
    const value = clampPercent(Math.round(rawValue));
    setDraft((current) => {
      const zones = [...current.zones].sort((a, b) => a.zone_index - b.zone_index);
      const targetIndex = zones.findIndex((zone) => zone.zone_index === zoneIndex);
      if (targetIndex < 0) {
        return current;
      }

      zones[targetIndex] = {
        ...zones[targetIndex],
        [field]: value,
      };

      if (field === "start_percent" && targetIndex > 0) {
        zones[targetIndex - 1] = {
          ...zones[targetIndex - 1],
          end_percent: value,
        };
      }

      if (field === "end_percent" && targetIndex < zones.length - 1) {
        zones[targetIndex + 1] = {
          ...zones[targetIndex + 1],
          start_percent: value,
        };
      }

      return {
        ...current,
        zones,
      };
    });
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

        <LashmapPreview lashmap={previewLashmap} />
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

        <div className="lashmap-editor-zone-list">
          {sortedZones.map((zone) => (
            <article className="lashmap-zone-card lashmap-editor-zone" key={zone.zone_index}>
              <div className="lashmap-editor-zone-header">
                <span>{zone.zone_index}. zona</span>
                <input
                  aria-label={`${zone.zone_index}. zona neve`}
                  onChange={(event) =>
                    updateZone(zone.zone_index, { name: event.target.value })
                  }
                  value={zone.name}
                />
              </div>

              <div className="lashmap-editor-controls">
                <div className="lashmap-editor-control">
                  <label htmlFor={`zone-${zone.zone_index}-start`}>Kezdet</label>
                  <input
                    id={`zone-${zone.zone_index}-start`}
                    inputMode="numeric"
                    max={100}
                    min={0}
                    onChange={(event) =>
                      updateZoneBoundary(
                        zone.zone_index,
                        "start_percent",
                        readNumber(event.target.value, zone.start_percent),
                      )
                    }
                    step={1}
                    type="number"
                    value={zone.start_percent}
                  />
                </div>

                <div className="lashmap-editor-control">
                  <label htmlFor={`zone-${zone.zone_index}-end`}>Vege</label>
                  <input
                    id={`zone-${zone.zone_index}-end`}
                    inputMode="numeric"
                    max={100}
                    min={0}
                    onChange={(event) =>
                      updateZoneBoundary(
                        zone.zone_index,
                        "end_percent",
                        readNumber(event.target.value, zone.end_percent),
                      )
                    }
                    step={1}
                    type="number"
                    value={zone.end_percent}
                  />
                </div>

                <div className="lashmap-editor-control">
                  <label htmlFor={`zone-${zone.zone_index}-length`}>Hossz</label>
                  <input
                    id={`zone-${zone.zone_index}-length`}
                    inputMode="decimal"
                    max={25}
                    min={1}
                    onChange={(event) =>
                      updateZone(zone.zone_index, {
                        length_mm: readNumber(event.target.value, zone.length_mm),
                      })
                    }
                    step={0.5}
                    type="number"
                    value={zone.length_mm}
                  />
                </div>

                <div className="lashmap-editor-control">
                  <label htmlFor={`zone-${zone.zone_index}-curl`}>Iv</label>
                  <select
                    id={`zone-${zone.zone_index}-curl`}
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

                <div className="lashmap-editor-control lashmap-editor-control-wide">
                  <label htmlFor={`zone-${zone.zone_index}-notes`}>Zona jegyzet</label>
                  <textarea
                    id={`zone-${zone.zone_index}-notes`}
                    onChange={(event) =>
                      updateZone(zone.zone_index, { notes: event.target.value })
                    }
                    value={zone.notes ?? ""}
                  />
                </div>
              </div>
            </article>
          ))}
        </div>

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
  return {
    ...lashmap,
    notes: lashmap.notes ?? "",
    zones: lashmap.zones
      .map((zone) => ({
        ...zone,
        notes: zone.notes ?? "",
      }))
      .sort((a, b) => a.zone_index - b.zone_index),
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

  const zones = draft.zones
    .map((zone) => ({
      ...zone,
      curl: zone.curl.trim(),
      name: zone.name.trim(),
      notes: normalizeOptionalText(zone.notes),
      start_percent: Math.round(zone.start_percent),
      end_percent: Math.round(zone.end_percent),
      length_mm: Number(zone.length_mm),
    }))
    .sort((a, b) => a.zone_index - b.zone_index);

  if (zones.length === 0) {
    return {
      ok: false,
      message: "Legalabb egy zona szukseges.",
    };
  }

  for (const zone of zones) {
    if (!zone.name || !zone.curl) {
      return {
        ok: false,
        message: "Minden zonahoz nev es iv szukseges.",
      };
    }
    if (zone.start_percent < 0 || zone.end_percent > 100) {
      return {
        ok: false,
        message: "A zonahataroknak 0 es 100 kozott kell maradniuk.",
      };
    }
    if (zone.end_percent <= zone.start_percent) {
      return {
        ok: false,
        message: "Minden zona vege nagyobb legyen a kezdetenel.",
      };
    }
    if (zone.length_mm <= 0 || zone.length_mm > 25) {
      return {
        ok: false,
        message: "A hossz 0 es 25 mm kozott lehet.",
      };
    }
  }

  if (zones[0].start_percent !== 0 || zones[zones.length - 1].end_percent !== 100) {
    return {
      ok: false,
      message: "A zonaknak 0-tol 100-ig kell fedniuk a lashmapet.",
    };
  }

  for (let index = 1; index < zones.length; index += 1) {
    if (zones[index].start_percent !== zones[index - 1].end_percent) {
      return {
        ok: false,
        message: "A zonahatarok kozott nem maradhat hezag vagy atfedes.",
      };
    }
  }

  return {
    ok: true,
    lashmap: {
      ...draft,
      name,
      notes: normalizeOptionalText(draft.notes),
      zones,
    },
  };
}

function normalizeOptionalText(value: string | null): string | null {
  const text = value?.trim() ?? "";
  return text || null;
}

function curlOptions(currentCurl: string) {
  return CURL_OPTIONS.includes(currentCurl)
    ? CURL_OPTIONS
    : [currentCurl, ...CURL_OPTIONS];
}

function readNumber(value: string, fallback: number) {
  const nextValue = Number(value);
  return Number.isFinite(nextValue) ? nextValue : fallback;
}

function clampPercent(value: number) {
  return Math.min(Math.max(value, 0), 100);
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
