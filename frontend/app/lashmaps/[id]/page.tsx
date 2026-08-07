import {
  AlertTriangle,
  ArrowLeft,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  API_BASE_URL,
  type Lashmap,
} from "@/lib/lashmaps";
import { LashmapEditor } from "./LashmapEditor";

export const metadata: Metadata = {
  title: "Lashmap rajz",
};

type LashmapPageProps = {
  params: Promise<{
    id: string;
  }>;
};

export default async function LashmapPage({ params }: LashmapPageProps) {
  const { id } = await params;
  const lashmapId = Number(id);
  const result = Number.isInteger(lashmapId) && lashmapId > 0
    ? await fetchLashmap(lashmapId)
    : { lashmap: null, error: "Érvénytelen lashmap azonosító." };
  const { lashmap, error } = result;

  return (
    <main className="admin-shell lashmap-shell" aria-labelledby="lashmap-title">
      <header className="admin-header">
        <Link className="admin-back-link" href="/lashmaps" aria-label="Vissza a lashmap listára">
          <ArrowLeft aria-hidden="true" size={19} strokeWidth={1.9} />
        </Link>
        <div>
          <p className="eyebrow">Lashmap rajz</p>
          <h1 id="lashmap-title">{lashmap?.name ?? "Lashmap"}</h1>
        </div>
        <div className="admin-count" aria-label="Zónák">
          <strong>{lashmap ? 4 : 0}</strong>
          <span>főzóna</span>
        </div>
      </header>

      {error ? (
        <section className="admin-empty-state" aria-live="polite">
          <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.9} />
          <h2>Lashmap nem elérhető</h2>
          <p>{error}</p>
        </section>
      ) : lashmap ? (
        <LashmapEditor initialLashmap={lashmap} />
      ) : null}
    </main>
  );
}

async function fetchLashmap(
  lashmapId: number,
): Promise<{ lashmap: Lashmap | null; error: string | null }> {
  const url = new URL(`/lashmaps/${lashmapId}`, API_BASE_URL);

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return {
        lashmap: null,
        error: `API válasz: ${response.status}`,
      };
    }
    const lashmap = (await response.json()) as Lashmap;
    return { lashmap, error: null };
  } catch {
    return {
      lashmap: null,
      error: "A FastAPI backend jelenleg nem válaszol.",
    };
  }
}
