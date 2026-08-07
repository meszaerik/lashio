import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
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
  title: "Lashmapek",
};

type ClientSummary = {
  id: number;
  name: string;
};

export default async function LashmapsPage() {
  const [{ lashmaps, error: lashmapError }, clients] = await Promise.all([
    fetchLashmaps(),
    fetchClients(),
  ]);
  const clientsById = new Map(clients.map((client) => [client.id, client.name]));

  return (
    <main className="admin-shell lashmap-shell" aria-labelledby="lashmaps-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/" aria-label="Vissza a dashboardra">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Mentett rajzok</p>
          <h1 id="lashmaps-title">Lashmapek</h1>
        </div>
        <div className="admin-count" aria-label="Lashmapek">
          <strong>{lashmaps.length}</strong>
          <span>lashmap</span>
        </div>
      </header>

      {lashmapError ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Lashmap lista nem elérhető</h2>
          <p>{lashmapError}</p>
        </section>
      ) : lashmaps.length === 0 ? (
        <section className="admin-empty-state" aria-live="polite">
          <Sparkles aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Még nincs mentett lashmap</h2>
          <p>Az elemzésből vagy a sablontárból mentett lashmapek itt jelennek meg.</p>
        </section>
      ) : (
        <section className="lashmap-list-section" aria-label="Mentett lashmap lista">
          <div className="client-list-heading">
            <div>
              <h2>Legutóbb szerkesztett</h2>
              <span>{lashmaps.length} lashmap, friss sorrendben</span>
            </div>
          </div>

          <div className="lashmap-card-list">
            {lashmaps.map((lashmap) => (
              <Link
                className="client-lashmap-card lashmap-list-card"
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
                    {lashmap.is_asymmetric ? (
                      <span className="template-eye">Bal szem külön</span>
                    ) : null}
                  </div>
                  <h3>{lashmap.name}</h3>
                  <div className="lashmap-list-meta">
                    <span>
                      <UserRound aria-hidden="true" size={14} strokeWidth={1.9} />
                      {clientsById.get(lashmap.client_id) ?? `Vendég #${lashmap.client_id}`}
                    </span>
                    <span>
                      <BookOpen aria-hidden="true" size={14} strokeWidth={1.9} />
                      {lashmap.zones.length} főzóna
                    </span>
                  </div>
                  {lashmap.notes ? <p>{lashmap.notes}</p> : null}
                </div>
                <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
              </Link>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

async function fetchLashmaps(): Promise<{
  lashmaps: Lashmap[];
  error: string | null;
}> {
  const url = new URL("/lashmaps", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");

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

async function fetchClients(): Promise<ClientSummary[]> {
  const url = new URL("/clients", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return [];
    }
    return (await response.json()) as ClientSummary[];
  } catch {
    return [];
  }
}
