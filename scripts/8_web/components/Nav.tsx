"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

/** Students see 4 links; pages for staff and for the research results sit under "เพิ่มเติม". */
const MAIN = [
  ["/", "หน้าแรก"],
  ["/planner", "ทั้งสัปดาห์"],
  ["/map", "แผนที่รถ"],
  ["/board", "ป้ายรถ"],
] as const;
const MORE = [
  ["สำหรับเจ้าหน้าที่", [["/routes", "เส้นทางรถแต่ละวัน"], ["/drivers", "ใบงานคนขับ"]]],
  ["ผลการวิจัย", [["/research", "ผลการทดลอง"], ["/map?view=compare", "เทียบกับระบบเดิมบนแผนที่"], ["/sensitivity", "ถ้าสถานการณ์เปลี่ยน ±20%"]]],
] as const;

export default function Nav() {
  const path = usePathname();
  const more = useRef<HTMLDetailsElement>(null);
  useEffect(() => { if (more.current) more.current.open = false; }, [path]);
  const inMore = MORE.some(([, ls]) => ls.some(([h]) => h.split("?")[0] === path && h !== "/map?view=compare"));
  return (
    <header className="nav no-print">
      <div className="wrap nav-in">
        <Link href="/" className="brand">
          <span className="brand-dot" /> Uniflow EV
        </Link>
        <nav>
          {MAIN.map(([href, label]) => (
            <Link key={href} href={href} className={path === href ? "on" : ""}>
              {label}
            </Link>
          ))}
          <details className="nav-more" ref={more}>
            <summary className={inMore ? "on" : ""}>เพิ่มเติม</summary>
            <div className="nav-menu">
              {MORE.map(([group, links]) => (
                <div key={group}>
                  <div className="nav-group">{group}</div>
                  {links.map(([href, label]) => <Link key={href} href={href}>{label}</Link>)}
                </div>
              ))}
            </div>
          </details>
        </nav>
      </div>
    </header>
  );
}
