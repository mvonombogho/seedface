"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { href: "/", label: "Home" },
  { href: "/results", label: "Results" },
  { href: "/run", label: "Run" },
  { href: "/signals", label: "Signals" },
];

export default function Tabs() {
  const path = usePathname();
  return (
    <nav className="tabs">
      {TABS.map((t) => {
        const active = t.href === "/" ? path === "/" : path.startsWith(t.href);
        return (
          <Link key={t.href} href={t.href} className={active ? "active" : ""}>
            {t.label}
          </Link>
        );
      })}
    </nav>
  );
}
