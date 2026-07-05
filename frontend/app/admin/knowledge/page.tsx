import {
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  CircleDot,
  ClipboardCheck,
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

type KnowledgeCategory = "styling_detail_candidates";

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
  review_notes: string | null;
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

type KnowledgeReviewIssueSeverity = "action" | "warning" | "info";

type KnowledgeReviewIssueType =
  | "missing_required_type"
  | "missing_source_quote"
  | "weak_source_quote"
  | "approved_too_short"
  | "duplicate_approved_title"
  | "pending_review"
  | "needs_revision"
  | "rejected";

type KnowledgeStatusCount = {
  status: KnowledgeStatus;
  count: number;
};

type KnowledgeReviewIssue = {
  issue_type: KnowledgeReviewIssueType;
  severity: KnowledgeReviewIssueSeverity;
  title: string;
  message: string;
  item_id: number | null;
  item_title: string | null;
  item_type: KnowledgeType | null;
  status: KnowledgeStatus | null;
  source_document_name: string | null;
  source_page: number | null;
  related_item_ids: number[];
};

type KnowledgeReviewReport = {
  total_item_count: number;
  approved_count: number;
  open_review_count: number;
  issue_count: number;
  returned_issue_count: number;
  status_counts: KnowledgeStatusCount[];
  missing_required_item_types: KnowledgeType[];
  issues: KnowledgeReviewIssue[];
};

type SearchParams = {
  status?: string | string[];
  item_type?: string | string[];
  category?: string | string[];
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

type CategoryOption = {
  value: KnowledgeCategory;
  label: string;
  generatedBy: string;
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

const categoryOptions: CategoryOption[] = [
  {
    value: "styling_detail_candidates",
    label: "Styling detail jeloltek",
    generatedBy: "styling_detail_candidates",
  },
];

const statusLabelByValue = Object.fromEntries(
  statusOptions.map((option) => [option.value, option.label]),
) as Record<KnowledgeStatus, string>;

const typeLabelByValue = Object.fromEntries(
  typeOptions.map((option) => [option.value, option.label]),
) as Record<KnowledgeType, string>;

const categoryLabelByValue = Object.fromEntries(
  categoryOptions.map((option) => [option.value, option.label]),
) as Record<KnowledgeCategory, string>;

const reviewSeverityLabelByValue: Record<KnowledgeReviewIssueSeverity, string> = {
  action: "Teendo",
  warning: "Figyelem",
  info: "Info",
};

export default async function KnowledgeAdminPage({
  searchParams,
}: KnowledgeAdminPageProps) {
  const params = (await searchParams) ?? {};
  const activeStatus = parseStatus(firstParam(params.status));
  const activeType = parseType(firstParam(params.item_type));
  const activeCategory = parseCategory(firstParam(params.category));
  const approvedQuery = normalizeQuery(firstParam(params.approved_q));
  const approvedType = parseType(firstParam(params.approved_item_type));
  const [reviewResult, approvedResult, coverageResult, adminReviewResult] =
    await Promise.all([
      fetchKnowledgeItems(activeStatus, activeType, activeCategory),
      fetchApprovedKnowledgeItems({
        itemType: approvedType,
        q: approvedQuery,
        limit: 100,
      }),
      fetchApprovedCoverage(),
      fetchKnowledgeAdminReviewReport(),
    ]);
  const { items, error } = reviewResult;
  const approvedItems = approvedResult.items;
  const coverage = coverageResult.coverage;
  const adminReviewReport = adminReviewResult.report;
  const firstReviewTaskIssue =
    adminReviewReport?.issues.find((issue) => issue.item_id) ?? null;
  const hasActiveReviewFilters = Boolean(activeStatus || activeType || activeCategory);

  function filterHref(next: {
    status?: KnowledgeStatus | null;
    itemType?: KnowledgeType | null;
    category?: KnowledgeCategory | null;
  }) {
    const nextStatus = next.status === undefined ? activeStatus : next.status;
    const nextType = next.itemType === undefined ? activeType : next.itemType;
    const nextCategory =
      next.category === undefined ? activeCategory : next.category;
    const urlParams = new URLSearchParams();
    if (nextStatus) {
      urlParams.set("status", nextStatus);
    }
    if (nextType) {
      urlParams.set("item_type", nextType);
    }
    if (nextCategory) {
      urlParams.set("category", nextCategory);
    }
    const query = urlParams.toString();
    return query ? `/admin/knowledge?${query}` : "/admin/knowledge";
  }

  function categoryHref(category: KnowledgeCategory | null) {
    if (!category) {
      return filterHref({ category: null });
    }
    return filterHref({
      status: activeStatus ?? "pending_review",
      itemType: activeType ?? "styling_rule",
      category,
    });
  }

  function approvedResetHref() {
    const urlParams = new URLSearchParams();
    if (activeStatus) {
      urlParams.set("status", activeStatus);
    }
    if (activeType) {
      urlParams.set("item_type", activeType);
    }
    if (activeCategory) {
      urlParams.set("category", activeCategory);
    }
    const query = urlParams.toString();
    return query ? `/admin/knowledge?${query}` : "/admin/knowledge";
  }

  function renderKnowledgeList() {
    if (error) {
      return (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Backend kapcsolat nem elerheto</h2>
          <p>{error}</p>
        </section>
      );
    }

    if (items.length === 0) {
      return (
        <section className="admin-empty-state" aria-live="polite">
          <FileText aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Nincs megjelenitheto tudaselem</h2>
          <p>Az AI kinyeres utan itt jelennek meg az ellenorzesre varo elemek.</p>
        </section>
      );
    }

    return (
      <section className="knowledge-list" aria-label="Kinyert tudaselemek">
        {items.map((item) => {
          const categoryLabel = knowledgeCategoryLabel(item);
          return (
            <Link
              className="knowledge-card knowledge-card-link"
              href={`/admin/knowledge/${item.id}`}
              key={item.id}
            >
              <div className="knowledge-card-main">
                <div className="knowledge-card-topline">
                  <span className={`knowledge-status status-${item.status}`}>
                    {statusLabelByValue[item.status]}
                  </span>
                  <span className="knowledge-type">
                    {typeLabelByValue[item.item_type]}
                  </span>
                  {categoryLabel ? (
                    <span className="knowledge-category">{categoryLabel}</span>
                  ) : null}
                </div>
                <h2>{item.title}</h2>
                <p>{item.body}</p>
                {item.source_quote ? <blockquote>{item.source_quote}</blockquote> : null}
                {item.review_notes ? (
                  <p className="knowledge-review-card-note">
                    Review: {item.review_notes}
                  </p>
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
          );
        })}
      </section>
    );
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

        <div className="filter-group">
          <div className="filter-heading">
            <ClipboardCheck aria-hidden="true" size={17} strokeWidth={1.9} />
            <span>Kategoria</span>
          </div>
          <div className="filter-scroll">
            <Link
              aria-current={!activeCategory ? "page" : undefined}
              className="filter-chip"
              href={categoryHref(null)}
            >
              Osszes
            </Link>
            {categoryOptions.map(({ value, label }) => (
              <Link
                aria-current={activeCategory === value ? "page" : undefined}
                className="filter-chip"
                href={categoryHref(value)}
                key={value}
              >
                {label}
              </Link>
            ))}
          </div>
        </div>
      </section>

      {hasActiveReviewFilters ? renderKnowledgeList() : null}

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
                href={filterHref({
                  status: "approved",
                  itemType: item.item_type,
                  category: null,
                })}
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

      {adminReviewReport ? (
        <section className="knowledge-review-panel" aria-label="Admin review queue">
          <div className="knowledge-review-header">
            <div>
              <span className="knowledge-type">Admin checklist</span>
              <h2>Admin review queue</h2>
            </div>
            <span
              className={`knowledge-status ${
                adminReviewReport.issue_count === 0
                  ? "status-approved"
                  : "status-needs_revision"
              }`}
            >
              {adminReviewReport.issue_count === 0 ? "Tiszta" : "Teendok"}
            </span>
          </div>

          <div className="knowledge-review-metrics">
            <div>
              <span>Osszes elem</span>
              <strong>{adminReviewReport.total_item_count}</strong>
            </div>
            <div>
              <span>Approved</span>
              <strong>{adminReviewReport.approved_count}</strong>
            </div>
            <div>
              <span>Nyitott review</span>
              <strong>{adminReviewReport.open_review_count}</strong>
            </div>
            <div>
              <span>Teendo</span>
              <strong>{adminReviewReport.issue_count}</strong>
            </div>
          </div>

          <div className="knowledge-review-status-row" aria-label="Statusz osszesito">
            {adminReviewReport.status_counts.map((item) => (
              <Link
                className={`knowledge-review-status status-${item.status}`}
                href={filterHref({
                  status: item.status,
                  itemType: null,
                  category: null,
                })}
                key={item.status}
              >
                <span>{statusLabelByValue[item.status]}</span>
                <strong>{item.count}</strong>
              </Link>
            ))}
          </div>

          {adminReviewReport.missing_required_item_types.length > 0 ? (
            <div className="knowledge-review-note">
              <AlertTriangle aria-hidden="true" size={17} strokeWidth={1.9} />
              <span>
                Hianyzo 4.4 minimum:{" "}
                {adminReviewReport.missing_required_item_types
                  .map((itemType) => typeLabelByValue[itemType])
                  .join(", ")}
              </span>
            </div>
          ) : null}

          {adminReviewReport.issues.length === 0 ? (
            <div className="knowledge-review-empty">
              <ClipboardCheck aria-hidden="true" size={20} strokeWidth={1.9} />
              <span>Nincs automatikusan jelzett admin teendo.</span>
            </div>
          ) : (
            <div className="knowledge-review-issue-list">
              {adminReviewReport.issues.map((issue, index) => {
                const isNextReviewTask = issue === firstReviewTaskIssue;
                const issueContent = (
                  <>
                    <div className="knowledge-review-issue-topline">
                      {isNextReviewTask ? (
                        <span className="review-next-chip">Kovetkezo</span>
                      ) : null}
                      <span className={`review-severity review-severity-${issue.severity}`}>
                        {reviewSeverityLabelByValue[issue.severity]}
                      </span>
                      {issue.item_type ? (
                        <span className="knowledge-type">
                          {typeLabelByValue[issue.item_type]}
                        </span>
                      ) : null}
                    </div>
                    <strong>{issue.title}</strong>
                    <p>{issue.message}</p>
                    <small>{reviewIssueMeta(issue)}</small>
                  </>
                );
                return issue.item_id ? (
                  <Link
                    className={`knowledge-review-issue${
                      isNextReviewTask ? " knowledge-review-issue-next" : ""
                    }`}
                    href={`/admin/knowledge/${issue.item_id}`}
                    key={`${issue.issue_type}-${issue.item_id}-${index}`}
                  >
                    {issueContent}
                  </Link>
                ) : (
                  <div
                    className="knowledge-review-issue"
                    key={`${issue.issue_type}-${issue.item_type ?? "global"}-${index}`}
                  >
                    {issueContent}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      ) : adminReviewResult.error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Admin review riport nem elerheto</h2>
          <p>{adminReviewResult.error}</p>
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
          {activeCategory ? (
            <input name="category" type="hidden" value={activeCategory} />
          ) : null}
          <label className="approved-search-field" htmlFor="approved-q">
            <span>Kereses</span>
            <input
              defaultValue={approvedQuery ?? ""}
              id="approved-q"
              name="approved_q"
              placeholder="Cim, szabaly, forras idezet vagy review jegyzet"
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
                {item.review_notes ? <small>Review: {item.review_notes}</small> : null}
                <small>
                  {item.source_document_name ?? "Ismeretlen PDF"}, {item.source_page}. oldal
                </small>
              </Link>
            ))}
          </div>
        )}
      </section>

      {hasActiveReviewFilters ? null : renderKnowledgeList()}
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

async function fetchKnowledgeAdminReviewReport(): Promise<{
  report: KnowledgeReviewReport | null;
  error: string | null;
}> {
  const url = new URL("/knowledge/admin-review-report", API_BASE_URL);
  url.searchParams.set("issue_limit", "50");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        report: null,
        error: `API valasz: ${response.status}`,
      };
    }
    const report = (await response.json()) as KnowledgeReviewReport;
    return { report, error: null };
  } catch {
    return {
      report: null,
      error: "A FastAPI backend jelenleg nem valaszol.",
    };
  }
}

async function fetchKnowledgeItems(
  status: KnowledgeStatus | undefined,
  itemType: KnowledgeType | undefined,
  category: KnowledgeCategory | undefined,
): Promise<{ items: ExtractedKnowledgeItem[]; error: string | null }> {
  const url = new URL("/knowledge/extracted-items", API_BASE_URL);
  if (status) {
    url.searchParams.set("status", status);
  }
  if (itemType) {
    url.searchParams.set("item_type", itemType);
  }
  const generatedBy = categoryGeneratedBy(category);
  if (generatedBy) {
    url.searchParams.set("generated_by", generatedBy);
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

function parseCategory(value: string | undefined): KnowledgeCategory | undefined {
  return categoryOptions.some((option) => option.value === value)
    ? (value as KnowledgeCategory)
    : undefined;
}

function categoryGeneratedBy(
  category: KnowledgeCategory | undefined,
): string | undefined {
  return categoryOptions.find((option) => option.value === category)?.generatedBy;
}

function knowledgeCategoryLabel(
  item: ExtractedKnowledgeItem,
): string | undefined {
  const generatedBy =
    typeof item.metadata.generated_by === "string"
      ? item.metadata.generated_by
      : undefined;
  const category = categoryOptions.find(
    (option) => option.generatedBy === generatedBy,
  );
  return category ? categoryLabelByValue[category.value] : undefined;
}

function reviewIssueMeta(issue: KnowledgeReviewIssue): string {
  const parts: string[] = [];
  if (issue.status) {
    parts.push(statusLabelByValue[issue.status]);
  }
  if (issue.item_title) {
    parts.push(issue.item_title);
  }
  if (issue.source_document_name && issue.source_page) {
    parts.push(`${issue.source_document_name}, ${issue.source_page}. oldal`);
  }
  if (issue.related_item_ids.length > 1) {
    parts.push(`Kapcsolodo elemek: ${issue.related_item_ids.join(", ")}`);
  }
  return parts.join(" / ") || "Altalanos tudastar teendo";
}
