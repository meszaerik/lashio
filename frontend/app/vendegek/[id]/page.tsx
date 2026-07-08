import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Camera,
  Eye,
  Images,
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

export const metadata: Metadata = {
  title: "Vendeg adatlap",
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
  approved: "Jovahagyva",
  corrected: "Javitva",
  rejected: "Elutasitva",
};

const photoTypeLabels: Record<PhotoType, string> = {
  full_face: "Teljes arc",
  eye_closeup: "Szemkozeli",
  side_profile: "Oldal/profil",
  before: "Elotte",
  after: "Utana",
};

const decisionBasisLabels: Record<string, string> = {
  human_approved: "AI javaslat jovahagyva",
  human_corrected: "Emberi javitas",
  high_confidence_unreviewed: "Magas bizonyossagu, review nelkul",
  pending_review: "Review-re var",
  rejected: "Elutasitva",
  needs_new_photo: "Uj foto kell",
  missing_eye_shape: "Hianyzo szemforma",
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
        { client: null, error: "Ervenytelen vendeg azonosito." },
        { photos: [], error: null },
        { lashmaps: [], error: null },
        { analyses: [], error: null },
      ];
  const { client, error } = clientResult;
  const { photos, error: photoError } = photoResult;
  const { lashmaps, error: lashmapError } = lashmapResult;
  const { analyses, error: analysisError } = analysisResult;

  return (
    <main className="admin-shell client-detail-shell" aria-labelledby="client-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/vendegek" aria-label="Vissza a vendegekhez">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Vendeg adatlap</p>
          <h1 id="client-title">{client?.name ?? "Vendeg"}</h1>
        </div>
        <div className="admin-count" aria-label="Lashmapek">
          <strong>{lashmaps.length}</strong>
          <span>lashmap</span>
        </div>
      </header>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Vendeg nem elerheto</h2>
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
                <h2 id="client-link-title">Vendegkezelo kapcsolat</h2>
              </div>
              <dl className="client-data-list">
                <div>
                  <dt>Statusz</dt>
                  <dd>
                    <span className={`client-link-status status-${client.integration_status}`}>
                      {integrationStatusLabels[client.integration_status]}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>Forras</dt>
                  <dd>{client.external_source ?? "-"}</dd>
                </div>
                <div>
                  <dt>Vendeg ID</dt>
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

          <section className="client-actions-row" aria-label="Vendeg muveletek">
            <Link className="review-action-button" href={`/elemzes?client_id=${client.id}`}>
              <Camera aria-hidden="true" size={15} strokeWidth={1.9} />
              Uj elemzes
            </Link>
          </section>

          <section className="client-photo-section" aria-labelledby="client-photos-title">
            <div className="client-section-heading">
              <Images aria-hidden="true" size={18} strokeWidth={1.9} />
              <h2 id="client-photos-title">Fotok</h2>
            </div>
            {photoError ? (
              <section className="admin-empty-state" aria-live="polite">
                <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Foto lista nem elerheto</h2>
                <p>{photoError}</p>
              </section>
            ) : photos.length === 0 ? (
              <section className="admin-empty-state" aria-live="polite">
                <Images aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Meg nincs foto</h2>
                <p>Az elemzeshez feltoltott vendegfotok itt jelennek meg.</p>
              </section>
            ) : (
              <div className="client-photo-list">
                {photos.map((photo) => (
                  <article className="client-photo-card" key={photo.id}>
                    <div className="client-photo-main">
                      <div className="client-card-topline">
                        <span className="template-type">
                          {photoTypeLabels[photo.photo_type]}
                        </span>
                        {photo.source_analysis_id ? (
                          <Link
                            className="knowledge-status"
                            href={`/elemzes?client_id=${client.id}&analysis_id=${photo.source_analysis_id}`}
                          >
                            Elemzes #{photo.source_analysis_id}
                          </Link>
                        ) : null}
                      </div>
                      <h3>{photo.original_filename ?? `Foto #${photo.id}`}</h3>
                      <dl className="client-photo-facts">
                        <div>
                          <dt>Datum</dt>
                          <dd>{formatAnalysisDate(photo.created_at)}</dd>
                        </div>
                        <div>
                          <dt>Meret</dt>
                          <dd>{formatFileSize(photo.size_bytes)}</dd>
                        </div>
                        <div>
                          <dt>Tipus</dt>
                          <dd>{photo.content_type ?? "nincs adat"}</dd>
                        </div>
                      </dl>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <section className="client-analysis-section" aria-labelledby="client-analyses-title">
            <div className="client-section-heading">
              <Eye aria-hidden="true" size={18} strokeWidth={1.9} />
              <h2 id="client-analyses-title">AI elemzesek</h2>
            </div>
            {analysisError ? (
              <section className="admin-empty-state" aria-live="polite">
                <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Elemzes lista nem elerheto</h2>
                <p>{analysisError}</p>
              </section>
            ) : analyses.length === 0 ? (
              <section className="admin-empty-state" aria-live="polite">
                <Eye aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Meg nincs AI elemzes</h2>
                <p>A vendeghez inditott fotoelemzesek itt jelennek meg.</p>
              </section>
            ) : (
              <div className="client-analysis-list">
                {analyses.map((analysis) => (
                  <Link
                    className="client-analysis-card"
                    href={`/elemzes?client_id=${client.id}&analysis_id=${analysis.analysis_id}`}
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
                            Uj foto kell
                          </span>
                        ) : null}
                        {analysis.ai_human_mismatch ? (
                          <span className="knowledge-status status-needs_revision">
                            AI/ember elteres
                          </span>
                        ) : null}
                      </div>
                      <h3>Elemzes #{analysis.analysis_id}</h3>
                      <dl className="client-analysis-facts">
                        <div>
                          <dt>Datum</dt>
                          <dd>{formatAnalysisDate(analysis.created_at)}</dd>
                        </div>
                        <div>
                          <dt>Dontesi szemforma</dt>
                          <dd>{analysis.effective_eye_shape ?? "nincs dontes"}</dd>
                        </div>
                        <div>
                          <dt>Bizonyossag</dt>
                          <dd>{formatConfidence(analysis.confidence)}</dd>
                        </div>
                        <div>
                          <dt>Allapot</dt>
                          <dd>
                            {decisionBasisLabels[analysis.decision_basis] ??
                              analysis.decision_basis}
                          </dd>
                        </div>
                      </dl>
                    </div>
                    <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="client-lashmap-section" aria-labelledby="client-lashmaps-title">
            <div className="client-section-heading">
              <Sparkles aria-hidden="true" size={18} strokeWidth={1.9} />
              <h2 id="client-lashmaps-title">Mentett lashmapek</h2>
            </div>
            {lashmapError ? (
              <section className="admin-empty-state" aria-live="polite">
                <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Lashmap lista nem elerheto</h2>
                <p>{lashmapError}</p>
              </section>
            ) : lashmaps.length === 0 ? (
              <section className="admin-empty-state" aria-live="polite">
                <Sparkles aria-hidden="true" size={22} strokeWidth={1.9} />
                <h2>Meg nincs lashmap</h2>
                <p>Az elemzesbol vagy a sablontarbol mentett lashmapek itt jelennek meg.</p>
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
                      <p>{lashmap.notes ?? `${lashmap.zones.length} fozona`}</p>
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
      return { client: null, error: `API valasz: ${response.status}` };
    }
    const client = (await response.json()) as ClientProfile;
    return { client, error: null };
  } catch {
    return { client: null, error: "A FastAPI backend jelenleg nem valaszol." };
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
      return { photos: [], error: `API valasz: ${response.status}` };
    }
    const photos = (await response.json()) as ClientPhoto[];
    return { photos, error: null };
  } catch {
    return { photos: [], error: "A FastAPI backend jelenleg nem valaszol." };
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
      return { analyses: [], error: `API valasz: ${response.status}` };
    }
    const report = (await response.json()) as ClientAnalysisReport;
    return { analyses: report.items, error: null };
  } catch {
    return { analyses: [], error: "A FastAPI backend jelenleg nem valaszol." };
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
      return { lashmaps: [], error: `API valasz: ${response.status}` };
    }
    const lashmaps = (await response.json()) as Lashmap[];
    return { lashmaps, error: null };
  } catch {
    return { lashmaps: [], error: "A FastAPI backend jelenleg nem valaszol." };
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
