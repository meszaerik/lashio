import {
  AlertTriangle,
  ArrowLeft,
  BookOpenCheck,
  CheckCircle2,
  CircleDot,
  Eye,
  FileText,
  ListFilter,
  Plus,
  RotateCcw,
  MoveVertical,
  Ruler,
  Scale,
  Search,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import {
  EyeShapeGuideStatus,
  EyeShapeGuideSummary,
  buildApiUrl,
  guideCategoryForEyeShapeType,
  guideCategoryLabelForEyeShapeType,
  guideStatusLabelByValue,
} from "@/lib/eye-shape-guides";

export const metadata: Metadata = {
  title:
    "Szemforma, szemtávolság, szemhéj, szemmélység, szimmetria és szemöldök magasság útmutatók",
};

type SearchParams = {
  status?: string | string[];
  q?: string | string[];
};

type EyeShapeGuideAdminPageProps = {
  searchParams?: Promise<SearchParams>;
};

type StatusOption = {
  value: EyeShapeGuideStatus;
  label: string;
  Icon: LucideIcon;
};

const statusOptions: StatusOption[] = [
  { value: "draft", label: "Vázlat", Icon: CircleDot },
  { value: "needs_revision", label: "Javítandó", Icon: RotateCcw },
  { value: "approved", label: "Jóváhagyva", Icon: CheckCircle2 },
];

const almondVariantGuideSlugs = new Set([
  "flat_almond",
  "normal_almond",
  "round_almond",
]);

const almondVariantLabels = [
  "laposabb",
  "szabályos/normál",
  "kerekebb",
];

export default async function EyeShapeGuideAdminPage({
  searchParams,
}: EyeShapeGuideAdminPageProps) {
  const params = (await searchParams) ?? {};
  const activeStatus = parseStatus(firstParam(params.status));
  const query = normalizeQuery(firstParam(params.q));
  const { guides, error } = await fetchEyeShapeGuides(activeStatus, query);
  const visibleGuides = guides.filter((guide) => !isAlmondVariantGuide(guide));
  const eyeShapeGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "eye_shape",
  );
  const eyeDistanceGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "eye_distance",
  );
  const eyelidGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "eyelid",
  );
  const eyeDepthGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "eye_depth",
  );
  const symmetryGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "symmetry",
  );
  const browHeightGuides = visibleGuides.filter(
    (guide) => guideCategoryForEyeShapeType(guide.eye_shape_type) === "brow_height",
  );

  function filterHref(next: {
    status?: EyeShapeGuideStatus | null;
    q?: string | null;
  }) {
    const nextStatus = next.status === undefined ? activeStatus : next.status;
    const nextQuery = next.q === undefined ? query : next.q;
    const urlParams = new URLSearchParams();
    if (nextStatus) {
      urlParams.set("status", nextStatus);
    }
    if (nextQuery) {
      urlParams.set("q", nextQuery);
    }
    const search = urlParams.toString();
    return search ? `/admin/eye-shape-guides?${search}` : "/admin/eye-shape-guides";
  }

  return (
    <main className="admin-shell guide-shell" aria-labelledby="eye-shape-guides-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Szakmai útmutatók</p>
          <h1 id="eye-shape-guides-title">
            Szemforma, szemtávolság, szemhéj, szemmélység, szimmetria és
            szemöldök magasság
          </h1>
        </div>
        <div className="admin-count" aria-label="Találatok">
          <strong>{visibleGuides.length}</strong>
          <span>útmutató</span>
        </div>
      </header>

      <section className="guide-admin-actions" aria-label="Útmutató műveletek">
        <Link className="review-action-button review-action-primary" href="/admin/eye-shape-guides/new">
          <Plus aria-hidden="true" size={17} strokeWidth={1.9} />
          Új útmutató
        </Link>
        <Link className="review-action-button" href="/admin/knowledge">
          <BookOpenCheck aria-hidden="true" size={17} strokeWidth={1.9} />
          Jóváhagyott tudástár
        </Link>
      </section>

      <section className="admin-filter-band" aria-label="Útmutató szűrők">
        <div className="filter-group">
          <div className="filter-heading">
            <ListFilter aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Státusz</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeStatus ? "page" : undefined}
              className="filter-chip"
              href={filterHref({ status: null })}
            >
              Összes
            </Link>
            {statusOptions.map(({ value, label, Icon }) => (
              <Link
                aria-current={activeStatus === value ? "page" : undefined}
                className="filter-chip"
                href={filterHref({ status: value })}
                key={value}
              >
                <Icon aria-hidden="true" size={15} strokeWidth={1.9} />
                {label}
              </Link>
            ))}
          </div>
        </div>

        <form className="approved-search-form guide-search-form">
          {activeStatus ? <input name="status" type="hidden" value={activeStatus} /> : null}
          <label className="approved-search-field" htmlFor="guide-q">
            <span>Keresés</span>
            <input
              defaultValue={query ?? ""}
              id="guide-q"
              name="q"
              placeholder="Szemforma, szemtávolság, szemhéj, szemmélység, szimmetria, szemöldök magasság, slug vagy styling cél"
              type="search"
            />
          </label>
          <button className="approved-search-action" type="submit">
            <Search aria-hidden="true" size={17} strokeWidth={1.9} />
            Keresés
          </button>
          <Link className="approved-search-reset" href={filterHref({ q: null })}>
            <RotateCcw aria-hidden="true" size={16} strokeWidth={1.9} />
            Törlés
          </Link>
        </form>
      </section>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elérhető</h2>
          <p>{error}</p>
        </section>
      ) : visibleGuides.length === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs útmutató</h2>
          <p>Módosítsd a keresést vagy hozz létre új útmutatót.</p>
        </section>
      ) : (
        <div className="guide-group-stack">
          {eyeShapeGuides.length > 0 ? (
            <GuideGroup
              guides={eyeShapeGuides}
              icon="eye"
              title="Szemformák"
            />
          ) : null}

          {eyeDistanceGuides.length > 0 ? (
            <GuideGroup
              guides={eyeDistanceGuides}
              icon="ruler"
              title="Szemtávolság"
            />
          ) : null}

          {eyelidGuides.length > 0 ? (
            <GuideGroup
              guides={eyelidGuides}
              icon="eyelid"
              title="Szemhéj"
            />
          ) : null}

          {eyeDepthGuides.length > 0 ? (
            <GuideGroup
              guides={eyeDepthGuides}
              icon="eye_depth"
              title="Szemmélység"
            />
          ) : null}

          {symmetryGuides.length > 0 ? (
            <GuideGroup
              guides={symmetryGuides}
              icon="symmetry"
              title="Szimmetria"
            />
          ) : null}

          {browHeightGuides.length > 0 ? (
            <GuideGroup
              guides={browHeightGuides}
              icon="brow_height"
              title="Szemöldök magasság"
            />
          ) : null}
        </div>
      )}
    </main>
  );
}

function GuideGroup({
  guides,
  icon,
  title,
}: {
  guides: EyeShapeGuideSummary[];
  icon: "eye" | "ruler" | "eyelid" | "eye_depth" | "symmetry" | "brow_height";
  title: string;
}) {
  const Icon =
    icon === "ruler"
      ? Ruler
      : icon === "symmetry"
        ? Scale
        : icon === "brow_height"
          ? MoveVertical
          : Eye;

  return (
    <section className="guide-group-section" aria-label={title}>
      <div className="guide-group-heading">
        <Icon aria-hidden="true" size={18} strokeWidth={1.9} />
        <h2>{title}</h2>
        <span>{guides.length} útmutató</span>
      </div>

      <div className="guide-list">
        {guides.map((guide) => (
          <Link
            className="guide-card"
            href={`/admin/eye-shape-guides/${guide.id}`}
            key={guide.id}
          >
            <div className="guide-card-topline">
              <span className={`knowledge-status status-${guide.status}`}>
                {guideStatusLabelByValue[guide.status]}
              </span>
              <span className="knowledge-category">
                {guideCategoryLabelForEyeShapeType(guide.eye_shape_type)}
              </span>
              <span className="knowledge-type">{guide.slug}</span>
            </div>
            <h2>{guide.name_hu}</h2>
            <p>{guide.styling_goal ?? "Még kitöltendő szakmai vázlat."}</p>
            {isAlmondGuide(guide) ? (
              <div className="guide-almond-variants" aria-label="Mandula felismerési altípusok">
                <span>Felismerési altípusok</span>
                <div>
                  {almondVariantLabels.map((label) => (
                    <small key={label}>{label}</small>
                  ))}
                </div>
              </div>
            ) : null}
            <div className="guide-card-meta">
              <span>{guide.linked_knowledge_item_count} approved forráselem</span>
              <span>{sourcePageSummary(guide)}</span>
            </div>
          </Link>
        ))}
      </div>
    </section>
  );
}

function isAlmondVariantGuide(guide: EyeShapeGuideSummary): boolean {
  return (
    almondVariantGuideSlugs.has(guide.slug) ||
    almondVariantGuideSlugs.has(guide.eye_shape_type)
  );
}

function isAlmondGuide(guide: EyeShapeGuideSummary): boolean {
  return guide.slug === "almond" || guide.eye_shape_type === "almond";
}

async function fetchEyeShapeGuides(
  status: EyeShapeGuideStatus | undefined,
  q: string | undefined,
): Promise<{ guides: EyeShapeGuideSummary[]; error: string | null }> {
  const url = buildApiUrl("/eye-shape-guides");
  if (status) {
    url.searchParams.set("status", status);
  }
  if (q) {
    url.searchParams.set("q", q);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        guides: [],
        error: `API válasz: ${response.status}`,
      };
    }
    const guides = (await response.json()) as EyeShapeGuideSummary[];
    return { guides, error: null };
  } catch {
    return {
      guides: [],
      error: "A FastAPI backend jelenleg nem válaszol.",
    };
  }
}

function firstParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function normalizeQuery(value: string | undefined): string | undefined {
  const trimmedValue = value?.trim();
  return trimmedValue ? trimmedValue : undefined;
}

function parseStatus(value: string | undefined): EyeShapeGuideStatus | undefined {
  return statusOptions.some((option) => option.value === value)
    ? (value as EyeShapeGuideStatus)
    : undefined;
}

function sourcePageSummary(guide: EyeShapeGuideSummary): string {
  if (guide.source_pages.length === 0) {
    return "Nincs forrásoldal link";
  }
  const firstPage = guide.source_pages[0];
  const firstPageLabel = `${firstPage.source_document_name}, ${firstPage.source_page}. oldal`;
  if (guide.source_pages.length === 1) {
    return firstPageLabel;
  }
  return `${firstPageLabel} +${guide.source_pages.length - 1}`;
}
