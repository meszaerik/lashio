"use client";

import {
  ChevronDown,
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
import { FormEvent, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { LashmapPreview } from "@/components/LashmapPreview";
import { readApiError } from "@/lib/api-errors";
import { buildClientApiUrl } from "@/lib/client-api";
import {
  sourceLabelByValue,
  stylingLabel,
  stylingLabelByValue,
  type Lashmap,
  type LashmapSubzone,
  type LashmapZone,
  type StylingType,
} from "@/lib/lashmaps";
import {
  EYE_SIDE_LABELS,
  MAX_SUBZONES_PER_ZONE,
  cloneZones,
  curlOptions,
  deleteSubzoneFromZone,
  formatSubzoneLabel,
  formatZoneLabel,
  normalizeLashmap,
  normalizeMainZones,
  readWholeNumber,
  renumberSubzones,
  updateZonesForSide,
  validateDraft,
  type EyeSide,
} from "./lashmap-editor-model";

type LashmapEditorProps = {
  initialLashmap: Lashmap;
};

type ClientOption = {
  id: number;
  workspace_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  external_client_id: string | null;
};

const STYLING_OPTIONS = Object.keys(stylingLabelByValue) as StylingType[];

function isKnownStyling(value: string): boolean {
  const lower = value.toLocaleLowerCase("hu-HU");
  return STYLING_OPTIONS.some(
    (option) =>
      option === value ||
      (stylingLabelByValue[option] ?? "").toLocaleLowerCase("hu-HU") === lower,
  );
}

export function LashmapEditor({ initialLashmap }: LashmapEditorProps) {
  const router = useRouter();
  const [draft, setDraft] = useState<Lashmap>(() => normalizeLashmap(initialLashmap));
  const [clients, setClients] = useState<ClientOption[]>([]);
  const [isLoadingClients, setIsLoadingClients] = useState(false);
  const [clientMessage, setClientMessage] = useState("");
  const [clientSearchQuery, setClientSearchQuery] = useState("");
  const [isClientSearchOpen, setIsClientSearchOpen] = useState(false);
  const [stylingSearchQuery, setStylingSearchQuery] = useState("");
  const [isStylingSearchOpen, setIsStylingSearchOpen] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isError, setIsError] = useState(false);
  const [message, setMessage] = useState("Mentésre kész.");

  useEffect(() => {
    let isCancelled = false;

    async function loadClients() {
      setIsLoadingClients(true);
      setClientMessage("");
      const url = new URL("/clients", buildClientApiUrl("/"));
      url.searchParams.set("workspace_id", String(draft.workspace_id));

      try {
        const response = await fetch(url, { cache: "no-store" });
        if (!response.ok) {
          if (!isCancelled) {
            setClientMessage(await readApiError(response));
          }
          return;
        }

        const result = (await response.json()) as ClientOption[];
        if (!isCancelled) {
          setClients(result);
        }
      } catch {
        if (!isCancelled) {
          setClientMessage("A vendéglista nem erheto el.");
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingClients(false);
        }
      }
    }

    void loadClients();
    return () => {
      isCancelled = true;
    };
  }, [draft.workspace_id]);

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
  const selectedClient = useMemo(
    () => clients.find((client) => client.id === draft.client_id) ?? null,
    [clients, draft.client_id],
  );

  const filteredStylings = useMemo(() => {
    const q = stylingSearchQuery.trim();
    const qLower = q.toLocaleLowerCase("hu-HU");
    const known = STYLING_OPTIONS.map((value) => ({
      value,
      label: stylingLabelByValue[value] ?? value,
      isCustom: false,
    }));
    const matches = qLower
      ? known.filter((item) =>
          item.label.toLocaleLowerCase("hu-HU").includes(qLower),
        )
      : known;
    const hasExactLabel = known.some(
      (item) => item.label.toLocaleLowerCase("hu-HU") === qLower,
    );
    if (q && !hasExactLabel) {
      matches.push({ value: q, label: q, isCustom: true });
    }
    return matches;
  }, [stylingSearchQuery]);

  const filteredClients = useMemo(() => {
    const q = clientSearchQuery.trim().toLocaleLowerCase("hu-HU");
    if (!q) return clients.slice(0, 20);
    return clients
      .filter((client) =>
        [
          client.name,
          client.phone ?? "",
          client.email ?? "",
          client.external_client_id ?? "",
        ]
          .join(" ")
          .toLocaleLowerCase("hu-HU")
          .includes(q),
      )
      .slice(0, 20);
  }, [clients, clientSearchQuery],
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

    const isNewDraft = draft.id === 0;
    setIsSaving(true);
    setIsError(false);
    setMessage(isNewDraft ? "Új lashmap mentése..." : "Mentés folyamatban...");

    try {
      const response = await fetch(
        isNewDraft ? "/api/lashmaps" : `/api/lashmaps/${draft.id}`,
        {
          body: JSON.stringify(
            isNewDraft
              ? {
                  workspace_id: validation.lashmap.workspace_id,
                  client_id: validation.lashmap.client_id,
                  name: validation.lashmap.name,
                  styling_type: validation.lashmap.styling_type,
                  source: "manual",
                  version: 1,
                  notes: validation.lashmap.notes,
                  zones: validation.lashmap.zones,
                  is_asymmetric: validation.lashmap.is_asymmetric,
                  left_zones: validation.lashmap.left_zones,
                }
              : {
                  client_id: validation.lashmap.client_id,
                  name: validation.lashmap.name,
                  styling_type: validation.lashmap.styling_type,
                  notes: validation.lashmap.notes,
                  zones: validation.lashmap.zones,
                  is_asymmetric: validation.lashmap.is_asymmetric,
                  left_zones: validation.lashmap.left_zones,
                },
          ),
          headers: {
            "Content-Type": "application/json",
          },
          method: isNewDraft ? "POST" : "PATCH",
        },
      );

      if (!response.ok) {
        setIsError(true);
        setMessage(await readApiError(response));
        return;
      }

      const saved = (await response.json()) as Lashmap;
      if (isNewDraft) {
        setMessage("Új lashmap létrehozva, megnyitás szerkesztésre...");
        router.push(`/lashmaps/${saved.id}`);
        return;
      }
      setDraft(normalizeLashmap(saved));
      setMessage("Lashmap mentve a vendéghez.");
      router.refresh();
    } catch {
      setIsError(true);
      setMessage("A backend jelenleg nem válaszol.");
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
    setMessage("Sablon mentése folyamatban...");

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
          is_asymmetric: false,
          left_zones: null,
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
      setMessage(`Szimmetrikus sablon mentve: #${created.id}.`);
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
    void saveToClient();
  }

  function renderEyeEditor(side: EyeSide, zones: LashmapZone[]) {
    const sideLabel = EYE_SIDE_LABELS[side];

    return (
      <section className="lashmap-eye-editor-section" aria-label={`${sideLabel} szerkesztése`}>
        <div className="lashmap-eye-editor-heading">
          <h3>{sideLabel}</h3>
        </div>

        <div className="lashmap-editor-zone-list">
          {zones.map((zone) => (
            <details
              className="lashmap-zone-card lashmap-editor-zone lashmap-editor-collapse lashmap-editor-zone-collapse"
              key={`${side}-${zone.zone_index}`}
            >
              <summary className="lashmap-editor-zone-summary">
                <strong>{formatZoneLabel(zone.zone_index)}</strong>
                <span>
                  {zone.subzones.length === 0
                    ? `${zone.length_mm} mm · ${zone.curl}`
                    : `${zone.subzones.length} alzóna`}
                </span>
                <ChevronDown aria-hidden="true" size={16} strokeWidth={2} />
              </summary>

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
                        Ív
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
                  <strong>Alzónák</strong>
                  <span>{zone.subzones.length}/{MAX_SUBZONES_PER_ZONE}</span>
                  <button
                    aria-label={`${sideLabel} ${zone.zone_index}. zónához alzóna hozzáadása`}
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
                            Ív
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
                          )} alzóna törlése`}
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
            </details>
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
            {stylingLabel(draft.styling_type)}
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
              <LashmapPreview eyeSide="left" lashmap={leftPreviewLashmap} />
            </section>
          ) : null}
        </div>
      </div>

      <aside className="lashmap-zone-panel lashmap-editor-panel" aria-label="Lashmap szerkesztő">
        <div className="lashmap-editor-title">
          <SlidersHorizontal aria-hidden="true" size={18} strokeWidth={1.9} />
          <h2>Szerkesztés</h2>
        </div>

        <details className="lashmap-editor-collapse" open={!selectedClient || !draft.name}>
          <summary className="lashmap-editor-collapse-summary">
            <div>
              <strong>Vendég és lashmap adatok</strong>
              <span>
                {selectedClient ? selectedClient.name : "Válassz vendéget"}
                {draft.name ? ` · ${draft.name}` : ""} · {stylingLabel(draft.styling_type)}
              </span>
            </div>
            <ChevronDown aria-hidden="true" size={18} strokeWidth={2} />
          </summary>

          <div className="lashmap-editor-collapse-body">
            <label className="review-field analysis-client-search">
              <span>Vendég</span>
              <input
                type="search"
                className="analysis-select"
                autoComplete="off"
                placeholder={
                  selectedClient
                    ? selectedClient.name
                    : "Név, telefon vagy külső ID keresése…"
                }
                value={clientSearchQuery}
                onChange={(event) => {
                  setClientSearchQuery(event.target.value);
                  setIsClientSearchOpen(true);
                }}
                onFocus={() => setIsClientSearchOpen(true)}
                onBlur={() => {
                  window.setTimeout(() => setIsClientSearchOpen(false), 150);
                }}
              />
              {isClientSearchOpen && filteredClients.length > 0 ? (
                <ul className="analysis-client-results" role="listbox">
                  {filteredClients.map((client) => (
                    <li
                      key={client.id}
                      role="option"
                      aria-selected={client.id === draft.client_id}
                      className={
                        "analysis-client-result" +
                        (client.id === draft.client_id ? " is-selected" : "")
                      }
                      onMouseDown={(event) => {
                        event.preventDefault();
                        updateDraft({ client_id: client.id });
                        setClientSearchQuery("");
                        setIsClientSearchOpen(false);
                      }}
                    >
                      <strong>{client.name}</strong>
                      <span>
                        {client.phone ?? "nincs telefon"}
                        {client.external_client_id
                          ? ` · külső ID: ${client.external_client_id}`
                          : ""}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : null}
              {isClientSearchOpen &&
              clientSearchQuery.trim() &&
              filteredClients.length === 0 ? (
                <p className="analysis-client-results-empty">
                  Nincs találat erre: „{clientSearchQuery.trim()}"
                </p>
              ) : null}
            </label>

            {selectedClient ? (
              <div className="analysis-client-summary lashmap-client-summary">
                <span>{selectedClient.phone ?? "nincs telefon"}</span>
                <span>{selectedClient.email ?? "nincs email"}</span>
                <span>
                  {selectedClient.external_client_id
                    ? `vendégkezelő ID: ${selectedClient.external_client_id}`
                    : "nincs vendégkezelő link"}
                </span>
              </div>
            ) : null}

            {clientMessage ? (
              <p className="analysis-client-message">{clientMessage}</p>
            ) : null}

            <label className="review-field analysis-client-search lashmap-styling-field">
              <span>Styling</span>
              {draft.styling_type ? (
                <div className="lashmap-styling-selected" aria-live="polite">
                  <span className="lashmap-styling-chip">
                    {stylingLabel(draft.styling_type)}
                  </span>
                  {!isKnownStyling(draft.styling_type) ? (
                    <span className="lashmap-styling-hint">Egyedi styling</span>
                  ) : null}
                </div>
              ) : null}
              <input
                type="search"
                className="analysis-select"
                autoComplete="off"
                placeholder={
                  draft.styling_type
                    ? "Válassz mást vagy írj be újat…"
                    : "Válassz vagy adj meg új stylingot…"
                }
                value={stylingSearchQuery}
                onChange={(event) => {
                  setStylingSearchQuery(event.target.value);
                  setIsStylingSearchOpen(true);
                }}
                onFocus={() => setIsStylingSearchOpen(true)}
                onBlur={(event) => {
                  const raw = event.target.value.trim();
                  window.setTimeout(() => {
                    if (raw) {
                      const match = STYLING_OPTIONS.find(
                        (option) =>
                          (stylingLabelByValue[option] ?? "").toLocaleLowerCase(
                            "hu-HU",
                          ) === raw.toLocaleLowerCase("hu-HU"),
                      );
                      updateDraft({ styling_type: match ?? raw });
                      setStylingSearchQuery("");
                    }
                    setIsStylingSearchOpen(false);
                  }, 150);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    const raw = event.currentTarget.value.trim();
                    if (raw) {
                      const match = STYLING_OPTIONS.find(
                        (option) =>
                          (stylingLabelByValue[option] ?? "").toLocaleLowerCase(
                            "hu-HU",
                          ) === raw.toLocaleLowerCase("hu-HU"),
                      );
                      updateDraft({ styling_type: match ?? raw });
                      setStylingSearchQuery("");
                      setIsStylingSearchOpen(false);
                      event.preventDefault();
                    }
                  }
                }}
              />
              {isStylingSearchOpen ? (
                <ul className="analysis-client-results" role="listbox">
                  {filteredStylings.map((option) => (
                    <li
                      key={option.value}
                      role="option"
                      aria-selected={option.value === draft.styling_type}
                      className={
                        "analysis-client-result" +
                        (option.value === draft.styling_type ? " is-selected" : "")
                      }
                      onMouseDown={(event) => {
                        event.preventDefault();
                        updateDraft({ styling_type: option.value });
                        setStylingSearchQuery("");
                        setIsStylingSearchOpen(false);
                      }}
                    >
                      <strong>{option.label}</strong>
                      {option.isCustom ? (
                        <span>Új styling létrehozása</span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              ) : null}
            </label>

            <div className="review-field">
              <label htmlFor="lashmap-name">Azonosító</label>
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
          </div>
        </details>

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
              Szinkronizál
            </button>
          ) : null}
        </div>

        {leftZones ? renderEyeEditor("left", leftZones) : null}

        <div className="review-actions" aria-label="Lashmap mentése">
          <button
            className="review-action-button review-action-primary"
            disabled={isSaving}
            type="submit"
          >
            <Save aria-hidden="true" size={17} strokeWidth={1.9} />
            Mentés vendéghez
          </button>
          <button
            className="review-action-button"
            disabled={isSaving}
            onClick={() => void saveAsTemplate()}
            type="button"
          >
            <CopyPlus aria-hidden="true" size={17} strokeWidth={1.9} />
            Sablonként mentés
          </button>
        </div>

        <p className={`review-message${isError ? " error" : ""}`} aria-live="polite">
          {message}
        </p>
      </aside>
    </form>
  );
}
