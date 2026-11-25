"""Figures of the report (docs/report/figures/) from the current results.

Run from the project root:  python3 docs/report/make_figures.py
Reads results/experiment_depot_routing_only/ (runs.csv, histories.csv, best.json) and data/clean/.
Routes are drawn along the road network with the same path the model's road distance uses (RoadNet.leg_lonlat).
"""
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import road_network  # noqa: E402

RES = ROOT / "results" / "experiment_depot_routing_only"
OUT = ROOT / "docs" / "report" / "figures"
ALGOS = ["SA", "GA", "ACO", "PSO"]
COLOR = {"SA": "#1f77b4", "GA": "#d62728", "ACO": "#ff7f0e", "PSO": "#2ca02c"}
D_OLD, LATE_OLD = 1485.2, 35.0
ROUTE_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b"]

points = pd.read_csv(ROOT / "data" / "clean" / "points.csv").set_index("point_id")
lat0, lon0 = points["lat"].mean(), points["lon"].mean()


def to_xy(lat, lon):
    return (lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_574


def draw_roads(ax, rn):
    seen = set()
    for u, v, k in rn.G.edges(keys=True):
        if (v, u) in seen:
            continue
        seen.add((u, v))
        xs, ys = zip(*[to_xy(la, lo) for lo, la in rn.edge_geom(u, v, k).coords])
        ax.plot(xs, ys, color="#d9d9d9", lw=0.8, zorder=1)


def frame(ax, pad=150):
    xy = [to_xy(r.stop_lat, r.stop_lon) for r in points.itertuples()]
    ax.set_xlim(min(x for x, _ in xy) - pad, max(x for x, _ in xy) + pad)
    ax.set_ylim(min(y for _, y in xy) - pad, max(y for _, y in xy) + pad)
    ax.set_aspect("equal")


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.set_xlim(0, 10), ax.set_ylim(0, 5.4), ax.axis("off")
    boxes = [(0.3, 3.2, "1. Raw data\n(timetables, dorms,\nstops, old routes, OSM map)"),
             (3.65, 3.2, "2. Clean data\n(students, schedule, points,\nroad-network distances)"),
             (7.0, 3.2, "3. Algorithm\n(SA / GA / PSO / ACO)"),
             (7.0, 0.35, "4. Solution + repair\n(5 routes: stop\norder per route)"),
             (3.65, 0.35, "5. Simulation\n(Sequential Random,\nseeds 0, 1, 2)"),
             (0.3, 0.35, "6. Objective Z\n(late + early,\nkm per day)")]
    for i, (x, y, t) in enumerate(boxes):
        ax.add_patch(FancyBboxPatch((x, y), 2.7, 1.8, boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc="#fce8dc" if i == 2 else "#e8eef9", ec="#333", lw=1.5))
        ax.text(x + 1.35, y + 0.9, t, ha="center", va="center", fontsize=12.5)
    arrow = dict(arrowstyle="->", lw=2.2, color="black")
    ax.annotate("", (3.6, 4.1), (3.05, 4.1), arrowprops=arrow)
    ax.annotate("", (6.95, 4.1), (6.4, 4.1), arrowprops=arrow)
    ax.annotate("", (8.35, 2.2), (8.35, 3.15), arrowprops=arrow)
    ax.annotate("", (6.4, 1.25), (6.95, 1.25), arrowprops=arrow)
    ax.annotate("", (3.05, 1.25), (3.6, 1.25), arrowprops=arrow)
    ax.annotate("", (6.95, 3.25), (3.05, 2.1),
                arrowprops=dict(arrowstyle="->", lw=2, color="#b35806", ls="--"))
    ax.text(1.65, 2.6, "Z guides the next search step\n(budget 2,000 evaluations)", ha="center",
            fontsize=11, color="#b35806")
    fig.savefig(OUT / "fig_pipeline.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_points(rn):
    stud = pd.read_csv(ROOT / "data" / "clean" / "students.csv")["stop"].value_counts()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    draw_roads(ax, rn)
    for p, r in points.iterrows():
        x, y = to_xy(r.stop_lat, r.stop_lon)
        if r.type == "dorm":
            ax.scatter(x, y, s=40 + stud.get(p, 0) * 1.2, c="#4a90e2", ec="black", zorder=3)
        elif r.type == "building":
            ax.scatter(x, y, s=80, marker="s", c="#f0a23b", ec="black", zorder=3)
        else:
            ax.scatter(x, y, s=220, marker="*", c="#d62728", ec="black", zorder=3)
        ax.annotate(p, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=8.5, zorder=4)
    ax.scatter([], [], s=50, c="#4a90e2", ec="black", label="Dorm stop (size = students)")
    ax.scatter([], [], s=50, marker="s", c="#f0a23b", ec="black", label="Building bus stop")
    ax.scatter([], [], s=120, marker="*", c="#d62728", ec="black", label="Depot (Convention)")
    ax.plot([], [], color="#bdbdbd", lw=1, label="Road network (OSM)")
    ax.legend(loc="lower left", fontsize=8.5)
    frame(ax)
    ax.set_xlabel("x (m)"), ax.set_ylabel("y (m)")
    fig.savefig(OUT / "fig_points.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_convergence():
    h = pd.read_csv(RES / "histories.csv")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for a in ALGOS:
        g = h[h.algo == a].pivot_table(index="eval", columns="seed", values="best_Z").sort_index().ffill()
        ax.plot(g.index, g.mean(axis=1), label=a, color=COLOR[a], lw=2)
    ax.set_xlabel("Evaluations"), ax.set_ylabel("Best Z (mean of 10 runs)")
    ax.set_ylim(top=0.62)
    ax.grid(alpha=0.3), ax.legend()
    fig.savefig(OUT / "fig_convergence.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_results():
    r = pd.read_csv(RES / "runs.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    bp = a1.boxplot([r[r.algo == a].Z for a in ALGOS], tick_labels=ALGOS, patch_artist=True)
    for patch, a in zip(bp["boxes"], ALGOS):
        patch.set(facecolor=COLOR[a], alpha=0.6)
    a1.set_title("Z over 10 runs"), a1.set_ylabel("Z (lower is better)"), a1.grid(axis="y", alpha=0.3)
    for a in ALGOS:
        g = r[r.algo == a]
        a2.scatter(g.km, g.late_rate * 100, c=COLOR[a], ec="black", label=a, zorder=3)
    a2.axvline(D_OLD, ls="--", color="black", lw=1)
    a2.text(D_OLD + 8, 11.5, f"old timetable\n{D_OLD:,.0f} km/day\n(late {LATE_OLD:.0f}%)", fontsize=8.5)
    a2.set_title("Late vs distance (each run)"), a2.set_xlabel("Distance (km/day)"), a2.set_ylabel("Late trips (%)")
    a2.grid(alpha=0.3), a2.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "fig_results.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_best_routes(rn):
    r = pd.read_csv(RES / "runs.csv")
    top = r.loc[r.Z.idxmin()]
    sol = json.load(open(RES / "best.json"))[f"{top.algo}_{top.seed}"]
    snaps = road_network.point_snaps(points.reset_index())
    dist = pd.read_csv(ROOT / "data" / "clean" / "road_distance_km.csv", index_col=0)
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.6))
    for i, (route, ax) in enumerate(zip(sol, axes.flat)):
        c = ROUTE_COLORS[i]
        seq = ["Convention"] + route["dorms"] + route["blds"] + ["Convention"]
        km = sum(dist.at[a, b] for a, b in zip(seq, seq[1:]))
        draw_roads(ax, rn)
        for j, (a, b) in enumerate(zip(seq, seq[1:])):
            xs, ys = zip(*[to_xy(la, lo) for lo, la in rn.leg_lonlat(snaps[a], snaps[b])])
            empty = j == 0 or j == len(seq) - 2
            ax.plot(xs, ys, color=c, lw=1.4 if empty else 2.6, ls="--" if empty else "-", alpha=0.85, zorder=2)
        for n, p in enumerate(seq[1:-1], start=1):
            x, y = to_xy(points.at[p, "stop_lat"], points.at[p, "stop_lon"])
            dorm = points.at[p, "type"] == "dorm"
            ax.scatter(x, y, s=150, c="white" if dorm else c, ec=c, lw=2, zorder=3)
            ax.text(x, y, str(n), ha="center", va="center", fontsize=7.5, color=c if dorm else "white",
                    weight="bold", zorder=4)
            off = {"LC2": (-26, 9), "LC5": (6, 9)}.get(p, (7, 5))
            ax.annotate(p, (x, y), xytext=off, textcoords="offset points", fontsize=7.5, zorder=4)
        x, y = to_xy(points.at["Convention", "stop_lat"], points.at["Convention", "stop_lon"])
        ax.scatter(x, y, s=140, marker="s", c="#333", zorder=3)
        ax.text(x, y, "P", ha="center", va="center", fontsize=8, color="white", weight="bold", zorder=4)
        frame(ax, pad=140)
        ax.set_xticks([]), ax.set_yticks([])
        ax.set_title(f"Route {i + 1} ({km:.2f} km per loop)", fontsize=10.5)
        ax.text(0.5, -0.06, " > ".join(route["dorms"]) + " | " + " > ".join(route["blds"]),
                transform=ax.transAxes, ha="center", va="top", fontsize=8)
    leg = axes.flat[5]
    leg.axis("off")
    leg.text(0.0, 0.8, f"Best solution: {top.algo} seed {int(top.seed)}\n"
                       f"Z {top.Z:.3f}, late {top.late_rate * 100:.1f}%\n"
                       f"{top.km:,.0f} km/day, {int(top.B)} bus rounds/day", fontsize=10.5, va="top")
    leg.plot([0.02, 0.18], [0.3, 0.3], color="#555", lw=2.6), leg.text(0.22, 0.3, "carrying students", va="center")
    leg.plot([0.02, 0.18], [0.18, 0.18], color="#555", lw=1.4, ls="--"), leg.text(0.22, 0.18, "empty run to / from depot P", va="center")
    leg.text(0.02, 0.05, "white circle = dorm stop, filled = building\nnumber = stop order", fontsize=9, va="top")
    leg.set_xlim(0, 1), leg.set_ylim(-0.2, 1)
    fig.tight_layout()
    fig.savefig(OUT / "fig_best_routes.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    rn = road_network.net()
    fig_pipeline()
    fig_points(rn)
    fig_convergence()
    fig_results()
    fig_best_routes(rn)
    print("written:", ", ".join(sorted(p.name for p in OUT.glob("fig_*.png"))))
