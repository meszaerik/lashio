import {
  AlertTriangle,
  ArrowLeft,
  BookOpenCheck,
  CheckCircle2,
  CircleDot,
  FileText,
  ListFilter,
  Plus,
  RotateCcw,
  Search,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import {
  EyeShapeGuideStatus,
  EyeShapeGuideSummary,
  buildApiUrl,
  guideStatusLabelByValue,
} from "@/lib/eye-shape-guides";

export const metadata: Metadata = {
  title: "Szemforma utmutatok",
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
  { value: "draft", label: "Vazlat", Icon: CircleDot },
  { value: "needs_revision", label: "Javitando", Icon: RotateCcw },
  { value: "approved", label: "Jovahagyva", Icon: CheckCircle2 },
];

export default async function EyeShapeGuideAdminPage({
  searchParams,
}: EyeShapeGuideAdminPageProps) {
  const params = (await searchParams) ?? {};
  const activeStatus = parseStatus(firstParam(params.status));
  const query = normalizeQuery(firstParam(params.q));
  const { guides, error } = await fetchEyeShapeGuides(activeStatus, query);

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
          <p className="eyebrow">Szemforma utmutatok</p>
          <h1 id="eye-shape-guides-title">EyeShapeGuide admin</h1>
        </div>
        <div className="admin-count" aria-label="Talalatok">
          <strong>{guides.length}</strong>
          <span>guide</span>
        </div>
      </header>

      <section className="guide-admin-actions" aria-label="Szemforma utmutato muveletek">
        <Link className="review-action-button review-action-primary" href="/admin/eye-shape-guides/new">
          <Plus aria-hidden="true" size={17} strokeWidth={1.9} />
          Uj utmutato
        </Link>
        <Link className="review-action-button" href="/admin/knowledge">
          <BookOpenCheck aria-hidden="true" size={17} strokeWidth={1.9} />
          Jovahagyott tudastar
        </Link>
      </section>

      <section className="admin-filter-band" aria-label="Szemforma utmutato szurok">
        <div className="filter-group">
          <div className="filter-heading">
            <ListFilter aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Statusz</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeStatus ? "page" : undefined}
              className="filter-chip"
              href={filterHref({ status: null })}
            >
              Osszes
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
            <span>Kereses</span>
            <input
              defaultValue={query ?? ""}
              id="guide-q"
              name="q"
              placeholder="Szemforma, slug vagy styling cel"
              type="search"
            />
          </label>
          <button className="approved-search-action" type="submit">
            <Search aria-hidden="true" size={17} strokeWidth={1.9} />
            Kereses
          </button>
          <Link className="approved-search-reset" href={filterHref({ q: null })}>
            <RotateCcw aria-hidden="true" size={16} strokeWidth={1.9} />
            Torles
          </Link>
        </form>
      </section>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elerheto</h2>
          <p>{error}</p>
        </section>
      ) : guides.length === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs szemforma utmutato</h2>
          <p>Modositsd a keresest vagy hozz letre uj utmutatot.</p>
        </section>
      ) : (
        <section className="guide-list" aria-label="Szemforma utmutatok">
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
                <span className="knowledge-type">{guide.slug}</span>
              </div>
              <h2>{guide.name_hu}</h2>
              <p>{guide.styling_goal ?? "Meg kitoltendo szakmai vazlat."}</p>
              <div className="guide-card-meta">
                <span>{guide.linked_knowledge_item_count} approved forraselem</span>
                <span>{sourcePageSummary(guide)}</span>
              </div>
            </Link>
          ))}
        </section>
      )}
    </main>
  );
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
        error: `API valasz: ${response.status}`,
      };
    }
    const guides = (await response.json()) as EyeShapeGuideSummary[];
    return { guides, error: null };
  } catch {
    return {
      guides: [],
      error: "A FastAPI backend jelenleg nem valaszol.",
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
    return "Nincs forrasoldal link";
  }
  const firstPage = guide.source_pages[0];
  const firstPageLabel = `${firstPage.source_document_name}, ${firstPage.source_page}. oldal`;
  if (guide.source_pages.length === 1) {
    return firstPageLabel;
  }
  return `${firstPageLabel} +${guide.source_pages.length - 1}`;
}
