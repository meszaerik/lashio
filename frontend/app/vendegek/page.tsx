import {
  ArrowLeft,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  ClientsWorkspace,
  type ClientProfile,
} from "./ClientsWorkspace";

export const metadata: Metadata = {
  title: "Vendégek",
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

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
          <p className="eyebrow">Vendégprofilok</p>
          <h1 id="clients-title">Vendégek</h1>
        </div>
        <div className="admin-count" aria-label="Vendégek">
          <strong>{clients.length}</strong>
          <span>vendég</span>
        </div>
      </header>

      <ClientsWorkspace clients={clients} error={error} />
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
      return { clients: [], error: `API válasz: ${response.status}` };
    }
    const clients = (await response.json()) as ClientProfile[];
    return { clients, error: null };
  } catch {
    return { clients: [], error: "A FastAPI backend jelenleg nem válaszol." };
  }
}
