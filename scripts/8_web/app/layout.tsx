import type { Metadata } from "next";
import { IBM_Plex_Sans_Thai } from "next/font/google";
import Link from "next/link";
import Nav from "@/components/Nav";
import { STAFF } from "@/lib/nav";
import "./globals.css";

const font = IBM_Plex_Sans_Thai({ subsets: ["thai", "latin"], weight: ["400", "500", "600", "700"] });

export const metadata: Metadata = {
  title: "Uniflow EV",
  description: "ตารางรถ EV ภายใน มธ. ศูนย์รังสิต สำหรับนักศึกษาคณะวิทยาศาสตร์และเทคโนโลยี",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="th">
      <body className={font.className}>
        <Nav />
        <main className="wrap">{children}</main>
        <footer className="wrap foot no-print">
          <div className="foot-links">
            {STAFF.map(([group, links]) => (
              <div key={group}>
                <b>{group}</b>
                {links.map(([href, label]) => <Link key={href} href={href}>{label}</Link>)}
              </div>
            ))}
          </div>
          Uniflow EV · ต้นแบบจากโครงงานพิเศษ สาขาวิทยาการคอมพิวเตอร์ มธ. · เวลาในตารางคิดที่รถวิ่ง 40 กม./ชม. จอดป้ายละ 15 วินาที
        </footer>
      </body>
    </html>
  );
}
