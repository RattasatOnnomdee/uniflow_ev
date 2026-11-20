"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

/** Students see 4 tabs (a bottom tab bar on phones). Pages for staff and the research results are
 * linked from the footer only (student feedback: research tables in the menu confused them). */
const MAIN = [
  ["/", "หน้าแรก", "⌂"],
  ["/planner", "ทั้งสัปดาห์", "▦"],
  ["/map", "แผนที่รถ", "◎"],
  ["/board", "ป้ายรถ", "◷"],
] as const;

export default function Nav() {
  const path = usePathname();
  return (
    <header className="nav no-print">
      <div className="wrap nav-in">
        <Link href="/" className="brand">
          <span className="brand-dot" /> Uniflow EV
        </Link>
        <nav className="tabbar">
          {MAIN.map(([href, label, icon]) => (
            <Link key={href} href={href} className={path === href ? "on" : ""}>
              <span className="tab-icon" aria-hidden>{icon}</span>{label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
