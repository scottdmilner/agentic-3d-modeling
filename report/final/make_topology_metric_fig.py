"""Paper figure for the two quad-topology metrics (bad edge-loop terminations, high-valence vertices).

    harness/bin/blender5 --background --factory-startup --python report/final/fixture_dump_blender.py
    .vision-venv/bin/python report/final/make_topology_metric_fig.py

Two cylinders with the same silhouette (fixtures paper_cyl_fan / paper_cyl_quad from fixture_dump_blender.py):
triangle-fan caps vs an all-quad mesh. Each panel traces a few edge loops with the rule of harness/mesh_flow.py
(continue through interior, valence-4, all-quad vertices along the edge that shares no face) and marks vertices by
valence. The numbers printed under each panel are the real metric values from mesh_flow._analyze (fixtures.json);
the loop tracer here is a re-implementation used only for drawing, and is checked against those values.

Writes figs/fig_topology_metrics.pdf and .png.
"""
import json
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

HERE = Path(__file__).resolve().parent
FIGS = HERE / "figs"
BLUE, ORANGE, RED, TEXT, TEXT2 = "#257de0", "#f47230", "#c8102e", "#191919", "#555555"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"],
                     "font.size": 9, "text.color": TEXT, "figure.facecolor": "white", "savefig.facecolor": "white",
                     "pdf.fonttype": 42})
ELEV, AZIM = 30, -60


class Mesh:
    def __init__(self, d):
        self.V = np.array(d["verts"])
        self.F = d["faces"]
        self.ef = defaultdict(set)      # edge -> faces
        self.ve = defaultdict(set)      # vertex -> edges
        self.vf = defaultdict(set)
        for fi, f in enumerate(self.F):
            for i in range(len(f)):
                e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
                self.ef[e].add(fi)
                self.ve[e[0]].add(e); self.ve[e[1]].add(e)
                self.vf[f[i]].add(fi)
        self.edges = list(self.ef)

    def valence(self, v):
        return len(self.ve[v])

    def step(self, e, v):
        """mesh_flow._loops.step for closed manifold meshes (the fixtures have no boundary)."""
        allq = all(len(self.F[f]) == 4 for f in self.vf[v])
        deg = self.valence(v)
        if not allq:
            return None, "bad"
        if deg != 4:
            return None, ("pole" if deg in (3, 5) else "bad")
        nxt = [x for x in self.ve[v] if x != e and not (self.ef[x] & self.ef[e])]
        return (nxt[0], None) if len(nxt) == 1 else (None, "bad")

    def trace(self, e0):
        """Returns (edges, closed, [(end_vertex, termination), ...])."""
        loop, ends, closed = [e0], [], False
        seen = {e0}
        for start in (e0[1], e0[0]):
            cur, v = e0, start
            while True:
                nxt, term = self.step(cur, v)
                if nxt is None:
                    ends.append((v, term)); break
                if nxt in seen:
                    closed = nxt == e0; break
                seen.add(nxt); loop.append(nxt)
                v, cur = (nxt[1] if nxt[0] == v else nxt[0]), nxt
            if closed:
                break
        return loop, closed, ends

    def bad_per100(self):
        visited, bad = set(), 0
        for e in self.edges:
            if e in visited:
                continue
            loop, _, ends = self.trace(e)
            visited |= set(loop)
            bad += sum(t == "bad" for _, t in ends)
        return 100 * bad / len(self.edges)


def view_dir():
    el, az = np.radians(ELEV), np.radians(AZIM)
    return np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])


def pick_edge(m, kind, z, ang):
    """Edge nearest to height z and azimuth ang (deg): kind 'ring' (horizontal) or 'vert' (vertical)."""
    best, bd = None, 1e9
    for e in m.edges:
        a, b = m.V[e[0]], m.V[e[1]]
        dz = abs(a[2] - b[2])
        if (kind == "ring") != (dz < 1e-6) or np.hypot(*((a + b) / 2)[:2]) < 0.9:
            continue
        c = (a + b) / 2
        d = abs(c[2] - z) + 0.5 * abs(((np.degrees(np.arctan2(c[1], c[0])) - ang + 180) % 360) - 180) / 30
        if d < bd:
            best, bd = e, d
    return best


def panel(ax, m, loops, title, metrics):
    vd = view_dir()
    vis_faces = set()
    polys = []
    for fi, f in enumerate(m.F):
        P = m.V[f]
        n = np.cross(P[1] - P[0], P[2] - P[0])
        if np.dot(n, P.mean(0)) < 0:
            n = -n
        if np.dot(n, vd) > 1e-6:
            vis_faces.add(fi); polys.append(P)
    ax.add_collection3d(Poly3DCollection(polys, facecolor="#f2f2f2", edgecolor="#9a9a9a", linewidths=0.35))
    vis_v = {v for fi in vis_faces for v in m.F[fi]}

    for e0 in loops:
        edges, closed, ends = m.trace(e0)
        col = BLUE if closed or all(t != "bad" for _, t in ends) else ORANGE
        segs = [m.V[list(e)] for e in edges if m.ef[e] & vis_faces]
        ax.add_collection3d(Line3DCollection(segs, colors=col, linewidths=2.0, capstyle="round"))
        for v, t in ends:
            if t == "bad" and v in vis_v:
                ax.scatter(*m.V[v], marker="X", s=70, color=ORANGE, edgecolor="white", linewidth=0.8,
                           depthshade=False)

    for v in sorted(vis_v):
        k = m.valence(v)
        if k >= 6:
            ax.scatter(*m.V[v], s=70, color=RED, edgecolor="white", linewidth=1.0, depthshade=False)
            ax.text(*(m.V[v] + [0.05, 0, 0.18]), f"valence {k}", fontsize=7.5, color=RED, ha="center",
                    fontweight="bold")
        elif k in (3, 5):
            ax.scatter(*m.V[v], s=30, color="white", edgecolor=TEXT, linewidth=1.1, depthshade=False)

    ax.view_init(elev=ELEV, azim=AZIM)
    ax.set_box_aspect((1, 1, 1.2))
    ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_zlim(-1.2, 1.2)
    ax.set_axis_off()
    ax.set_title(title, fontsize=10, pad=-2)
    ax.text2D(0.5, -0.01, f"bad loop ends / 100 edges: {metrics['loop_bad_term_per100']:.0f}\n"
                          f"high-valence vertices: {100 * metrics['high_valence_frac']:.1f}%",
              transform=ax.transAxes, ha="center", va="top", fontsize=8.5, color=TEXT, linespacing=1.4)


def main():
    fx = json.load(open(FIGS / "fixtures.json"))
    fig = plt.figure(figsize=(5.5, 3.5), dpi=300)
    specs = [("paper_cyl_fan", "(a) Triangle-fan caps"), ("paper_cyl_quad", "(b) All-quad")]
    for k, (name, title) in enumerate(specs):
        m = Mesh(fx[name])
        mine, ref = m.bad_per100(), fx[name]["metrics"]["loop_bad_term_per100"]
        assert abs(mine - ref) < 1e-9, (name, mine, ref)            # drawing tracer == mesh_flow
        hv = [v for v in range(len(m.V)) if m.valence(v) >= 6]
        assert abs(len(hv) / len(m.V) - fx[name]["metrics"]["high_valence_frac"]) < 1e-9
        loops = [pick_edge(m, "ring", 0.0, -60), pick_edge(m, "vert", 0.4, -95), pick_edge(m, "vert", 0.4, -20)]
        ax = fig.add_subplot(1, 2, k + 1, projection="3d", computed_zorder=False)
        panel(ax, m, loops, title, fx[name]["metrics"])
        print(name, "bad/100", round(mine, 2), "high-valence", len(hv), "of", len(m.V))

    handles = [Line2D([], [], color=BLUE, lw=2, label="loop closes"),
               Line2D([], [], color=ORANGE, lw=2, marker="X", markersize=7, markeredgecolor="white",
                      label="loop ends at a bad vertex"),
               Line2D([], [], ls="", marker="o", markersize=5.5, markerfacecolor="white", markeredgecolor=TEXT,
                      label="valence 3 or 5 (acceptable)"),
               Line2D([], [], ls="", marker="o", markersize=7, color=RED, markeredgecolor="white",
                      label=r"valence $\geq$6 (bad)")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.01), ncol=2, frameon=False, fontsize=8, columnspacing=1.6,
               handlelength=1.8)
    fig.subplots_adjust(left=-0.05, right=1.05, top=0.95, bottom=0.29, wspace=-0.25)
    for ext in ("pdf", "png"):
        fig.savefig(FIGS / f"fig_topology_metrics.{ext}")
    print("wrote", FIGS / "fig_topology_metrics.pdf")


if __name__ == "__main__":
    main()
