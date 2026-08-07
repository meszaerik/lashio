import {
  BookOpen,
  Camera,
  LibraryBig,
  Sparkles,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import {
  sourceLabelByValue,
  stylingLabelByValue,
  type Lashmap,
} from "@/lib/lashmaps";

type DashboardTile = {
  label: string;
  value: string;
  href?: string;
  Icon: LucideIcon;
};

type EyePhotoValidationReport = {
  summary?: {
    total_analyses?: number;
  };
};

type DashboardStats = {
  analysisCount: string;
  clientCount: string;
  recentLashmaps: Lashmap[];
  lashmapCount: string;
  templateCount: string;
  eyeShapeGuideCount: string;
};

const API_BASE_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_API_BASE_URL ??
  "http://127.0.0.1:8010";

const baseSummaryTiles: DashboardTile[] = [
  { label: "Elemzések", value: "0", href: "/elemzes", Icon: Camera },
  { label: "Vendégek", value: "0", href: "/vendegek", Icon: Users },
  { label: "Lashmapek", value: "0", href: "/lashmaps", Icon: Sparkles },
  { label: "Sablonok", value: "0", href: "/tar", Icon: BookOpen },
  { label: "Szemformak", value: "0", href: "/admin/eye-shape-guides", Icon: LibraryBig },
];

export default async function DashboardPage() {
  const stats = await fetchDashboardStats();
  const summaryValues: Record<string, string> = {
    Elemzések: stats.analysisCount,
    Vendégek: stats.clientCount,
    Lashmapek: stats.lashmapCount,
    Sablonok: stats.templateCount,
    Szemformak: stats.eyeShapeGuideCount,
  };
  const summaryTiles = baseSummaryTiles.map((tile) => ({
    ...tile,
    value: summaryValues[tile.label] ?? tile.value,
  }));

  return (
    <main className="dashboard-shell" aria-labelledby="dashboard-title">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">Lashio</p>
          <h1 id="dashboard-title">Dashboard</h1>
        </div>
        <span className="status-pill">Demo</span>
      </header>

      <section className="account-strip" aria-label="Fiók állapot">
        <div>
          <span className="strip-label">Előfizetés</span>
          <strong>Helyi prototípus</strong>
        </div>
        <span className="strip-dot" aria-hidden="true" />
      </section>

      <section className="summary-grid" aria-label="Mai attekintes">
        {summaryTiles.map(({ label, value, href, Icon }) =>
          href ? (
            <Link className="summary-tile summary-tile-link" href={href} key={label}>
              <Icon aria-hidden="true" size={20} strokeWidth={1.9} />
              <span>{label}</span>
              <strong>{value}</strong>
            </Link>
          ) : (
            <article className="summary-tile" key={label}>
              <Icon aria-hidden="true" size={20} strokeWidth={1.9} />
              <span>{label}</span>
              <strong>{value}</strong>
            </article>
          ),
        )}
      </section>

      <section className="recent-work-panel" aria-labelledby="recent-work-title">
        <h2 id="recent-work-title">Legutobbi lashmapek</h2>
        {stats.recentLashmaps.length > 0 ? (
          <div className="recent-work-list">
            {stats.recentLashmaps.slice(0, 3).map((lashmap) => (
              <Link
                className="recent-work-link"
                href={`/lashmaps/${lashmap.id}`}
                key={lashmap.id}
              >
                <div>
                  <strong>{lashmap.name}</strong>
                  <span>
                    {stylingLabelByValue[lashmap.styling_type]} /{" "}
                    {sourceLabelByValue[lashmap.source]}
                  </span>
                </div>
                <Sparkles aria-hidden="true" size={17} strokeWidth={1.9} />
              </Link>
            ))}
          </div>
        ) : (
          <p>Meg nincs mentett lashmap.</p>
        )}
      </section>

    </main>
  );
}

async function fetchDashboardStats(): Promise<DashboardStats> {
  const [analysisCount, clientCount, lashmaps, templateCount, eyeShapeGuideCount] =
    await Promise.all([
      fetchAnalysisCount(),
      fetchListCount("/clients", { workspace_id: "1" }),
      fetchLashmaps(),
      fetchListCount("/templates/lashmaps"),
      fetchListCount("/eye-shape-guides"),
    ]);

  return {
    analysisCount,
    clientCount,
    recentLashmaps: lashmaps.slice(0, 3),
    lashmapCount: String(lashmaps.length),
    templateCount,
    eyeShapeGuideCount,
  };
}

async function fetchAnalysisCount(): Promise<string> {
  const url = new URL("/ai/eye-photos/analyses/validation-report", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");
  url.searchParams.set("limit", "200");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return "0";
    }
    const report = (await response.json()) as EyePhotoValidationReport;
    return String(report.summary?.total_analyses ?? 0);
  } catch {
    return "0";
  }
}

async function fetchListCount(
  path: string,
  searchParams?: Record<string, string>,
): Promise<string> {
  const url = new URL(path, API_BASE_URL);
  Object.entries(searchParams ?? {}).forEach(([key, value]) => {
    url.searchParams.set(key, value);
  });
  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return "0";
    }
    const clients = (await response.json()) as unknown[];
    return String(clients.length);
  } catch {
    return "0";
  }
}

async function fetchLashmaps(): Promise<Lashmap[]> {
  const url = new URL("/lashmaps", API_BASE_URL);
  url.searchParams.set("workspace_id", "1");

  try {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) {
      return [];
    }
    return (await response.json()) as Lashmap[];
  } catch {
    return [];
  }
}
