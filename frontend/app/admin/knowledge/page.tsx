import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  CircleDot,
  FileText,
  ListFilter,
  RotateCcw,
  Search,
  Sparkles,
  XCircle,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Tudasbazis admin",
};

type KnowledgeStatus =
  | "pending_review"
  | "approved"
  | "needs_revision"
  | "rejected";

type KnowledgeType =
  | "styling_rule"
  | "eye_shape_rule"
  | "lashmap_pattern"
  | "curl_recommendation"
  | "warning";

type ExtractedKnowledgeItem = {
  id: number;
  source_document_id: number;
  extracted_page_id: number | null;
  rendered_page_id: number | null;
  source_page: number;
  item_type: KnowledgeType;
  status: KnowledgeStatus;
  title: string;
  body: string;
  source_quote: string | null;
  source_document_name: string | null;
  rendered_page_image_path: string | null;
  metadata: Record<string, unknown>;
};

type ApprovedKnowledgeTypeCoverage = {
  item_type: KnowledgeType;
  approved_count: number;
  source_document_count: number;
};

type ApprovedKnowledgeCoverage = {
  total_approved_count: number;
  ready_for_styling_recommendation: boolean;
  required_item_types: KnowledgeType[];
  missing_required_item_types: KnowledgeType[];
  by_type: ApprovedKnowledgeTypeCoverage[];
};

type SearchParams = {
  status?: string | string[];
  item_type?: string | string[];
  approved_q?: string | string[];
  approved_item_type?: string | string[];
};

type KnowledgeAdminPageProps = {
  searchParams?: Promise<SearchParams>;
};

type StatusOption = {
  value: KnowledgeStatus;
  label: string;
  Icon: LucideIcon;
};

type TypeOption = {
  value: KnowledgeType;
  label: string;
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

const statusOptions: StatusOption[] = [
  { value: "pending_review", label: "Ellenorzesre var", Icon: CircleDot },
  { value: "approved", label: "Jovahagyva", Icon: CheckCircle2 },
  { value: "needs_revision", label: "Javitando", Icon: RotateCcw },
  { value: "rejected", label: "Elutasitva", Icon: XCircle },
];

const typeOptions: TypeOption[] = [
  { value: "styling_rule", label: "Styling szabaly" },
  { value: "eye_shape_rule", label: "Szemforma szabaly" },
  { value: "lashmap_pattern", label: "Lashmap minta" },
  { value: "curl_recommendation", label: "Iv ajanlas" },
  { value: "warning", label: "Figyelmeztetes" },
];

const statusLabelByValue = Object.fromEntries(
  statusOptions.map((option) => [option.value, option.label]),
) as Record<KnowledgeStatus, string>;

const typeLabelByValue = Object.fromEntries(
  typeOptions.map((option) => [option.value, option.label]),
) as Record<KnowledgeType, string>;

export default async function KnowledgeAdminPage({
  searchParams,
}: KnowledgeAdminPageProps) {
  const params = (await searchParams) ?? {};
  const activeStatus = parseStatus(firstParam(params.status));
  const activeType = parseType(firstParam(params.item_type));
  const approvedQuery = normalizeQuery(firstParam(params.approved_q));
  const approvedType = parseType(firstParam(params.approved_item_type));
  const [reviewResult, approvedResult, coverageResult] = await Promise.all([
    fetchKnowledgeItems(activeStatus, activeType),
    fetchApprovedKnowledgeItems({
      itemType: approvedType,
      q: approvedQuery,
      limit: 100,
    }),
    fetchApprovedCoverage(),
  ]);
  const { items, error } = reviewResult;
  const approvedItems = approvedResult.items;
  const coverage = coverageResult.coverage;

  function filterHref(next: {
    status?: KnowledgeStatus | null;
    itemType?: KnowledgeType | null;
  }) {
    const nextStatus = next.status === undefined ? activeStatus : next.status;
    const nextType = next.itemType === undefined ? activeType : next.itemType;
    const urlParams = new URLSearchParams();
    if (nextStatus) {
      urlParams.set("status", nextStatus);
    }
    if (nextType) {
      urlParams.set("item_type", nextType);
    }
    const query = urlParams.toString();
    return query ? `/admin/knowledge?${query}` : "/admin/knowledge";
  }

  function approvedResetHref() {
    const urlParams = new URLSearchParams();
    if (activeStatus) {
      urlParams.set("status", activeStatus);
    }
    if (activeType) {
      urlParams.set("item_type", activeType);
    }
    const query = urlParams.toString();
    return query ? `/admin/knowledge?${query}` : "/admin/knowledge";
  }

  return (
    <main className="admin-shell" aria-labelledby="knowledge-admin-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Tudasbazis admin</p>
          <h1 id="knowledge-admin-title">Kinyert tudaselemek</h1>
        </div>
        <div className="admin-count" aria-label="Talalatok">
          <strong>{items.length}</strong>
          <span>elem</span>
        </div>
      </header>

      <section className="admin-filter-band" aria-label="Tudaselem szurok">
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

        <div className="filter-group">
          <div className="filter-heading">
            <Sparkles aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Tipus</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeType ? "page" : undefined}
              className="filter-chip"
              href={filterHref({ itemType: null })}
            >
              Osszes
            </Link>
            {typeOptions.map(({ value, label }) => (
              <Link
                aria-current={activeType === value ? "page" : undefined}
                className="filter-chip"
                href={filterHref({ itemType: value })}
                key={value}
              >
                {label}
              </Link>
            ))}
          </div>
        </div>
      </section>

      {coverage ? (
        <section className="knowledge-coverage-panel" aria-label="Jovahagyott tudastar allapota">
          <div className="knowledge-coverage-header">
            <div>
              <span className="knowledge-type">4.4 elokeszites</span>
              <h2>Jovahagyott tudastar</h2>
            </div>
            <span
              className={`knowledge-status ${
                coverage.ready_for_styling_recommendation
                  ? "status-approved"
                  : "status-needs_revision"
              }`}
            >
              {coverage.ready_for_styling_recommendation
                ? "Minimum kesz"
                : "Hianyos alap"}
            </span>
          </div>

          <div className="knowledge-coverage-summary">
            <BarChart3 aria-hidden="true" size={19} strokeWidth={1.9} />
            <div>
              <strong>{coverage.total_approved_count} jovahagyott elem</strong>
              <span>
                {coverage.missing_required_item_types.length === 0
                  ? "A 4.4 minimum tudastipusai mind rendelkeznek jovahagyott elemmel."
                  : `Hianyzo minimum: ${coverage.missing_required_item_types
                      .map((itemType) => typeLabelByValue[itemType])
                      .join(", ")}.`}
              </span>
            </div>
          </div>

          <div className="knowledge-coverage-grid">
            {coverage.by_type.map((item) => (
              <Link
                className="knowledge-coverage-type"
                href={filterHref({ status: "approved", itemType: item.item_type })}
                key={item.item_type}
              >
                <span>{typeLabelByValue[item.item_type]}</span>
                <strong>{item.approved_count}</strong>
                <small>{item.source_document_count} forras PDF</small>
              </Link>
            ))}
          </div>
        </section>
      ) : coverageResult.error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Jovahagyott tudastar riport nem elerheto</h2>
          <p>{coverageResult.error}</p>
        </section>
      ) : null}

      <section className="approved-search-section" aria-label="Jovahagyott tudastar kereso">
        <div className="approved-search-heading">
          <div>
            <span className="knowledge-type">Csak jovahagyott</span>
            <h2>Jovahagyott tudastar</h2>
          </div>
          <span className="knowledge-status status-approved">
            {approvedItems.length} elem
          </span>
        </div>

        <form className="approved-search-form">
          {activeStatus ? <input name="status" type="hidden" value={activeStatus} /> : null}
          {activeType ? <input name="item_type" type="hidden" value={activeType} /> : null}
          <label className="approved-search-field" htmlFor="approved-q">
            <span>Kereses</span>
            <input
              defaultValue={approvedQuery ?? ""}
              id="approved-q"
              name="approved_q"
              placeholder="Cim, szabaly vagy forras idezet"
              type="search"
            />
          </label>
          <label className="approved-search-field" htmlFor="approved-item-type">
            <span>Tipus</span>
            <select
              defaultValue={approvedType ?? ""}
              id="approved-item-type"
              name="approved_item_type"
            >
              <option value="">Osszes tipus</option>
              {typeOptions.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <button className="approved-search-action" type="submit">
            <Search aria-hidden="true" size={17} strokeWidth={1.9} />
            Kereses
          </button>
          <Link className="approved-search-reset" href={approvedResetHref()}>
            <RotateCcw aria-hidden="true" size={16} strokeWidth={1.9} />
            Torles
          </Link>
        </form>

        {approvedResult.error ? (
          <div className="admin-empty-state approved-search-empty" aria-live="polite">
            <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
            <h2>Jovahagyott tudastar nem elerheto</h2>
            <p>{approvedResult.error}</p>
          </div>
        ) : approvedItems.length === 0 ? (
          <div className="admin-empty-state approved-search-empty" aria-live="polite">
            <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
            <h2>Nincs talalat a jovahagyott tudastarban</h2>
            <p>Modositsd a keresest vagy a tipus szurot.</p>
          </div>
        ) : (
          <div className="approved-knowledge-list">
            {approvedItems.map((item) => (
              <Link
                className="approved-knowledge-item"
                href={`/admin/knowledge/${item.id}`}
                key={item.id}
              >
                <div className="approved-knowledge-item-topline">
                  <span className="knowledge-status status-approved">
                    {statusLabelByValue[item.status]}
                  </span>
                  <span className="knowledge-type">
                    {typeLabelByValue[item.item_type]}
                  </span>
                </div>
                <strong>{item.title}</strong>
                <p>{item.body}</p>
                {item.source_quote ? <small>{item.source_quote}</small> : null}
                <small>
                  {item.source_document_name ?? "Ismeretlen PDF"}, {item.source_page}. oldal
                </small>
              </Link>
            ))}
          </div>
        )}
      </section>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elerheto</h2>
          <p>{error}</p>
        </section>
      ) : items.length === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs megjelenitheto tudaselem</h2>
          <p>Az AI kinyeres utan itt jelennek meg az ellenorzesre varo elemek.</p>
        </section>
      ) : (
        <section className="knowledge-list" aria-label="Kinyert tudaselemek">
          {items.map((item) => (
            <Link className="knowledge-card knowledge-card-link" href={`/admin/knowledge/${item.id}`} key={item.id}>
              <div className="knowledge-card-main">
                <div className="knowledge-card-topline">
                  <span className={`knowledge-status status-${item.status}`}>
                    {statusLabelByValue[item.status]}
                  </span>
                  <span className="knowledge-type">
                    {typeLabelByValue[item.item_type]}
                  </span>
                </div>
                <h2>{item.title}</h2>
                <p>{item.body}</p>
                {item.source_quote ? (
                  <blockquote>{item.source_quote}</blockquote>
                ) : null}
                <span className="knowledge-open-label">Reszletek</span>
              </div>

              <aside className="knowledge-source" aria-label="Forras">
                <span>{item.source_document_name ?? "Ismeretlen PDF"}</span>
                <strong>{item.source_page}. oldal</strong>
                {item.rendered_page_image_path ? (
                  <small>{item.rendered_page_image_path}</small>
                ) : null}
              </aside>
            </Link>
          ))}
        </section>
      )}
    </main>
  );
}

async function fetchApprovedCoverage(): Promise<{
  coverage: ApprovedKnowledgeCoverage | null;
  error: string | null;
}> {
  const url = new URL("/knowledge/approved-coverage", API_BASE_URL);

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        coverage: null,
        error: `API valasz: ${response.status}`,
      };
    }
    const coverage = (await response.json()) as ApprovedKnowledgeCoverage;
    return { coverage, error: null };
  } catch {
    return {
      coverage: null,
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

async function fetchApprovedKnowledgeItems({
  itemType,
  q,
  limit,
}: {
  itemType: KnowledgeType | undefined;
  q: string | undefined;
  limit: number;
}): Promise<{ items: ExtractedKnowledgeItem[]; error: string | null }> {
  const url = new URL("/knowledge/approved-items", API_BASE_URL);
  if (itemType) {
    url.searchParams.set("item_type", itemType);
  }
  if (q) {
    url.searchParams.set("q", q);
  }
  url.searchParams.set("limit", String(limit));

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        items: [],
        error: `API valasz: ${response.status}`,
      };
    }
    const items = (await response.json()) as ExtractedKnowledgeItem[];
    return { items, error: null };
  } catch {
    return {
      items: [],
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

async function fetchKnowledgeItems(
  status: KnowledgeStatus | undefined,
  itemType: KnowledgeType | undefined,
): Promise<{ items: ExtractedKnowledgeItem[]; error: string | null }> {
  const url = new URL("/knowledge/extracted-items", API_BASE_URL);
  if (status) {
    url.searchParams.set("status", status);
  }
  if (itemType) {
    url.searchParams.set("item_type", itemType);
  }

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        items: [],
        error: `API valasz: ${response.status}`,
      };
    }
    const items = (await response.json()) as ExtractedKnowledgeItem[];
    return { items, error: null };
  } catch {
    return {
      items: [],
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

function parseStatus(value: string | undefined): KnowledgeStatus | undefined {
  return statusOptions.some((option) => option.value === value)
    ? (value as KnowledgeStatus)
    : undefined;
}

function parseType(value: string | undefined): KnowledgeType | undefined {
  return typeOptions.some((option) => option.value === value)
    ? (value as KnowledgeType)
    : undefined;
}
