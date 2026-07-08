import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Camera,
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

export default async function ClientDetailPage({ params }: ClientPageProps) {
  const { id } = await params;
  const clientId = Number(id);
  const validClientId = Number.isInteger(clientId) && clientId > 0;
  const [clientResult, lashmapResult] = validClientId
    ? await Promise.all([fetchClient(clientId), fetchClientLashmaps(clientId)])
    : [
        { client: null, error: "Ervenytelen vendeg azonosito." },
        { lashmaps: [], error: null },
      ];
  const { client, error } = clientResult;
  const { lashmaps, error: lashmapError } = lashmapResult;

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
