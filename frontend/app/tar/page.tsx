import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Eye,
  FileText,
  ListFilter,
  Ruler,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import type { Metadata } from "next";
import {
  eyeDistanceLabelByValue,
  eyeShapeLabelByValue,
  stylingLabelByValue,
  type EyeDistanceType,
  type EyeShapeType,
  type LashmapTemplate,
  type StylingType,
} from "@/lib/lashmaps";

export const metadata: Metadata = {
  title: "Sablontár",
};

type SavedLashmapTemplate = {
  id: number;
  name: string;
  styling_type: StylingType;
  source: "ai" | "template" | "manual";
  notes: string | null;
  zones: Array<unknown>;
  is_asymmetric: boolean;
  left_zones: Array<unknown> | null;
};

type CatalogTab = "built_in" | "own";

type SearchParams = {
  tab?: string | string[];
  styling_type?: string | string[];
  eye_shape_type?: string | string[];
  eye_distance_type?: string | string[];
};

type TemplateCatalogPageProps = {
  searchParams?: Promise<SearchParams>;
};

type FilterOption<TValue extends string> = {
  value: TValue;
  label: string;
};

type FilterCategory = "styling" | "eye_shape" | "eye_distance";

type BuiltInFilterSelection = {
  stylingType?: StylingType;
  eyeShapeType?: EyeShapeType;
  eyeDistanceType?: EyeDistanceType;
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

const DEMO_LASHMAP_NAME = "Demo Cat Eye alap lashmap";

const stylingOptions: FilterOption<StylingType>[] = [
  { value: "doll", label: "Doll" },
  { value: "cat_eye", label: "Cat Eye" },
  { value: "squirrel", label: "Squirrel" },
  { value: "wet", label: "Wet" },
  { value: "lami", label: "Lami" },
  { value: "anime", label: "Anime" },
  { value: "fox", label: "Fox" },
  { value: "eyeliner", label: "Eyeliner" },
];

const eyeShapeOptions: FilterOption<EyeShapeType>[] = [
  { value: "almond", label: "mandula" },
  { value: "round", label: "kerek" },
  { value: "hooded", label: "rejtett szemhéjú" },
  { value: "deep_set", label: "mélyen ülő" },
  { value: "downturned", label: "lefelé ívelő" },
  { value: "protruding", label: "kidülledő" },
  { value: "sagging_lid", label: "megereszkedett szemhéjú" },
  { value: "small_narrow", label: "kicsi/keskeny" },
  { value: "low_brow", label: "alacsony szemöldök" },
];

const eyeDistanceOptions: FilterOption<EyeDistanceType>[] = [
  { value: "close_set", label: "közel ülő" },
  { value: "normal", label: "normál" },
  { value: "wide_set", label: "távol ülő" },
];

export default async function TemplateCatalogPage({
  searchParams,
}: TemplateCatalogPageProps) {
  const params = (await searchParams) ?? {};
  const activeTab = parseCatalogTab(firstParam(params.tab));
  const activeStyling = parseStylingType(firstParam(params.styling_type));
  const activeEyeShape = parseEyeShapeType(firstParam(params.eye_shape_type));
  const activeEyeDistance = parseEyeDistanceType(
    firstParam(params.eye_distance_type),
  );
  const builtInResult =
    activeTab === "built_in"
      ? await fetchLashmapTemplates(
          activeStyling,
          activeEyeShape,
          activeEyeDistance,
        )
      : { templates: [] as LashmapTemplate[], error: null };
  const builtInFilterResult =
    activeTab === "built_in" &&
    (activeStyling || activeEyeShape || activeEyeDistance)
      ? await fetchLashmapTemplates(undefined, undefined)
      : builtInResult;
  const ownResult =
    activeTab === "own"
      ? await fetchSavedLashmapTemplates(activeStyling)
      : { templates: [] as SavedLashmapTemplate[], error: null };
  const templates = builtInResult.templates;
  const filterTemplates = builtInFilterResult.templates;
  const savedTemplates = ownResult.templates;
  const activeError =
    activeTab === "built_in" ? builtInResult.error : ownResult.error;
  const activeCount =
    activeTab === "built_in" ? templates.length : savedTemplates.length;
  const builtInTemplatesForFilters =
    activeTab === "built_in" ? filterTemplates : [];

  function filterHref(next: {
    tab?: CatalogTab;
    stylingType?: StylingType | null;
    eyeShapeType?: EyeShapeType | null;
    eyeDistanceType?: EyeDistanceType | null;
  }) {
    const nextTab = next.tab ?? activeTab;
    const nextStyling =
      next.stylingType === undefined ? activeStyling : next.stylingType;
    const nextEyeShape =
      next.eyeShapeType === undefined ? activeEyeShape : next.eyeShapeType;
    const nextEyeDistance =
      next.eyeDistanceType === undefined
        ? activeEyeDistance
        : next.eyeDistanceType;
    const changedCategory = filterChangedCategory(next);
    const resolvedSelection =
      nextTab === "built_in"
        ? resolveBuiltInFilterSelection(
            {
              stylingType: nextStyling ?? undefined,
              eyeShapeType: nextEyeShape ?? undefined,
              eyeDistanceType: nextEyeDistance ?? undefined,
            },
            changedCategory,
            builtInTemplatesForFilters,
          )
        : {
            stylingType: nextStyling ?? undefined,
            eyeShapeType: nextEyeShape ?? undefined,
            eyeDistanceType: nextEyeDistance ?? undefined,
          };
    const urlParams = new URLSearchParams();
    if (nextTab !== "built_in") {
      urlParams.set("tab", nextTab);
    }
    if (resolvedSelection.stylingType) {
      urlParams.set("styling_type", resolvedSelection.stylingType);
    }
    if (nextTab === "built_in" && resolvedSelection.eyeShapeType) {
      urlParams.set("eye_shape_type", resolvedSelection.eyeShapeType);
    }
    if (nextTab === "built_in" && resolvedSelection.eyeDistanceType) {
      urlParams.set("eye_distance_type", resolvedSelection.eyeDistanceType);
    }
    const query = urlParams.toString();
    return query ? `/tar?${query}` : "/tar";
  }

  function isFilterOptionAvailable(
    category: FilterCategory,
    value: StylingType | EyeShapeType | EyeDistanceType,
  ) {
    if (activeTab !== "built_in") {
      return true;
    }
    const selection: BuiltInFilterSelection = {
      stylingType: activeStyling,
      eyeShapeType: activeEyeShape,
      eyeDistanceType: activeEyeDistance,
    };
    if (category === "styling") {
      selection.stylingType = value as StylingType;
    }
    if (category === "eye_shape") {
      selection.eyeShapeType = value as EyeShapeType;
    }
    if (category === "eye_distance") {
      selection.eyeDistanceType = value as EyeDistanceType;
    }
    return hasMatchingBuiltInTemplate(selection, builtInTemplatesForFilters);
  }

  function tabHref(tab: CatalogTab) {
    return filterHref({ tab });
  }

  return (
    <main className="admin-shell template-shell" aria-labelledby="template-catalog-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Styling & Lashmap tár</p>
          <h1 id="template-catalog-title">Sablontár</h1>
        </div>
        <div className="admin-count" aria-label="Találatok">
          <strong>{activeCount}</strong>
          <span>sablon</span>
        </div>
      </header>

      <nav className="template-tabs" aria-label="Sablontár nézet">
        <Link
          aria-current={activeTab === "built_in" ? "page" : undefined}
          className="template-tab"
          href={tabHref("built_in")}
        >
          <Sparkles aria-hidden="true" size={16} strokeWidth={1.9} />
          Sablontár
        </Link>
        <Link
          aria-current={activeTab === "own" ? "page" : undefined}
          className="template-tab"
          href={tabHref("own")}
        >
          <FileText aria-hidden="true" size={16} strokeWidth={1.9} />
          Saját sablonok
        </Link>
      </nav>

      <section
        className={
          activeTab === "own"
            ? "admin-filter-band admin-filter-band-single"
            : "admin-filter-band"
        }
        aria-label="Sablon szűrők"
      >
        <div className="filter-group" data-filter-group="styling">
          <div className="filter-heading">
            <ListFilter aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Styling</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeStyling ? "page" : undefined}
              className="filter-chip"
              data-filter-value="all"
              href={filterHref({ stylingType: null })}
            >
              Összes
            </Link>
            {stylingOptions.map(({ value, label }) => {
              const isAvailable = isFilterOptionAvailable("styling", value);
              return (
                <Link
                  aria-current={activeStyling === value ? "page" : undefined}
                  className={filterChipClassName(isAvailable)}
                  data-filter-value={value}
                  href={filterHref({ stylingType: value })}
                  key={value}
                >
                  {label}
                </Link>
              );
            })}
          </div>
        </div>

        {activeTab === "built_in" ? (
          <>
            <div className="filter-group" data-filter-group="eye_shape">
              <div className="filter-heading">
                <Eye aria-hidden="true" size={17} strokeWidth={1.9} />
                <span>Szemforma</span>
              </div>
              <div className="filter-scroll">
                <Link
                  aria-current={!activeEyeShape ? "page" : undefined}
                  className="filter-chip"
                  data-filter-value="all"
                  href={filterHref({ eyeShapeType: null })}
                >
                  Összes
                </Link>
                {eyeShapeOptions.map(({ value, label }) => {
                  const isAvailable = isFilterOptionAvailable("eye_shape", value);
                  return (
                    <Link
                      aria-current={activeEyeShape === value ? "page" : undefined}
                      className={filterChipClassName(isAvailable)}
                      data-filter-value={value}
                      href={filterHref({ eyeShapeType: value })}
                      key={value}
                    >
                      {label}
                    </Link>
                  );
                })}
              </div>
            </div>

            <div className="filter-group" data-filter-group="eye_distance">
              <div className="filter-heading">
                <Ruler aria-hidden="true" size={17} strokeWidth={1.9} />
                <span>Szemtávolság</span>
              </div>
              <div className="filter-scroll">
                <Link
                  aria-current={!activeEyeDistance ? "page" : undefined}
                  className="filter-chip"
                  data-filter-value="all"
                  href={filterHref({ eyeDistanceType: null })}
                >
                  Összes
                </Link>
                {eyeDistanceOptions.map(({ value, label }) => {
                  const isAvailable = isFilterOptionAvailable("eye_distance", value);
                  return (
                    <Link
                      aria-current={activeEyeDistance === value ? "page" : undefined}
                      className={filterChipClassName(isAvailable)}
                      data-filter-value={value}
                      href={filterHref({ eyeDistanceType: value })}
                      key={value}
                    >
                      {label}
                    </Link>
                  );
                })}
              </div>
            </div>
          </>
        ) : null}
      </section>

      {activeError ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elérhető</h2>
          <p>{activeError}</p>
        </section>
      ) : activeCount === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs találat</h2>
          <p>
            {activeTab === "built_in"
              ? "Válassz másik styling, szemforma vagy szemtávolság szűrőt."
              : "Még nincs saját mentett sablon."}
          </p>
        </section>
      ) : activeTab === "built_in" ? (
        <section className="template-list" aria-label="Lashmap sablonok">
          {templates.map((template) => (
            <article className="template-card template-card-compact" key={template.id}>
              <div className="template-card-topline">
                <span className="template-type">
                  <Sparkles aria-hidden="true" size={14} strokeWidth={1.9} />
                  {stylingLabelByValue[template.styling_type]}
                </span>
                <span className="template-eye">
                  <Eye aria-hidden="true" size={14} strokeWidth={1.9} />
                  {eyeShapeLabelByValue[template.eye_shape_type]}
                </span>
                <span className="template-eye">
                  <Ruler aria-hidden="true" size={14} strokeWidth={1.9} />
                  {eyeDistanceLabelByValue[template.eye_distance_type]}
                </span>
              </div>
              <h2>{template.name}</h2>
              <div className="template-card-actions">
                <Link
                  className="review-action-button"
                  href={`/tar/${template.id}`}
                >
                  Szerkesztés
                  <ArrowRight aria-hidden="true" size={15} strokeWidth={1.9} />
                </Link>
              </div>
            </article>
          ))}
        </section>
      ) : (
        <section className="template-list" aria-label="Saját lashmap sablonok">
          {savedTemplates.map((template) => (
            <article className="template-card" key={template.id}>
              <div className="template-card-topline">
                <span className="template-type">
                  <Sparkles aria-hidden="true" size={14} strokeWidth={1.9} />
                  {stylingLabelByValue[template.styling_type]}
                </span>
                <span className="template-eye">
                  <Eye aria-hidden="true" size={14} strokeWidth={1.9} />
                  Szimmetrikus sablon
                </span>
              </div>
              <h2>{template.name}</h2>
              <p>{template.notes ?? "Saját mentett lashmap sablon."}</p>
              <div className="template-detail-band">
                <span>{template.zones.length} főzóna</span>
                <small>Aszimmetria vendégszinten szerkeszthető</small>
              </div>
              <div className="template-card-actions">
                <Link
                  className="review-action-button"
                  href={`/lashmaps/${template.id}`}
                >
                  Megnyitás
                  <ArrowRight aria-hidden="true" size={15} strokeWidth={1.9} />
                </Link>
              </div>
            </article>
          ))}
        </section>
      )}
    </main>
  );
}

async function fetchLashmapTemplates(
  stylingType: StylingType | undefined,
  eyeShapeType: EyeShapeType | undefined,
  eyeDistanceType?: EyeDistanceType | undefined,
): Promise<{ templates: LashmapTemplate[]; error: string | null }> {
  const url = new URL("/templates/lashmaps", API_BASE_URL);
  if (stylingType) {
    url.searchParams.set("styling_type", stylingType);
  }
  if (eyeShapeType) {
    url.searchParams.set("eye_shape_type", eyeShapeType);
  }
  if (eyeDistanceType) {
    url.searchParams.set("eye_distance_type", eyeDistanceType);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        templates: [],
        error: `API válasz: ${response.status}`,
      };
    }
    const templates = (await response.json()) as LashmapTemplate[];
    return { templates, error: null };
  } catch {
    return {
      templates: [],
      error: "A FastAPI backend jelenleg nem válaszol.",
    };
  }
}

async function fetchSavedLashmapTemplates(
  stylingType: StylingType | undefined,
): Promise<{ templates: SavedLashmapTemplate[]; error: string | null }> {
  const url = new URL("/lashmaps", API_BASE_URL);
  url.searchParams.set("source", "template");
  if (stylingType) {
    url.searchParams.set("styling_type", stylingType);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        templates: [],
        error: `API válasz: ${response.status}`,
      };
    }
    const templates = ((await response.json()) as SavedLashmapTemplate[]).filter(
      (template) => template.name !== DEMO_LASHMAP_NAME && !template.is_asymmetric,
    );
    return { templates, error: null };
  } catch {
    return {
      templates: [],
      error: "A FastAPI backend jelenleg nem válaszol.",
    };
  }
}

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function parseCatalogTab(value: string | undefined): CatalogTab {
  return value === "own" ? "own" : "built_in";
}

function parseStylingType(value: string | undefined): StylingType | undefined {
  return stylingOptions.some((option) => option.value === value)
    ? (value as StylingType)
    : undefined;
}

function parseEyeShapeType(value: string | undefined): EyeShapeType | undefined {
  return eyeShapeOptions.some((option) => option.value === value)
    ? (value as EyeShapeType)
    : undefined;
}

function parseEyeDistanceType(value: string | undefined): EyeDistanceType | undefined {
  return eyeDistanceOptions.some((option) => option.value === value)
    ? (value as EyeDistanceType)
    : undefined;
}

function filterChangedCategory(next: {
  stylingType?: StylingType | null;
  eyeShapeType?: EyeShapeType | null;
  eyeDistanceType?: EyeDistanceType | null;
}): FilterCategory | undefined {
  if (next.stylingType !== undefined) {
    return "styling";
  }
  if (next.eyeShapeType !== undefined) {
    return "eye_shape";
  }
  if (next.eyeDistanceType !== undefined) {
    return "eye_distance";
  }
  return undefined;
}

function resolveBuiltInFilterSelection(
  selection: BuiltInFilterSelection,
  changedCategory: FilterCategory | undefined,
  templates: LashmapTemplate[],
): BuiltInFilterSelection {
  if (!changedCategory || hasMatchingBuiltInTemplate(selection, templates)) {
    return selection;
  }

  let resolved = { ...selection };
  for (const category of resetOrderForChangedCategory(changedCategory)) {
    if (hasMatchingBuiltInTemplate(resolved, templates)) {
      return resolved;
    }
    resolved = resetFilterCategory(resolved, category);
  }
  return hasMatchingBuiltInTemplate(resolved, templates) ? resolved : selection;
}

function resetOrderForChangedCategory(
  changedCategory: FilterCategory,
): FilterCategory[] {
  if (changedCategory === "styling") {
    return ["eye_distance", "eye_shape"];
  }
  if (changedCategory === "eye_distance") {
    return ["styling", "eye_shape"];
  }
  return ["styling", "eye_distance"];
}

function resetFilterCategory(
  selection: BuiltInFilterSelection,
  category: FilterCategory,
): BuiltInFilterSelection {
  if (category === "styling") {
    return { ...selection, stylingType: undefined };
  }
  if (category === "eye_shape") {
    return { ...selection, eyeShapeType: undefined };
  }
  return { ...selection, eyeDistanceType: undefined };
}

function hasMatchingBuiltInTemplate(
  selection: BuiltInFilterSelection,
  templates: LashmapTemplate[],
): boolean {
  return templates.some((template) => {
    if (
      selection.stylingType &&
      template.styling_type !== selection.stylingType
    ) {
      return false;
    }
    if (
      selection.eyeShapeType &&
      template.eye_shape_type !== selection.eyeShapeType
    ) {
      return false;
    }
    if (
      selection.eyeDistanceType &&
      template.eye_distance_type !== selection.eyeDistanceType
    ) {
      return false;
    }
    return true;
  });
}

function filterChipClassName(isAvailable: boolean): string {
  return isAvailable ? "filter-chip" : "filter-chip filter-chip-muted";
}
