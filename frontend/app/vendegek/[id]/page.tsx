import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Camera,
  Eye,
  Link2,
  Mail,
  NotebookText,
  Phone,
  Sparkles,
  UserRound,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  API_BASE_URL,
  sourceLabelByValue,
  stylingLabelByValue,
  type Lashmap,
} from "@/lib/lashmaps";
import { ClientLashmapActions } from "./ClientLashmapActions";

export const metadata: Metadata = {
  title: "Vendég adatlap",
};

type ClientIntegrationStatus = "unlinked" | "linked" | "imported" | "conflict";
type ReviewStatus = "pending_review" | "approved" | "corrected" | "rejected";
type PhotoType = "full_face" | "eye_closeup" | "side_profile" | "before" | "after";

type ClientProfile = {
  id: number;
  workspace_id: number;
  name: string;
  email: string | null;
  phone: string | null;
  notes: string | null;
  external_source: string | null;
  external_client_id: string | null;
  external_salon_id: string | null;
  integration_status: ClientIntegrationStatus;
  last_synced_at: string | null;
};

type ClientAnalysis = {
  analysis_id: number;
  workspace_id: number;
  client_id: number;
  client_name: string;
  created_at: string;
  review_status: ReviewStatus;
  confidence?: number | null;
  ai_suggested_eye_shape?: string | null;
  human_corrected_eye_shape?: string | null;
  effective_eye_shape?: string | null;
  ai_human_mismatch: boolean;
  needs_new_photo: boolean;
  can_start_styling: boolean;
  decision_basis: string;
  requires_caution: boolean;
  block_reason?: string | null;
  warning_count: number;
  retake_reason_count: number;
  warnings: string[];
  retake_reasons: string[];
  reviewer_notes?: string | null;
};

type ClientAnalysisReport = {
  workspace_id: number;
  items: ClientAnalysis[];
};

type ClientPhoto = {
  id: number;
  workspace_id: number;
  client_id: number;
  photo_type: PhotoType;
  created_at: string;
  original_filename: string | null;
  content_type: string | null;
  size_bytes: number | null;
  upload_batch_id: string | null;
  source_analysis_id: number | null;
};

type ClientPageProps = {
  params: Promise<{
    id: string;
  }>;
};

const integrationStatusLabels: Record<ClientIntegrationStatus, string> = {
  unlinked: "Nincs link",
  linked: "Osszekotve",
  imported: "Importalva",
  conflict: "Utkuzes",
};

const reviewStatusLabels: Record<ReviewStatus, string> = {
  pending_review: "Ellenorzesre var",
  approved: "Jóváhagyva",
  corrected: "Javítva",
  rejected: "Elutasitva",
};

const photoTypeLabels: Record<PhotoType, string> = {
  full_face: "Teljes arc",
  eye_closeup: "Szemközeli",
  side_profile: "Oldal/profil",
  before: "Előtte",
  after: "Utana",
};

const photoTypeSortOrder: Record<PhotoType, number> = {
  full_face: 1,
  eye_closeup: 2,
  side_profile: 3,
  before: 4,
  after: 5,
};

const decisionBasisLabels: Record<string, string> = {
  human_approved: "AI javaslat jóváhagyva",
  human_corrected: "Emberi javítás",
  high_confidence_unreviewed: "Magas bizonyosságu, review nelkul",
  pending_review: "Review-re var",
  rejected: "Elutasitva",
  needs_new_photo: "Új fotó kell",
  missing_eye_shape: "Hiányzó szemforma",
};

export default async function ClientDetailPage({ params }: ClientPageProps) {
  const { id } = await params;
  const clientId = Number(id);
  const validClientId = Number.isInteger(clientId) && clientId > 0;
  const [clientResult, photoResult, lashmapResult, analysisResult] = validClientId
    ? await Promise.all([
        fetchClient(clientId),
        fetchClientPhotos(clientId),
        fetchClientLashmaps(clientId),
        fetchClientAnalyses(clientId),
      ])
    : [
        { client: null, error: "Ervenytelen vendég azonosító." },
        { photos: [], error: null },
        { lashmaps: [], error: null },
        { analyses: [], error: null },
      ];
  const { client, error } = clientResult;
  const { photos, error: photoError } = photoResult;
  const { lashmaps, error: lashmapError } = lashmapResult;
  const { analyses, error: analysisError } = analysisResult;
  const photosByAnalysisId = groupPhotosByAnalysisId(photos);

  return (
    <main className="admin-shell client-detail-shell" aria-labelledby="client-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/vendegek" aria-label="Vissza a vendégekhez">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Vendég adatlap</p>
          <h1 id="client-title">{client?.name ?? "Vendég"}</h1>
        </div>
        <div className="admin-count" aria-label="Lashmapek">
          <strong>{lashmaps.length}</strong>
          <span>lashmap</span>
        </div>
      </header>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Vendég nem elérhető</h2>
          <p>{error}</p>
        </section>
      ) : client ? (
        <>
          <section className="client-detail-grid">
            <section className="client-profile-panel" aria-labelledby="client-data-title">
              <div className="client-section-heading">
                <UserRound aria-hidden="true" size={18} strokeWidth={1.9} />
                <h2 id="client-data-title">Alapadatok</h2>
              </div>
              <dl className="client-data-list">
                <div>
                  <dt>Telefon</dt>
                  <dd>
                    <Phone aria-hidden="true" size={14} strokeWidth={1.9} />
                    {client.phone ?? "-"}
                  </dd>
                </div>
                <div>
                  <dt>Email</dt>
                  <dd>
                    <Mail aria-hidden="true" size={14} strokeWidth={1.9} />
                    {client.email ?? "-"}
                  </dd>
                </div>
                <div>
                  <dt>Jegyzet</dt>
                  <dd>
                    <NotebookText aria-hidden="true" size={14} strokeWidth={1.9} />
                    {client.notes ?? "-"}
                  </dd>
                </div>
              </dl>
            </section>

            <section className="client-profile-panel" aria-labelledby="client-link-title">
              <div className="client-section-heading">
                <Link2 aria-hidden="true" size={18} strokeWidth={1.9} />
                <h2 id="client-link-title">Vendégkezelő kapcsolat</h2>
              </div>
              <dl className="client-data-list">
                <div>
                  <dt>Státusz</dt>
                  <dd>
                    <span className={`client-link-status status-${client.integration_status}`}>
                      {integrationStatusLabels[client.integration_status]}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>Forrás</dt>
                  <dd>{client.external_source ?? "-"}</dd>
                </div>
                <div>
                  <dt>Vendég ID</dt>
                  <dd>{client.external_client_id ?? "-"}</dd>
                </div>
                <div>
                  <dt>Szalon ID</dt>
                  <dd>{client.external_salon_id ?? "-"}</dd>
                </div>
                <div>
                  <dt>Utolso szinkron</dt>
                  <dd>{client.last_synced_at ?? "-"}</dd>
                </div>
              </dl>
            </section>
          </section>

          <section className="client-actions-row" aria-label="Vendég műveletek">
            <Link className="review-action-button" href={`/elemzes?client_id=${client.id}`}>
              <Camera aria-hidden="true" size={15} strokeWidth={1.9} />
              Új elemzés
            </Link>
          </section>

          <section className="client-analysis-section" aria-labelledby="client-analyses-title">
            <div className="client-section-heading">
              <Eye aria-hidden="true" size={18} strokeWidth={1.9} />
              <h2 id="client-analyses-title">AI elemzések</h2>
            </div>
            {photoError ? (
              <p className="review-message error">
                A fotók nem tolthetok be az elemzésekhez: {photoError}
              </p>
            ) : null}
            {analysisError ? (
              <section className="admin-empty-state" aria-live="polite">
                <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Elemzés lista nem elérhető</h2>
                <p>{analysisError}</p>
              </section>
            ) : analyses.length === 0 ? (
              <section className="admin-empty-state" aria-live="polite">
                <Eye aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Meg nincs AI elemzés</h2>
                <p>A vendéghez inditott fotóelemzések itt jelennek meg.</p>
              </section>
            ) : (
              <div className="client-analysis-list">
                {analyses.map((analysis) => {
                  const analysisPhotos =
                    photosByAnalysisId.get(analysis.analysis_id) ?? [];
                  return (
                    <article
                      className="client-analysis-card"
                      key={analysis.analysis_id}
                    >
                      <div className="client-analysis-card-main">
                        <div className="client-card-topline">
                          <span
                            className={`knowledge-status ${reviewStatusClassName(
                              analysis.review_status,
                            )}`}
                          >
                            {reviewStatusLabels[analysis.review_status]}
                          </span>
                          {analysis.needs_new_photo ? (
                            <span className="knowledge-status status-rejected">
                              Új fotó kell
                            </span>
                          ) : null}
                          {analysis.ai_human_mismatch ? (
                            <span className="knowledge-status status-needs_revision">
                              AI/ember eltérés
                            </span>
                          ) : null}
                        </div>
                        <h3>
                          <Link
                            className="client-analysis-title-link"
                            href={`/elemzes?client_id=${client.id}&analysis_id=${analysis.analysis_id}`}
                          >
                            Elemzés #{analysis.analysis_id}
                          </Link>
                        </h3>
                        <dl className="client-analysis-facts">
                          <div>
                            <dt>Datum</dt>
                            <dd>{formatAnalysisDate(analysis.created_at)}</dd>
                          </div>
                          <div>
                            <dt>Döntési szemforma</dt>
                            <dd>{analysis.effective_eye_shape ?? "nincs döntés"}</dd>
                          </div>
                          <div>
                            <dt>Bizonyosság</dt>
                            <dd>{formatConfidence(analysis.confidence)}</dd>
                          </div>
                          <div>
                            <dt>Állapot</dt>
                            <dd>
                              {decisionBasisLabels[analysis.decision_basis] ??
                                analysis.decision_basis}
                            </dd>
                          </div>
                        </dl>
                        {analysisPhotos.length > 0 ? (
                          <div
                            className="client-analysis-photo-block"
                            aria-label={`Elemzés #${analysis.analysis_id} fotói`}
                          >
                            <span className="client-analysis-photo-title">Fotók</span>
                            <div className="client-analysis-photo-list">
                              {analysisPhotos.map((photo) => (
                                <a
                                  className="client-analysis-photo-row"
                                  href={clientPhotoImageUrl(client, photo)}
                                  key={photo.id}
                                  rel="noreferrer"
                                  target="_blank"
                                >
                                  <span className="client-analysis-photo-thumb">
                                    <img
                                      alt={`${photoTypeLabels[photo.photo_type]} előnézet`}
                                      loading="lazy"
                                      src={clientPhotoImageUrl(client, photo)}
                                    />
                                  </span>
                                  <span className="client-analysis-photo-copy">
                                    <span>{photoTypeLabels[photo.photo_type]}</span>
                                    <strong>
                                      {photo.original_filename ?? "Előnézet"}
                                    </strong>
                                  </span>
                                  <small>{formatFileSize(photo.size_bytes)}</small>
                                </a>
                              ))}
                            </div>
                          </div>
                        ) : null}
                      </div>
                      <Link
                        className="client-analysis-open-link"
                        href={`/elemzes?client_id=${client.id}&analysis_id=${analysis.analysis_id}`}
                        aria-label={`Elemzés #${analysis.analysis_id} megnyitása`}
                      >
                        <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
                      </Link>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          <section className="client-lashmap-section" aria-labelledby="client-lashmaps-title">
            <div className="client-section-heading">
              <Sparkles aria-hidden="true" size={18} strokeWidth={1.9} />
              <h2 id="client-lashmaps-title">Mentett lashmapek</h2>
            </div>
            <ClientLashmapActions
              analyses={analyses.map((analysis) => ({
                analysis_id: analysis.analysis_id,
                can_start_styling: analysis.can_start_styling,
                created_at: analysis.created_at,
                effective_eye_shape: analysis.effective_eye_shape,
                review_status: analysis.review_status,
              }))}
              clientId={client.id}
              workspaceId={client.workspace_id}
            />
            {lashmapError ? (
              <section className="admin-empty-state" aria-live="polite">
                <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Lashmap lista nem elérhető</h2>
                <p>{lashmapError}</p>
              </section>
            ) : lashmaps.length === 0 ? (
              <section className="admin-empty-state" aria-live="polite">
                <Sparkles aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Meg nincs lashmap</h2>
                <p>Az elemzésbol vagy a sablontárbol mentett lashmapek itt jelennek meg.</p>
              </section>
            ) : (
              <div className="client-lashmap-list">
                {lashmaps.map((lashmap) => (
                  <Link
                    className="client-lashmap-card"
                    href={`/lashmaps/${lashmap.id}`}
                    key={lashmap.id}
                  >
                    <div>
                      <div className="client-card-topline">
                        <span className="template-type">
                          {stylingLabelByValue[lashmap.styling_type]}
                        </span>
                        <span className="template-eye">
                          {sourceLabelByValue[lashmap.source]}
                        </span>
                      </div>
                      <h3>{lashmap.name}</h3>
                      <p>{lashmap.notes ?? `${lashmap.zones.length} főzóna`}</p>
                    </div>
                    <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
                  </Link>
                ))}
              </div>
            )}
          </section>
        </>
      ) : null}
    </main>
  );
}

async function fetchClient(
  clientId: number,
): Promise<{ client: ClientProfile | null; error: string | null }> {
  const url = new URL(`/clients/${clientId}`, API_BASE_URL);
  url.searchParams.set("workspace_id", "1");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return { client: null, error: `API válasz: ${response.status}` };
    }
    const client = (await response.json()) as ClientProfile;
    return { client, error: null };
  } catch {
    return { client: null, error: "A FastAPI backend jelenleg nem válaszol." };
  }
}

async function fetchClientPhotos(
  clientId: number,
): Promise<{ photos: ClientPhoto[]; error: string | null }> {
  const url = new URL(`/clients/${clientId}/photos`, API_BASE_URL);
  url.searchParams.set("workspace_id", "1");
  url.searchParams.set("limit", "30");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return { photos: [], error: `API válasz: ${response.status}` };
    }
    const photos = (await response.json()) as ClientPhoto[];
    return { photos, error: null };
  } catch {
    return { photos: [], error: "A FastAPI backend jelenleg nem válaszol." };
  }
}

async function fetchClientAnalyses(
  clientId: number,
): Promise<{ analyses: ClientAnalysis[]; error: string | null }> {
  const url = new URL("/ai/eye-photos/analyses/validation-report", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");
  url.searchParams.set("client_id", String(clientId));
  url.searchParams.set("limit", "20");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return { analyses: [], error: `API válasz: ${response.status}` };
    }
    const report = (await response.json()) as ClientAnalysisReport;
    return { analyses: report.items, error: null };
  } catch {
    return { analyses: [], error: "A FastAPI backend jelenleg nem válaszol." };
  }
}

async function fetchClientLashmaps(
  clientId: number,
): Promise<{ lashmaps: Lashmap[]; error: string | null }> {
  const url = new URL("/lashmaps", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");
  url.searchParams.set("client_id", String(clientId));

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return { lashmaps: [], error: `API válasz: ${response.status}` };
    }
    const lashmaps = (await response.json()) as Lashmap[];
    return { lashmaps, error: null };
  } catch {
    return { lashmaps: [], error: "A FastAPI backend jelenleg nem válaszol." };
  }
}

function reviewStatusClassName(status: ReviewStatus): string {
  if (status === "approved") {
    return "status-approved";
  }
  if (status === "corrected") {
    return "status-needs_revision";
  }
  if (status === "rejected") {
    return "status-rejected";
  }
  return "status-draft";
}

function formatConfidence(confidence?: number | null): string {
  if (confidence === null || confidence === undefined) {
    return "nincs adat";
  }
  return `${Math.round(confidence * 100)}%`;
}

function formatAnalysisDate(value: string): string {
  const [date, time] = value.replace("T", " ").split(" ");
  return time ? `${date} ${time.slice(0, 5)}` : value;
}

function groupPhotosByAnalysisId(photos: ClientPhoto[]): Map<number, ClientPhoto[]> {
  const grouped = new Map<number, ClientPhoto[]>();
  for (const photo of photos) {
    if (!photo.source_analysis_id) {
      continue;
    }
    const existing = grouped.get(photo.source_analysis_id) ?? [];
    existing.push(photo);
    existing.sort(
      (first, second) =>
        photoTypeSortOrder[first.photo_type] - photoTypeSortOrder[second.photo_type],
    );
    grouped.set(photo.source_analysis_id, existing);
  }
  return grouped;
}

function clientPhotoImageUrl(client: ClientProfile, photo: ClientPhoto): string {
  const url = new URL(`/clients/${client.id}/photos/${photo.id}/image`, API_BASE_URL);
  url.searchParams.set("workspace_id", String(client.workspace_id));
  return url.toString();
}

function formatFileSize(sizeBytes?: number | null): string {
  if (sizeBytes === null || sizeBytes === undefined) {
    return "nincs adat";
  }
  if (sizeBytes < 1024) {
    return `${sizeBytes} B`;
  }
  const kiloBytes = sizeBytes / 1024;
  if (kiloBytes < 1024) {
    return `${kiloBytes.toFixed(kiloBytes >= 10 ? 0 : 1)} KB`;
  }
  const megaBytes = kiloBytes / 1024;
  return `${megaBytes.toFixed(megaBytes >= 10 ? 0 : 1)} MB`;
}
