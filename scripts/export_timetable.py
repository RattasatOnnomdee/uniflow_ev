"""Export the best solution of a results folder as timetables people can use:
  timetable_print.html  open in a browser or print (one page per route, with a small route map)
  timetable_print.pdf   the same page as PDF (made with Chrome headless, if Chrome is installed)
  timetable_print.xlsx  formatted Excel, one sheet per route (to edit or print)

Run:  python3 scripts/export_timetable.py results/experiment_depot_routing_only [all]
      with "all", also the best run of every algorithm -> <folder>/timetables/<ALGO>/timetable_print.*
"""
import html
import json
import math
import subprocess
import sys
from pathlib import Path

folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

import road_network
from model import CLEAN, DWELL_S, HEADWAY, load_data
from simulate import SEEDS_FINAL, evaluate, route_loop_km, route_times
from timetable import assign_buses, bus_duties

COLORS = ["#1f6fb2", "#d9480f", "#2b8a3e", "#862e9c", "#c2255c"]
KIND_CLASS = {"ขึ้นรถ": "up", "ลงรถ": "down", "ออกรถ": "depot"}
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def load(folder, algo=None):
    """Best run overall, or the best run of one algorithm."""
    runs = pd.read_csv(folder / "runs.csv")
    if algo:
        runs = runs[runs.algo == algo]
    top = runs.sort_values("Z").iloc[0]
    sol = json.load(open(folder / "best.json"))[f"{top.algo}_{top.seed}"]
    return sol, top


def routes_info(sol, data):
    """Everything needed to print each route: stops with minutes after leaving, departures, buses."""
    d = evaluate(sol, data, seeds=SEEDS_FINAL, detail=True)
    buses = dict(zip(d["deps"], d["m"]))
    out = []
    for k, r in enumerate(sol, start=1):
        off, cycle = route_times(r, data, sum(DWELL_S) / 2)
        stops = [(p, "ขึ้นรถ" if p in r["dorms"] else "ลงรถ", off[data.idx[p]]) for p in r["dorms"] + r["blds"]]
        if data.depot:                                   # C9: every bus leaves from and returns to the depot
            stops = [(data.depot, "ออกรถ", 0.0)] + stops
        out.append(dict(k=k, stops=stops, cycle=cycle, deps=r["deps"], m=[buses[(k, t)] for t in r["deps"]],
                        km=route_loop_km(r, data)))      # road km of one round: depot -> stops -> back
    bus_of, n_buses = assign_buses(sol, data, d)
    for info in out:
        info["bus_of"] = [bus_of[(info["k"], t)] for t in info["deps"]]
    d["n_buses_assigned"] = n_buses
    d["duties"] = bus_duties(sol, data, bus_of)          # bus number -> its rounds (for drivers)
    return out, d


SHORT = {"Convention": "ศูนย์ประชุม", "Dorm": "หอเอเชียนเกมส์", "Dorm_C1": "หอ C1", "Dorm_C2": "หอ C2",
         "Dorm_C5": "หอ C5", "Dorm_C9": "หอ C9", "Green": "Green"}      # short labels for table headers


def short_name(points):
    return lambda p: SHORT.get(p, p)


def name_of(points):
    return lambda p: points.loc[p, "name"] if points.loc[p, "type"] in ("dorm", "depot") else p


# ------------------------------------------------------------------ HTML

MAP_W, MAP_H, MAP_PAD_M = 440, 300, 120                 # svg size (px), margin around the stops (metres)
_MAP = {}


def map_base(points):
    """Shared by every route map: the x/y projection (same as x_m, y_m), the scale, the stop snaps, the grey roads."""
    if not _MAP:
        rn = road_network.net()
        lat0, lon0 = points["lat"].mean(), points["lon"].mean()
        to_xy = lambda lat, lon: ((lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_574)
        sxy = {p: to_xy(r.stop_lat, r.stop_lon) for p, r in points.iterrows()}
        x0 = min(x for x, _ in sxy.values()) - MAP_PAD_M
        x1 = max(x for x, _ in sxy.values()) + MAP_PAD_M
        y0 = min(y for _, y in sxy.values()) - MAP_PAD_M
        y1 = max(y for _, y in sxy.values()) + MAP_PAD_M
        s = min(MAP_W / (x1 - x0), MAP_H / (y1 - y0))
        px = lambda x, y: (round((x - x0) * s, 1), round(MAP_H - (y - y0) * s, 1))
        lonlat_px = lambda pts: [px(*to_xy(la, lo)) for lo, la in pts]
        roads, seen = [], set()
        for u, v, k in rn.G.edges(keys=True):                 # each street once (not both directions)
            if (v, u) in seen:
                continue
            seen.add((u, v))
            line = lonlat_px(rn.edge_geom(u, v, k).coords)
            if any(0 <= x <= MAP_W and 0 <= y <= MAP_H for x, y in line):
                roads.append("M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in line))
        snaps = road_network.point_snaps(points.reset_index())
        _MAP.update(rn=rn, snaps=snaps, lonlat_px=lonlat_px, roads=" ".join(roads),
                    stop_px={p: px(*xy) for p, xy in sxy.items()})
    return _MAP


def route_svg(info, points, color):
    """Small map: roads in grey, this route drawn along the real roads in driving order, numbered stops.
    Solid = carrying students (first dorm -> last building), dashed = empty run from / back to the depot.
    The road path of every leg is RoadNet.leg_lonlat, the same path the road distance in the model uses."""
    m = map_base(points)
    seq = [p for p, _, _ in info["stops"]]
    loop = seq + [seq[0]]                                  # back to the depot (or the first stop) after the last one
    dep = points.loc[seq[0], "type"] == "depot"

    def leg_d(a, b):
        pts = m["lonlat_px"](m["rn"].leg_lonlat(m["snaps"][a], m["snaps"][b]))
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    empty = {0, len(loop) - 2} if dep else {len(loop) - 2}
    solid = " ".join(leg_d(a, b) for i, (a, b) in enumerate(zip(loop, loop[1:])) if i not in empty)
    dash = " ".join(leg_d(a, b) for i, (a, b) in enumerate(zip(loop, loop[1:])) if i in empty)
    parts = [f'<svg viewBox="0 0 {MAP_W} {MAP_H}" class="map">',
             f'<path d="{m["roads"]}" fill="none" stroke="#dee2e6" stroke-width="1"/>',
             f'<path d="{dash}" fill="none" stroke="{color}" stroke-width="1.8" stroke-dasharray="5 4" opacity="0.6" '
             f'stroke-linejoin="round"/>',
             f'<path d="{solid}" fill="none" stroke="{color}" stroke-width="3" opacity="0.85" stroke-linejoin="round" '
             f'stroke-linecap="round"/>']
    for p in points.index:                                 # every stop of the model, grey
        x, y = m["stop_px"][p]
        parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="2.5" fill="#adb5bd"/>')
    at = {}                                                # stops at the same place (LC2 = LC3, LC5 = LC4): one marker
    for i, p in enumerate(seq, start=1):
        at.setdefault(m["stop_px"][p], []).append((i, p))
    placed = []                                            # label boxes already drawn (x, y, w, h)
    marks = [(mx - 12, my - 12, 24, 24) for mx, my in at]  # marker boxes, labels must not cover them
    for (x, y), group in at.items():
        p = group[0][1]
        own = (x - 12, y - 12, 24, 24)
        if points.loc[p, "type"] == "depot":               # depot: dark square marked P
            parts.append(f'<rect x="{x - 9:.0f}" y="{y - 9:.0f}" width="18" height="18" rx="3" fill="#333"/>'
                         f'<text x="{x:.0f}" y="{y + 4:.0f}" text-anchor="middle" font-size="11" fill="#fff" '
                         f'font-weight="700">P</text><text x="{x - 40:.0f}" y="{y - 13:.0f}" font-size="10" '
                         f'fill="#333">จุดพักรถ</text>')
            continue
        dorm = points.loc[p, "type"] == "dorm"
        num = ",".join(str(i) for i, _ in group)
        r = 9 if len(group) == 1 else 12
        parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="{"#fff" if dorm else color}" '
                     f'stroke="{color}" stroke-width="2"/>')
        parts.append(f'<text x="{x:.0f}" y="{y + 3.5:.0f}" text-anchor="middle" font-size="{10 if r == 9 else 8.5}" '
                     f'fill="{color if dorm else "#fff"}" font-weight="700">{num}</text>')
        label = "/".join(q for _, q in group)
        w = 6 * len(label)                                 # rough label width (px) at font-size 10
        for lx, ly, anchor in ((x + r + 3, y - 8, "start"), (x - r - 3, y - 8, "end"),
                               (x + r + 3, y + 16, "start"), (x - r - 3, y + 16, "end")):
            box = (lx if anchor == "start" else lx - w, ly - 10, w, 12)
            if not any(box[0] < b[0] + b[2] and b[0] < box[0] + box[2] and box[1] < b[1] + b[3] and b[1] < box[1] + box[3]
                       for b in placed + [m for m in marks if m != own]):
                break                                      # first spot clear of earlier labels and other markers
        placed.append(box)
        parts.append(f'<text x="{lx:.0f}" y="{ly:.0f}" font-size="10" fill="#333" text-anchor="{anchor}">'
                     f'{label}</text>')
    parts.append("</svg>")
    return "".join(parts)


def html_route(info, points, color):
    nm = name_of(points)
    k = info["k"]
    first = info["stops"][0][0]
    seq = " → ".join(nm(p) for p, _, _ in info["stops"])
    short = short_name(points)
    h = [f'<section class="page"><h2 style="color:{color}">สาย {k}</h2>',
         f'<p class="path">{html.escape(seq)} → กลับ {html.escape(nm(first))} '
         f'(1 รอบ {info["km"]:.1f} กม. ใช้เวลาประมาณ {info["cycle"]:.0f} นาที)</p>']
    h.append('<div class="row"><div>')
    stops = info["stops"]
    head = ("<tr><th>{}</th>" + "".join(
        f'<th class="{KIND_CLASS[kind]}">{html.escape(short(p))}' + ("<br><small>ออกรถ</small>" if kind == "ออกรถ" else "")
        + "</th>" for p, kind, _ in stops)
        + f'<th class="depot">กลับ{html.escape(short(first))}</th>{{}}</tr>')
    n_rows = sum(info["m"])
    h.append(f'<p class="big">รถออกทุก <b>{HEADWAY} นาที</b> ตั้งแต่ {hhmm(info["deps"][0])} ถึง '
             f'{hhmm(info["deps"][-1])} ({len(info["deps"])} รอบ) ทุกวันจันทร์–ศุกร์</p>')
    extra = [(t, m) for t, m in zip(info["deps"], info["m"]) if m > 1]
    h.append('<p>ช่วงคนเยอะปล่อยหลายคันพร้อมกัน: ' + (", ".join(f"{hhmm(t)} ({m} คัน)" for t, m in extra) or "-")
             + " รอบอื่นปล่อยรอบละ 1 คัน</p>")
    h.append(f'<p class="big">1 แถว = รถ 1 คันวิ่ง 1 รอบ (รวม {n_rows} คัน-รอบต่อวัน) อ่านจากซ้ายไปขวาตามที่รถวิ่ง'
             + '</p>')
    h.append('<table>' + head.format('รถ-รอบ</th><th>รอบที่</th><th class="bus">รถคันที่', ""))
    r = 0
    for n, (t, buses) in enumerate(zip(info["deps"], info["bus_of"]), start=1):
        shade = ' class="alt"' if n % 2 == 0 else ""
        for b in buses:
            r += 1
            h.append(f'<tr{shade}><td class="lab">R{r}</td><td>{n}</td><td class="bus">{b}</td>'
                     + "".join(f"<td>{hhmm(t + o)}</td>" for _, _, o in stops)
                     + f'<td>{hhmm(t + info["cycle"])}</td></tr>')
    h.append("</table>")
    h.append("<p class='note'><span class='up'>สีฟ้า = หอ</span> · <span class='down'>สีเขียว = ตึกเรียน</span> · "
             "รถคันที่ = เลขรถจริง รถคันเดียววิ่งได้หลายรอบ เพราะกลับมาที่ศูนย์ประชุมทุกรอบ "
             "แถวที่เวลาเหมือนกัน = ปล่อยหลายคันพร้อมกันในรอบนั้น</p>")
    h.append(f'</div><div>{route_svg(info, points, color)}'
             '<p class="note">วงกลมขาว = หอ (ขึ้นรถ), วงกลมทึบ = ตึกเรียน (ลงรถ), P = จุดพักรถ (ศูนย์ประชุม), ตัวเลข = ลำดับจุด, เส้นทึบ = เส้นทางตามถนนจริงช่วงที่รับส่งนักศึกษา, เส้นประ = รถวิ่งเปล่าจาก/กลับจุดพัก (ตามถนนจริง)</p></div></div>')
    h.append("</section>")
    return "".join(h)


def html_duties(duties):
    """Last page: one row per bus with all its rounds, so each driver can see their day."""
    h = [f"<section class='page'><h2>รถแต่ละคันวิ่งรอบไหนบ้าง ({len(duties)} คัน)</h2>",
         "<p class='path'>ตารางเดียวกับหน้าก่อน แต่มองจากรถแต่ละคัน: "
         + ("แต่ละสายมีรถของตัวเอง (เลข สาย-คัน เช่น 2-3 = คันที่ 3 ของสาย 2) ไม่ใช้รถของสายอื่น "
            if any("-" in str(b) for b in duties.index)
            else "รถที่กลับถึงศูนย์ประชุมแล้ว ใช้คันเลขน้อยสุดออกรอบถัดไป (สายไหนก็ได้) ")
         + ("รถของแต่ละสายสลับกันออกตามลำดับ 1 → 2 → … → 6 → 1 (ข้ามคันที่ยังไม่กลับ) ช่อง \"พักสั้นสุด\" = เวลาพักที่ศูนย์ประชุมระหว่างรอบที่สั้นที่สุดของคันนั้น "
            if any("-" in str(b) for b in duties.index) else "")
         + "แต่ละช่อง = สาย, เวลาออกจากศูนย์ประชุม – เวลากลับถึงศูนย์ประชุม</p>",
         "<table class='duty'><tr><th>รถคันที่</th><th>จำนวนรอบ</th><th>พักสั้นสุด (นาที)</th><th>รอบที่วิ่ง (เรียงตามเวลา)</th></tr>"]
    for b, row in duties.iterrows():
        cells = []
        for v in row.iloc[2:]:
            if not v:
                continue
            k = int(v.split()[1])
            cells.append(f"<span class='trip' style='border-color:{COLORS[k - 1]};color:{COLORS[k - 1]}'>{html.escape(v)}</span>")
        h.append(f"<tr><td class='bus'>{b}</td><td>{row['จำนวนรอบ']}</td><td>{row['พักสั้นสุด (นาที)']}</td>"
                 f"<td class='trips'>{''.join(cells)}</td></tr>")
    h.append("</table></section>")
    return "".join(h)


CSS = """
@page { size: A4 landscape; margin: 12mm; }
body { font-family: "Sarabun", "Thonburi", "Tahoma", sans-serif; color: #222; background: #fff; margin: 16px; }
h1 { margin: 0 0 4px; } h2 { margin: 0 0 4px; font-size: 26px; }
.page { page-break-after: always; margin-bottom: 32px; }
.page:last-child { page-break-after: auto; }
.path { margin: 0 0 10px; font-size: 14px; }
.big { font-size: 18px; margin: 0 0 8px; }
.row { display: flex; gap: 20px; align-items: flex-start; flex-wrap: wrap; }
.row > div:first-child { flex: 0 0 auto; max-width: 100%; overflow-x: auto; }
table { border-collapse: collapse; font-size: 13px; }
th, td { border: 1px solid #ccc; padding: 4px 6px; text-align: center; white-space: nowrap; }
th { background: #f1f3f5; font-size: 12px; } th small { font-weight: 400; }
td.lab { text-align: left; font-weight: 600; background: #f8f9fa; }
.up { color: #1971c2; } .down { color: #2b8a3e; } .depot { color: #333; font-weight: 700; } .bus { background: #fff9db; font-weight: 700; }
th.up { background: #e7f1fb; } th.down { background: #ebf7ee; } th.depot { background: #e9ecef; }
.summary td:nth-child(2) { text-align: left; }
.duty td.trips { text-align: left; white-space: normal; }
.trip { display: inline-block; border: 1px solid; border-radius: 4px; padding: 1px 6px; margin: 2px 4px 2px 0; font-size: 12px; }
tr.alt td { background-color: #f8f9fa; } tr.alt td.bus { background: #fff3bf; }
.foot td { background: #fff9db; font-weight: 600; }
.note { color: #666; font-size: 12px; margin: 6px 0; }
.map { width: 440px; max-width: 100%; border: 1px solid #ddd; border-radius: 6px; }
.summary td, .summary th { font-size: 14px; white-space: normal; }
"""


def write_html(path, infos, d, top, points):
    mode = f"รถทุกสายออกจากศูนย์ประชุมทุก {HEADWAY} นาที (07:30–16:20) สายละ 6 คัน"
    h = [f"<!doctype html><html lang='th'><head><meta charset='utf-8'><title>ตารางเดินรถ Uniflow EV</title>"
         f"<style>{CSS}</style></head><body>",
         "<section class='page'><h1>ตารางเดินรถ EV คณะวิทยาศาสตร์ฯ (หอใน → ตึกเรียน)</h1>",
         f"<p>{mode} · <b>อัลกอริทึม {top.algo}</b> (คำตอบที่ดีที่สุดจาก 10 การรัน คือ seed {int(top.seed)}) · "
         "ใช้เหมือนกันทุกวันจันทร์–ศุกร์</p>",
         "<table class='summary'><tr><th>สาย</th><th>เส้นทาง</th><th>ระยะ 1 รอบ</th><th>เวลา 1 รอบ</th><th>จำนวนรอบ/วัน</th><th>รอบแรก</th><th>รอบสุดท้าย</th></tr>"]
    nm = name_of(points)
    for info in infos:
        h.append(f"<tr><td style='color:{COLORS[info['k'] - 1]};font-weight:700'>สาย {info['k']}</td>"
                 f"<td style='text-align:left'>{html.escape(' → '.join(nm(p) for p, _, _ in info['stops']))}</td>"
                 f"<td>{info['km']:.1f} กม.</td><td>{info['cycle']:.0f} นาที</td>"
                 f"<td>{len(info['deps'])}</td><td>{hhmm(info['deps'][0])}</td><td>{hhmm(info['deps'][-1])}</td></tr>")
    h.append("</table>")
    h.append(f"<p>ผลจากการจำลอง (เฉลี่ย 10 ครั้ง): นักศึกษาไปสาย {d['late_rate']:.1%} · "
             f"รอเกิน 10 นาทีเฉลี่ย {d['early_min_per_trip']:.1f} นาทีต่อเที่ยว · "
             f"รถออกรวม {d['B']} คัน-รอบต่อวัน · ใช้รถพร้อมกันสูงสุด {d['buses']} คัน"
             + (f" · หมุนเวียนรถ {d['n_buses_assigned']} คัน (สายละ 6 คัน สลับกันออก 1→2→…→6 ให้คนขับได้พัก)"
                if d['n_buses_assigned'] != d['buses'] else "") + "</p>")
    h.append("<p class='note'>ระยะ 1 รอบ = ศูนย์ประชุม → หอ → ตึก → กลับศูนย์ประชุม (ระยะถนน ≈ ระยะเส้นตรง × 1.35) · "
             "เวลาคิดที่ความเร็วเฉลี่ย 20 กม./ชม. จอดป้ายละประมาณ 1 นาที</p></section>")
    for info in infos:
        h.append(html_route(info, points, COLORS[info["k"] - 1]))
    h.append(html_duties(d["duties"]))
    h.append("</body></html>")
    path.write_text("".join(h), encoding="utf-8")


# ------------------------------------------------------------------ Excel

def write_xlsx(path, infos, points, duties=None):
    nm = name_of(points)
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin", color="BBBBBB")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    for info in infos:
        color = COLORS[info["k"] - 1].lstrip("#")
        ws = wb.create_sheet(f"สาย {info['k']}")
        ws["A1"] = f"สาย {info['k']}"
        ws["A1"].font = Font(size=16, bold=True, color=color)
        first = info["stops"][0][0]
        ws["A2"] = " → ".join(nm(p) for p, _, _ in info["stops"]) + f" → กลับ {nm(first)}"
        stops = info["stops"]
        short = short_name(points)
        head = [""] + [f"{short(p)} (ออก)" if kind == "ออกรถ" else short(p) for p, kind, _ in stops] + [f"กลับ{short(first)}"]
        mins = [o for _, _, o in stops] + [info["cycle"]]
        extra = [(t, m) for t, m in zip(info["deps"], info["m"]) if m > 1]
        ws["A3"] = (f"รถออกทุก {HEADWAY} นาที {hhmm(info['deps'][0])}–{hhmm(info['deps'][-1])} ทุกวันจันทร์–ศุกร์ · "
                    "ปล่อยหลายคัน: " + (", ".join(f"{hhmm(t)} ({m} คัน)" for t, m in extra) or "-") + " · ") + \
            "1 แถว = รถ 1 คันวิ่ง 1 รอบ อ่านจากซ้ายไปขวาตามที่รถวิ่ง (รถคันที่ = เลขรถจริง คันเดียววิ่งได้หลายรอบ)"
        head = ["รถ-รอบ", "รอบที่", "รถคันที่"] + head[1:]
        rows, r = [], 0
        for n, (t, buses) in enumerate(zip(info["deps"], info["bus_of"]), start=1):
            for b in buses:
                r += 1
                rows.append([f"R{r}", n, b] + [hhmm(t + o) for o in mins])
        foot = []
        r0 = 5
        for j, v in enumerate(head, start=1):
            c = ws.cell(r0, j, v)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=color)
            c.alignment = Alignment(horizontal="center")
            c.border = box
        c0 = 4                                                    # first stop column
        for j, (p, kind, _) in enumerate(stops, start=c0):        # header colour by kind of stop
            ws.cell(r0, j).fill = PatternFill("solid", fgColor={"ขึ้นรถ": "1971C2", "ลงรถ": "2B8A3E"}.get(kind, "495057"))
            ws.cell(r0, j).alignment = Alignment(horizontal="center", wrap_text=True)
        for i, row in enumerate(rows + foot, start=r0 + 1):
            for j, v in enumerate(row, start=1):
                c = ws.cell(i, j, v)
                c.border = box
                c.alignment = Alignment(horizontal="center")
                if j == 3:
                    c.fill = PatternFill("solid", fgColor="FFF9DB")
                    c.font = Font(bold=True)
        ws.row_dimensions[r0].height = 32
        ws.column_dimensions["A"].width = 8
        for j in range(2, len(head) + 1):
            ws.column_dimensions[ws.cell(r0, j).column_letter].width = 13
        ws.freeze_panes = ws.cell(r0 + 1, c0)
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    if duties is not None:                               # one row per bus with all its rounds
        ws = wb.create_sheet("รถแต่ละคัน")
        ws["A1"] = f"รถแต่ละคันวิ่งรอบไหนบ้าง ({len(duties)} คัน)"
        ws["A1"].font = Font(size=16, bold=True)
        ws["A2"] = "แต่ละช่อง = สาย, เวลาออกจากศูนย์ประชุม-เวลากลับถึงศูนย์ประชุม"
        head = ["รถคันที่"] + list(duties.columns)
        for j, v in enumerate(head, start=1):
            c = ws.cell(4, j, v)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="495057")
            c.alignment = Alignment(horizontal="center")
            c.border = box
        for i, (b, row) in enumerate(duties.iterrows(), start=5):
            for j, v in enumerate([b] + list(row), start=1):
                c = ws.cell(i, j, v)
                c.border = box
                c.alignment = Alignment(horizontal="center")
                if j == 1:
                    c.fill = PatternFill("solid", fgColor="FFF9DB")
                    c.font = Font(bold=True)
        ws.column_dimensions["A"].width = 9
        ws.column_dimensions["B"].width = 10
        for j in range(3, len(head) + 1):
            ws.column_dimensions[ws.cell(4, j).column_letter].width = 19
        ws.freeze_panes = ws.cell(5, 3)
    wb.save(path)


def export(data, points, out_dir, algo=None):
    sol, top = load(folder, algo)
    infos, d = routes_info(sol, data)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path, pdf_path, xlsx_path = (out_dir / f"timetable_print.{x}" for x in ("html", "pdf", "xlsx"))
    write_html(html_path, infos, d, top, points)
    write_xlsx(xlsx_path, infos, points, d["duties"])
    print(f"saved {html_path}\nsaved {xlsx_path}")
    if Path(CHROME).exists():
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf_path}", html_path.as_uri()],
                       check=False, capture_output=True, timeout=120)
        print(f"saved {pdf_path}" if pdf_path.exists() else "PDF not made (open the HTML and print instead)")


def main():
    if folder is None:
        sys.exit("usage: python3 scripts/export_timetable.py <results folder> [all]")
    data = load_data()
    points = pd.read_csv(CLEAN / "points.csv").set_index("point_id")
    export(data, points, folder)                         # best run overall -> <folder>/timetable_print.*
    if len(sys.argv) > 2 and sys.argv[2] == "all":       # best run of each algorithm -> <folder>/timetables/<ALGO>/
        for algo in sorted(pd.read_csv(folder / "runs.csv").algo.unique()):
            export(data, points, folder / "timetables" / algo, algo)


if __name__ == "__main__":
    main()
