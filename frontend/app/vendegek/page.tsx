import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Link2,
  Mail,
  NotebookText,
  Phone,
  UserRound,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { ClientCreateForm } from "./ClientCreateForm";

export const metadata: Metadata = {
  title: "Vendegek",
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

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

const integrationStatusLabels: Record<ClientIntegrationStatus, string> = {
  unlinked: "Nincs link",
  linked: "Osszekotve",
  imported: "Importalva",
  conflict: "Utkuzes",
};

export default async function ClientsPage() {
  const result = await fetchClients();
  const { clients, error } = result;

  return (
    <main className="admin-shell clients-shell" aria-labelledby="clients-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Vendegprofilok</p>
          <h1 id="clients-title">Vendegek</h1>
        </div>
        <div className="admin-count" aria-label="Vendegek">
          <strong>{clients.length}</strong>
          <span>vendeg</span>
        </div>
      </header>

      <section className="clients-layout">
        <section className="client-create-panel" aria-labelledby="client-create-title">
          <div className="client-section-heading">
            <UserRound aria-hidden="true" size={18} strokeWidth={1.9} />
            <h2 id="client-create-title">Uj vendeg</h2>
          </div>
          <ClientCreateForm />
        </section>

        <section className="client-list-section" aria-label="Vendeglista">
          {error ? (
            <section className="admin-empty-state" aria-live="polite">
              <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
              <h2>Backend kapcsolat nem elerheto</h2>
              <p>{error}</p>
            </section>
          ) : clients.length === 0 ? (
            <section className="admin-empty-state" aria-live="polite">
              <UserRound aria-hidden="true" size={22} strokeWidth={1.9} />
              <h2>Meg nincs vendeg</h2>
              <p>Hozz letre egy vendegprofilt a lashmapek mentesehez.</p>
            </section>
          ) : (
            <div className="client-card-list">
              {clients.map((client) => (
                <Link
                  className="client-card"
                  href={`/vendegek/${client.id}`}
                  key={client.id}
                >
                  <div className="client-card-main">
                    <div className="client-card-topline">
                      <span className={`client-link-status status-${client.integration_status}`}>
                        <Link2 aria-hidden="true" size={13} strokeWidth={1.9} />
                        {integrationStatusLabels[client.integration_status]}
                      </span>
                    </div>
                    <h2>{client.name}</h2>
                    <div className="client-contact-row">
                      <span>
                        <Phone aria-hidden="true" size={14} strokeWidth={1.9} />
                        {client.phone ?? "-"}
                      </span>
                      <span>
                        <Mail aria-hidden="true" size={14} strokeWidth={1.9} />
                        {client.email ?? "-"}
                      </span>
                    </div>
                    {client.notes ? (
                      <p>
                        <NotebookText aria-hidden="true" size={14} strokeWidth={1.9} />
                        {client.notes}
                      </p>
                    ) : null}
                  </div>
                  <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
                </Link>
              ))}
            </div>
          )}
        </section>
      </section>
    </main>
  );
}

async function fetchClients(): Promise<{
  clients: ClientProfile[];
  error: string | null;
}> {
  const url = new URL("/clients", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return { clients: [], error: `API valasz: ${response.status}` };
    }
    const clients = (await response.json()) as ClientProfile[];
    return { clients, error: null };
  } catch {
    return { clients: [], error: "A FastAPI backend jelenleg nem valaszol." };
  }
}
