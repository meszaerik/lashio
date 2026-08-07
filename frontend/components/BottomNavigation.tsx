"use client";

import { Camera, Home, LibraryBig, UserCircle, Users } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

type NavigationItem = {
  label: string;
  href?: string;
  Icon: LucideIcon;
  isActive?: (pathname: string) => boolean;
};

const navigationItems: NavigationItem[] = [
  { label: "Főoldal", href: "/", Icon: Home, isActive: (pathname) => pathname === "/" },
  {
    label: "Elemzés",
    href: "/elemzes",
    Icon: Camera,
    isActive: (pathname) => pathname.startsWith("/elemzes"),
  },
  {
    label: "Tudás",
    href: "/admin/knowledge",
    Icon: LibraryBig,
    isActive: (pathname) =>
      pathname.startsWith("/admin/knowledge") ||
      pathname.startsWith("/admin/eye-shape-guides") ||
      pathname.startsWith("/tar"),
  },
  {
    label: "Vendégek",
    href: "/vendegek",
    Icon: Users,
    isActive: (pathname) => pathname.startsWith("/vendegek"),
  },
  { label: "Fiók", Icon: UserCircle },
];

export function BottomNavigation() {
  const pathname = usePathname();

  return (
    <nav className="bottom-navigation" aria-label="Fo navigacio">
      {navigationItems.map(({ label, href, Icon, isActive }) => {
        const active = isActive?.(pathname) ?? false;

        if (href) {
          return (
            <Link
              aria-current={active ? "page" : undefined}
              className="nav-item"
              href={href}
              key={label}
            >
              <Icon aria-hidden="true" size={19} strokeWidth={1.9} />
              <span>{label}</span>
            </Link>
          );
        }

        return (
          <button aria-disabled="true" className="nav-item" key={label} type="button">
            <Icon aria-hidden="true" size={19} strokeWidth={1.9} />
            <span>{label}</span>
          </button>
        );
      })}
    </nav>
  );
}
