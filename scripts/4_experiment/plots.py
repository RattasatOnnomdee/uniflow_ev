"""Pictures and tables shared by report.py and the notebook.

  draw_graph(world, lines, ax)   the map as a graph: points are circles, a line is a chain of arrows
                                 (dashed arrow = empty drive back to the first point); with no lines,
                                 every pair of points is joined and labelled with its distance
  timetable(world, lines, ...)   the solution as a train-style timetable: a row per point, a column
                                 per trip, "." where that trip does not stop
"""
import math

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

LINE_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2"]
DORM_COLOR, BUILDING_COLOR = "#0b3d66", "#a33b20"
MIN_GAP = 0.22   # km: the smallest gap between two circles in the picture (positions only, not distances)


def hhmm(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def positions(world):
    """Graph layout from the real coordinates (x = east, y = north), so the picture keeps the campus shape."""
    import pandas as pd
    from sim import ROOT
    pts = pd.read_csv(ROOT / "data" / "derived" / "points.csv", encoding="utf-8-sig")
    c = math.cos(math.radians(pts["lat"].mean()))
    xy = np.array([((lon - pts["lon"].mean()) * c * 111.32, (lat - pts["lat"].mean()) * 110.57)
                   for lat, lon in zip(pts["lat"], pts["lon"])])
    for _ in range(200):                      # push apart points closer than MIN_GAP km (e.g. Dorm_EFM, LC1)
        moved = False
        for i in range(len(xy)):
            for j in range(i + 1, len(xy)):
                d = xy[j] - xy[i]
                n = np.hypot(*d)
                if n < MIN_GAP:
                    step = (MIN_GAP - n) / 2 * (d / n if n > 0 else np.array([1.0, 0.0]))
                    xy[i] -= step; xy[j] += step; moved = True
        if not moved:
            break
    return dict(zip(pts["place"], map(tuple, xy)))


def draw_graph(world, lines=(), ax=None, title=None, distances=False, names=None):
    ax = ax or plt.gca()
    pos = positions(world)
    G = nx.MultiDiGraph()
    G.add_nodes_from(world.points)
    colors = [DORM_COLOR if world.types[p] == "dorm" else BUILDING_COLOR for p in world.points]
    if distances:
        # every point joined to its `distances` nearest points (True = 3), labelled in km; the full
        # matrix is too dense to read as a picture (it is printed as a table instead)
        k = 3 if distances is True else int(distances)
        H = nx.Graph()
        for i, a in enumerate(world.points):
            for j in np.argsort(world.dist[i])[1:k + 1]:
                H.add_edge(a, world.points[j], km=world.dist[i, j])
        nx.draw_networkx_edges(H, pos, ax=ax, edge_color="#999999", width=1.2, node_size=1500)
        nx.draw_networkx_edge_labels(H, pos, ax=ax, font_size=8,
                                     edge_labels={(a, b): f"{d['km']:.2f}" for a, b, d in H.edges(data=True)})
    for i, l in enumerate(lines):
        col = LINE_COLORS[i % len(LINE_COLORS)]
        names_l = [world.points[p] for p in l]
        rad = 0.08 + 0.06 * i
        nx.draw_networkx_edges(G, pos, edgelist=list(zip(names_l, names_l[1:])), ax=ax, edge_color=col, width=2.2,
                               arrows=True, arrowsize=16, connectionstyle=f"arc3,rad={rad}", node_size=1500)
        nx.draw_networkx_edges(G, pos, edgelist=[(names_l[-1], names_l[0])], ax=ax, edge_color=col, width=1.2,
                               style="dashed", arrows=True, arrowsize=10, connectionstyle=f"arc3,rad={rad}",
                               node_size=1500)
        label = (names[i] if names else f"Line {chr(65 + i)}") + ": " + " → ".join(names_l)
        ax.plot([], [], color=col, lw=2.2, label=label)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=colors, node_size=1500)
    nx.draw_networkx_labels(G, pos, ax=ax, font_color="white", font_size=8, font_weight="bold")
    if lines:
        ax.plot([], [], color="#555555", lw=1.2, ls="--", label="drive back empty")
        ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=1, frameon=False)
    ax.set_aspect("equal"); ax.axis("off")
    if title:
        ax.set_title(title)
    return ax


def timetable(world, lines, start="07:00", end="10:00", names=None):
    """Train-style timetable: rows = the 10 points (dorm areas first), columns = trips that leave the
    first point between start and end, ordered by time; "." = the trip passes without stopping."""
    t0, t1 = (int(s[:2]) * 60 + int(s[3:]) for s in (start, end))
    order = [p for p in world.points if world.types[p] == "dorm"] + [p for p in world.points if world.types[p] != "dorm"]
    cols = []
    for i, l in enumerate(lines):
        off, _ = world.line_times(l)
        name = names[i] if names else f"Line {chr(65 + i)}"
        for k, d in enumerate(world.departures):
            if t0 <= d <= t1:
                times = {}
                for p, o in zip(l, off):
                    times.setdefault(world.points[p], hhmm(d + o))   # first visit (where riders board)
                cols.append((d, f"{name} #{k + 1}", times))
    cols.sort(key=lambda c: c[0])
    table = pd.DataFrame({label: [times.get(p, ".") for p in order] for _, label, times in cols}, index=order)
    table.index.name = "point"
    return table
