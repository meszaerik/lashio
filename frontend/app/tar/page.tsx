import {
  AlertTriangle,
  ArrowLeft,
  Eye,
  FileText,
  ListFilter,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Sablontar",
};

type StylingType =
  | "doll"
  | "cat_eye"
  | "squirrel"
  | "wet"
  | "lami"
  | "anime"
  | "fox"
  | "eyeliner";

type EyeShapeType =
  | "flat_almond"
  | "round_almond"
  | "round"
  | "hooded"
  | "deep_set"
  | "downturned"
  | "wide_set"
  | "close_set"
  | "protruding"
  | "sagging_lid"
  | "small_narrow"
  | "asymmetric"
  | "low_brow";

type LashmapTemplate = {
  id: number;
  name: string;
  styling_type: StylingType;
  eye_shape_type: EyeShapeType;
  description: string;
  rationale: string;
  map_notes: string | null;
  is_builtin: boolean;
  metadata: Record<string, unknown>;
};

type SearchParams = {
  styling_type?: string | string[];
  eye_shape_type?: string | string[];
};

type TemplateCatalogPageProps = {
  searchParams?: Promise<SearchParams>;
};

type FilterOption<TValue extends string> = {
  value: TValue;
  label: string;
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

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
  { value: "flat_almond", label: "laposabb mandula" },
  { value: "round_almond", label: "kerekebb mandula" },
  { value: "round", label: "kerek" },
  { value: "hooded", label: "rejtett szemheju" },
  { value: "deep_set", label: "melyen ulo" },
  { value: "downturned", label: "lefele ivelo" },
  { value: "wide_set", label: "tavol ulo" },
  { value: "close_set", label: "kozel ulo" },
  { value: "protruding", label: "kidulledo" },
  { value: "sagging_lid", label: "megereszkedett szemheju" },
  { value: "small_narrow", label: "kicsi/keskeny" },
  { value: "asymmetric", label: "aszimmetrikus szem" },
  { value: "low_brow", label: "alacsony szemoldok" },
];

const stylingLabelByValue = Object.fromEntries(
  stylingOptions.map((option) => [option.value, option.label]),
) as Record<StylingType, string>;

const eyeShapeLabelByValue = Object.fromEntries(
  eyeShapeOptions.map((option) => [option.value, option.label]),
) as Record<EyeShapeType, string>;

export default async function TemplateCatalogPage({
  searchParams,
}: TemplateCatalogPageProps) {
  const params = (await searchParams) ?? {};
  const activeStyling = parseStylingType(firstParam(params.styling_type));
  const activeEyeShape = parseEyeShapeType(firstParam(params.eye_shape_type));
  const { templates, error } = await fetchLashmapTemplates(
    activeStyling,
    activeEyeShape,
  );

  function filterHref(next: {
    stylingType?: StylingType | null;
    eyeShapeType?: EyeShapeType | null;
  }) {
    const nextStyling =
      next.stylingType === undefined ? activeStyling : next.stylingType;
    const nextEyeShape =
      next.eyeShapeType === undefined ? activeEyeShape : next.eyeShapeType;
    const urlParams = new URLSearchParams();
    if (nextStyling) {
      urlParams.set("styling_type", nextStyling);
    }
    if (nextEyeShape) {
      urlParams.set("eye_shape_type", nextEyeShape);
    }
    const query = urlParams.toString();
    return query ? `/tar?${query}` : "/tar";
  }

  return (
    <main className="admin-shell template-shell" aria-labelledby="template-catalog-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Styling & Lashmap tar</p>
          <h1 id="template-catalog-title">Sablontar</h1>
        </div>
        <div className="admin-count" aria-label="Talalatok">
          <strong>{templates.length}</strong>
          <span>sablon</span>
        </div>
      </header>

      <section className="admin-filter-band" aria-label="Sablon szurok">
        <div className="filter-group">
          <div className="filter-heading">
            <ListFilter aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Styling</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeStyling ? "page" : undefined}
              className="filter-chip"
              href={filterHref({ stylingType: null })}
            >
              Osszes
            </Link>
            {stylingOptions.map(({ value, label }) => (
              <Link
                aria-current={activeStyling === value ? "page" : undefined}
                className="filter-chip"
                href={filterHref({ stylingType: value })}
                key={value}
              >
                {label}
              </Link>
            ))}
          </div>
        </div>

        <div className="filter-group">
          <div className="filter-heading">
            <Eye aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Szemforma</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeEyeShape ? "page" : undefined}
              className="filter-chip"
              href={filterHref({ eyeShapeType: null })}
            >
              Osszes
            </Link>
            {eyeShapeOptions.map(({ value, label }) => (
              <Link
                aria-current={activeEyeShape === value ? "page" : undefined}
                className="filter-chip"
                href={filterHref({ eyeShapeType: value })}
                key={value}
              >
                {label}
              </Link>
            ))}
          </div>
        </div>
      </section>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elerheto</h2>
          <p>{error}</p>
        </section>
      ) : templates.length === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs talalat</h2>
          <p>Valassz masik styling vagy szemforma szurot.</p>
        </section>
      ) : (
        <section className="template-list" aria-label="Lashmap sablonok">
          {templates.map((template) => (
            <article className="template-card" key={template.id}>
              <div className="template-card-topline">
                <span className="template-type">
                  <Sparkles aria-hidden="true" size={14} strokeWidth={1.9} />
                  {stylingLabelByValue[template.styling_type]}
                </span>
                <span className="template-eye">
                  <Eye aria-hidden="true" size={14} strokeWidth={1.9} />
                  {eyeShapeLabelByValue[template.eye_shape_type]}
                </span>
              </div>
              <h2>{template.name}</h2>
              <p>{template.description}</p>
              <div className="template-detail-band">
                <span>{template.rationale}</span>
                {template.map_notes ? <small>{template.map_notes}</small> : null}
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
): Promise<{ templates: LashmapTemplate[]; error: string | null }> {
  const url = new URL("/templates/lashmaps", API_BASE_URL);
  if (stylingType) {
    url.searchParams.set("styling_type", stylingType);
  }
  if (eyeShapeType) {
    url.searchParams.set("eye_shape_type", eyeShapeType);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        templates: [],
        error: `API valasz: ${response.status}`,
      };
    }
    const templates = (await response.json()) as LashmapTemplate[];
    return { templates, error: null };
  } catch {
    return {
      templates: [],
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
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
