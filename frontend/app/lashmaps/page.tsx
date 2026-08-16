import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Sparkles,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  API_BASE_URL,
  stylingLabel,
  type Lashmap,
  type StylingType,
} from "@/lib/lashmaps";
import { LashmapEditor } from "./[id]/LashmapEditor";
import { OwnLashmapsList } from "./OwnLashmapsList";

export const metadata: Metadata = {
  title: "Lashmapek",
};

type ClientSummary = {
  id: number;
  name: string;
};

type LashmapsTab = "editor" | "base" | "own";

const TABS: { key: LashmapsTab; label: string }[] = [
  { key: "editor", label: "Lashmap szerkesztő" },
  { key: "base", label: "Alap lashmapek" },
  { key: "own", label: "Saját lashmapek" },
];

const BASE_STYLINGS: StylingType[] = [
  "doll",
  "cat_eye",
  "squirrel",
  "wet",
  "lami",
  "anime",
  "fox",
  "eyeliner",
];

function resolveTab(raw: string | string[] | undefined): LashmapsTab {
  const value = Array.isArray(raw) ? raw[0] : raw;
  if (value === "editor" || value === "base") return value;
  return "own";
}

export default async function LashmapsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const activeTab = resolveTab(params.tab);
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

      <nav className="lashmap-tabs" role="tablist" aria-label="Lashmap nézet">
        {TABS.map((tab) => {
          const isActive = tab.key === activeTab;
          return (
            <Link
              key={tab.key}
              className={"lashmap-tab" + (isActive ? " is-active" : "")}
              href={tab.key === "own" ? "/lashmaps" : `/lashmaps?tab=${tab.key}`}
              role="tab"
              aria-selected={isActive}
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>

      {activeTab === "editor" ? (
        <LashmapEditor initialLashmap={buildBlankDraft()} />
      ) : null}

      {activeTab === "base" ? (
        <section className="lashmap-list-section" aria-label="Alap lashmapek">
          <div className="client-list-heading">
            <div>
              <h2>Alap lashmapek stylingonként</h2>
              <span>
                {BASE_STYLINGS.length} styling · előre elkészített kiindulási
                lashmapek
              </span>
            </div>
          </div>

          <div className="lashmap-card-list">
            {BASE_STYLINGS.map((styling) => (
              <Link
                className="client-lashmap-card lashmap-list-card lashmap-base-card"
                href={`/lashmaps/base/${styling}`}
                key={styling}
              >
                <div>
                  <div className="client-card-topline">
                    <span className="template-type">
                      {stylingLabel(styling)}
                    </span>
                    <span className="template-eye">Alap lashmap</span>
                  </div>
                  <h3>{stylingLabel(styling)} alap lashmap</h3>
                  <p>
                    Nyitáskor betöltöd a sablont, majd hozzárendelheted egy
                    vendéghez.
                  </p>
                </div>
                <ArrowRight aria-hidden="true" size={17} strokeWidth={1.9} />
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {activeTab === "own" ? (
        lashmapError ? (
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
          <OwnLashmapsList lashmaps={lashmaps} clientsById={clientsById} />
        )
      ) : null}
    </main>
  );
}

function buildBlankDraft(): Lashmap {
  return {
    id: 0,
    workspace_id: 1,
    client_id: 0,
    name: "",
    styling_type: "cat_eye",
    source: "manual",
    version: 1,
    notes: null,
    zones: [
      {
        zone_index: 1,
        name: "1. zóna",
        start_percent: 0,
        end_percent: 100,
        length_mm: 10,
        curl: "C",
        notes: null,
        subzones: [],
      },
    ],
    is_asymmetric: false,
    left_zones: null,
    source_template_id: null,
    source_analysis_id: null,
  };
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
