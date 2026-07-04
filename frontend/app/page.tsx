import {
  BookOpen,
  Camera,
  Home,
  LibraryBig,
  Sparkles,
  UserCircle,
  Users,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";

type DashboardTile = {
  label: string;
  value: string;
  href?: string;
  Icon: LucideIcon;
};

type NavigationItem = {
  label: string;
  active?: boolean;
  href?: string;
  Icon: LucideIcon;
};

const summaryTiles: DashboardTile[] = [
  { label: "Elemzesek", value: "0", href: "/elemzes", Icon: Camera },
  { label: "Vendegek", value: "0", Icon: Users },
  { label: "Lashmapek", value: "1", href: "/lashmaps/1", Icon: Sparkles },
  { label: "Sablonok", value: "104", href: "/tar", Icon: BookOpen },
  { label: "Szemformak", value: "11", href: "/admin/eye-shape-guides", Icon: LibraryBig },
];

const navigationItems: NavigationItem[] = [
  { label: "Fooldal", active: true, href: "/", Icon: Home },
  { label: "Elemzes", href: "/elemzes", Icon: Camera },
  { label: "Tudas", href: "/admin/knowledge", Icon: LibraryBig },
  { label: "Vendegek", Icon: Users },
  { label: "Fiok", Icon: UserCircle },
];

export default function DashboardPage() {
  return (
    <main className="dashboard-shell" aria-labelledby="dashboard-title">
      <header className="dashboard-header">
        <div>
          <p className="eyebrow">Dreamlashes ONE</p>
          <h1 id="dashboard-title">Dashboard</h1>
        </div>
        <span className="status-pill">Demo</span>
      </header>

      <section className="account-strip" aria-label="Fiok allapot">
        <div>
          <span className="strip-label">Elofizetes</span>
          <strong>Helyi prototipus</strong>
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

      <section className="empty-state" aria-label="Legutobbi munkak">
        <h2>Legutobbi munkak</h2>
        <p>Meg nincs mentett munka.</p>
      </section>

      <nav className="bottom-navigation" aria-label="Fo navigacio">
        {navigationItems.map(({ label, active, href, Icon }) =>
          href ? (
            <Link
              aria-current={active ? "page" : undefined}
              className="nav-item"
              href={href}
              key={label}
            >
              <Icon aria-hidden="true" size={21} strokeWidth={1.9} />
              <span>{label}</span>
            </Link>
          ) : (
            <button className="nav-item" key={label} type="button">
              <Icon aria-hidden="true" size={21} strokeWidth={1.9} />
              <span>{label}</span>
            </button>
          ),
        )}
      </nav>
    </main>
  );
}
