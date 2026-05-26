"""TikZ figure renderer.

Each figure type maps to a function that accepts a ``data`` dict (already
Jinja2-resolved) and returns a self-contained LaTeX snippet (TikZ or otherwise)
ready to be embedded in a ``\\begin{figure}`` environment.

Supported types
---------------
- ``number_line``      — Droite graduée
- ``right_triangle``   — Triangle rectangle
- ``thales_figure``    — Configuration de Thalès
- ``flowchart``        — Programme de calcul
- ``cartesian_plot``   — Repère cartésien
- ``scratch_blocks``   — Blocs Scratch (pseudo-TikZ)
- ``polygon``          — Polygone labellisé
- ``bar_chart``        — Diagramme en barres
- ``pie_chart``        — Diagramme circulaire
"""

from __future__ import annotations

import math
from typing import Any


class FigureRenderError(Exception):
    """Raised when a figure cannot be rendered."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _num(v) -> float:
    """Coerce a value (possibly a Jinja2-rendered string) to float."""
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_RENDERERS: dict[str, "Callable[[dict[str, Any]], str]"] = {}


def _register(name: str):
    def decorator(fn):
        _RENDERERS[name] = fn
        return fn
    return decorator


def render_figure(figure_type: str, data: dict[str, Any]) -> str:
    """Dispatch to the appropriate renderer for *figure_type*.

    Returns a LaTeX string (TikZ code or tabular, etc.).
    """
    if figure_type not in _RENDERERS:
        raise FigureRenderError(
            f"Unknown figure type {figure_type!r}. "
            f"Supported: {sorted(_RENDERERS)}"
        )
    return _RENDERERS[figure_type](data)


# ---------------------------------------------------------------------------
# number_line
# ---------------------------------------------------------------------------

@_register("number_line")
def _render_number_line(data: dict[str, Any]) -> str:
    """Render a graduated number line.

    Expected data keys
    ------------------
    min : number
    max : number
    divisions : int, optional (default: max - min)
    points : list[dict] with keys ``value`` and ``label``, optional
    """
    lo = float(data.get("min", 0))
    hi = float(data.get("max", 10))
    divisions = int(data.get("divisions", int(hi - lo)))
    length = 8  # cm
    unit = length / (hi - lo)

    points_tex = ""
    for pt in data.get("points", []):
        val = float(str(pt.get("value", 0)).replace(",", "."))
        label = pt.get("label", "")
        x = (val - lo) * unit
        points_tex += (
            f"  \\fill ({x:.3f},0) circle (2pt);\n"
            f"  \\node[above] at ({x:.3f},0.1) {{${label}$}};\n"
        )

    tick_tex = ""
    step = (hi - lo) / divisions
    for i in range(divisions + 1):
        val = lo + i * step
        x = i * unit * step / step  # = i * unit * step / step simplification
        x = (val - lo) * unit
        label = int(val) if val == int(val) else f"{val:.2g}"
        tick_tex += (
            f"  \\draw ({x:.3f},-0.1) -- ({x:.3f},0.1);\n"
            f"  \\node[below] at ({x:.3f},-0.15) {{${label}$}};\n"
        )

    return (
        "\\begin{tikzpicture}\n"
        f"  \\draw[->] (-0.3,0) -- ({length + 0.3:.3f},0);\n"
        + tick_tex
        + points_tex
        + "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# right_triangle
# ---------------------------------------------------------------------------

@_register("right_triangle")
def _render_right_triangle(data: dict[str, Any]) -> str:
    """Render a labeled right triangle.

    Expected data keys
    ------------------
    vertices : dict {name: [x, y]} — 3 vertices
    right_angle_at : str — name of the vertex at the right angle
    labels : dict {vertex_name: display_label}, optional
    sides : dict {side_name: length_label}, optional (side_name like "AB")
    angles : dict {vertex_name: angle_label}, optional
    """
    vertices: dict[str, list[float]] = data.get("vertices", {
        "A": [0, 0], "B": [4, 0], "C": [0, 3]
    })
    right_at = data.get("right_angle_at", list(vertices.keys())[0])
    labels = data.get("labels", {})
    sides = data.get("sides", {})
    angles_labels = data.get("angles", {})

    # Vertex nodes
    vnames = list(vertices.keys())
    path_coords = " -- ".join(f"({vertices[v][0]},{vertices[v][1]})" for v in vnames)

    nodes_tex = ""
    for vname, (x, y) in vertices.items():
        display = labels.get(vname, vname)
        # Simple offset: push away from centroid
        cx = sum(p[0] for p in vertices.values()) / len(vertices)
        cy = sum(p[1] for p in vertices.values()) / len(vertices)
        dx = (x - cx) * 0.15
        dy = (y - cy) * 0.15
        nodes_tex += f"  \\node at ({x + dx:.3f},{y + dy:.3f}) {{${display}$}};\n"

    # Right angle mark
    ra_x, ra_y = vertices[right_at]
    right_mark = (
        f"  \\draw ({ra_x + 0.2:.3f},{ra_y:.3f}) -- ({ra_x + 0.2:.3f},{ra_y + 0.2:.3f}) "
        f"-- ({ra_x:.3f},{ra_y + 0.2:.3f});\n"
    )

    # Side labels (midpoints)
    side_tex = ""
    for side_name, length_label in sides.items():
        if len(side_name) == 2 and side_name[0] in vertices and side_name[1] in vertices:
            ax, ay = vertices[side_name[0]]
            bx, by = vertices[side_name[1]]
            mx, my = (ax + bx) / 2, (ay + by) / 2
            # Perpendicular offset
            dx, dy = by - ay, -(bx - ax)
            norm = (dx**2 + dy**2) ** 0.5
            if norm > 0:
                dx, dy = dx / norm * 0.3, dy / norm * 0.3
            side_tex += f"  \\node at ({mx + dx:.3f},{my + dy:.3f}) {{${length_label}$}};\n"

    return (
        "\\begin{tikzpicture}\n"
        f"  \\draw {path_coords} -- cycle;\n"
        + right_mark
        + nodes_tex
        + side_tex
        + "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# thales_figure
# ---------------------------------------------------------------------------

@_register("thales_figure")
def _render_thales_figure(data: dict[str, Any]) -> str:
    """Render a Thales configuration with two secants from O.

    Expected data keys
    ------------------
    oa : number — length OA (A between O and M)
    om : number — length OM
    mn : number — length MN (labelled on figure)
    ab : number — length AB (labelled on figure), optional
    """
    oa = _num(data.get("oa", 2))
    om = _num(data.get("om", 4))
    mn_val = _num(data.get("mn", 3))
    ab_val = data.get("ab", None)

    if om == 0:
        return "% thales_figure: om cannot be zero"

    ratio = oa / om          # fraction where A lies on segment OM
    m_dist = 4.0             # OM maps to 4 TikZ units
    a_dist = m_dist * ratio

    # Two rays from O: ray1 horizontal, ray2 at 55°
    angle = math.radians(55)
    m = (m_dist, 0.0)
    a = (a_dist, 0.0)
    n = (m_dist * math.cos(angle), m_dist * math.sin(angle))
    b = (a_dist * math.cos(angle), a_dist * math.sin(angle))

    def pt(p: tuple) -> str:
        return f"({p[0]:.3f},{p[1]:.3f})"

    # Mid-points of MN and AB for length labels
    mn_mid = ((m[0]+n[0])/2, (m[1]+n[1])/2)
    ab_mid = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    # Outward normal of MN (perpendicular, pointing away from O)
    mn_dx, mn_dy = n[0]-m[0], n[1]-m[1]
    mn_len = math.hypot(mn_dx, mn_dy)
    mn_nx, mn_ny = mn_dy/mn_len * 0.35, -mn_dx/mn_len * 0.35
    # Check it points away from O
    if mn_nx * mn_mid[0] + mn_ny * mn_mid[1] < 0:
        mn_nx, mn_ny = -mn_nx, -mn_ny

    tex = (
        "\\begin{center}\n"
        "\\begin{tikzpicture}[scale=1]\n"
        # Extend rays slightly beyond M and N
        f"  \\draw[shorten >=-4pt] (0,0) -- {pt(m)};\n"
        f"  \\draw[shorten >=-4pt] (0,0) -- {pt(n)};\n"
        # Parallel lines AB and MN
        f"  \\draw {pt(a)} -- {pt(b)};\n"
        f"  \\draw {pt(m)} -- {pt(n)};\n"
        # Points
        f"  \\fill (0,0) circle (1.5pt);\n"
        f"  \\fill {pt(a)} circle (1.5pt);\n"
        f"  \\fill {pt(m)} circle (1.5pt);\n"
        f"  \\fill {pt(b)} circle (1.5pt);\n"
        f"  \\fill {pt(n)} circle (1.5pt);\n"
        # Labels
        f"  \\node[below left] at (0,0) {{$O$}};\n"
        f"  \\node[below] at {pt(a)} {{$A$}};\n"
        f"  \\node[below] at {pt(m)} {{$M$}};\n"
        f"  \\node[above left] at {pt(b)} {{$B$}};\n"
        f"  \\node[above] at {pt(n)} {{$N$}};\n"
        # Length label on MN
        f"  \\node[font=\\small] at "
        f"({mn_mid[0]+mn_nx:.3f},{mn_mid[1]+mn_ny:.3f}) "
        f"{{$MN={mn_val:g}$}};\n"
    )
    # Length label on AB if provided
    if ab_val is not None:
        ab_dx, ab_dy = b[0]-a[0], b[1]-a[1]
        ab_len = math.hypot(ab_dx, ab_dy)
        ab_nx, ab_ny = ab_dy/ab_len * 0.35, -ab_dx/ab_len * 0.35
        if ab_nx * ab_mid[0] + ab_ny * ab_mid[1] < 0:
            ab_nx, ab_ny = -ab_nx, -ab_ny
        ab_num = _num(ab_val)
        tex += (
            f"  \\node[font=\\small] at "
            f"({ab_mid[0]+ab_nx:.3f},{ab_mid[1]+ab_ny:.3f}) "
            f"{{$AB={ab_num:g}$}};\n"
        )
    tex += "\\end{tikzpicture}\n\\end{center}"
    return tex


# ---------------------------------------------------------------------------
# flowchart
# ---------------------------------------------------------------------------

@_register("flowchart")
def _render_flowchart(data: dict[str, Any]) -> str:
    """Render a programme de calcul as a vertical flowchart.

    Expected data keys
    ------------------
    steps : list[str] — each step is a string (already Jinja2-rendered)
    """
    steps: list[str] = data.get("steps", [])
    if not steps:
        return "% empty flowchart"

    box_width = 5   # cm
    box_height = 0.8
    gap = 0.4
    total_height = len(steps) * (box_height + gap)

    boxes_tex = ""
    arrows_tex = ""
    y = total_height

    for i, step in enumerate(steps):
        y_top = y - i * (box_height + gap)
        y_bottom = y_top - box_height
        y_mid = (y_top + y_bottom) / 2
        x_left = 0
        x_right = box_width

        # Rectangle
        boxes_tex += (
            f"  \\draw ({x_left},{y_bottom:.3f}) rectangle ({x_right},{y_top:.3f});\n"
            f"  \\node at ({box_width / 2},{y_mid:.3f}) {{{step}}};\n"
        )

        # Arrow to next box
        if i < len(steps) - 1:
            arrow_y_start = y_bottom
            arrow_y_end = arrow_y_start - gap
            arrows_tex += (
                f"  \\draw[->] ({box_width / 2:.3f},{arrow_y_start:.3f}) -- "
                f"({box_width / 2:.3f},{arrow_y_end:.3f});\n"
            )

    return (
        "\\begin{tikzpicture}\n"
        + boxes_tex
        + arrows_tex
        + "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# cartesian_plot
# ---------------------------------------------------------------------------

@_register("cartesian_plot")
def _render_cartesian_plot(data: dict[str, Any]) -> str:
    """Render a Cartesian coordinate system with optional functions.

    Expected data keys
    ------------------
    x_range : [min, max]
    y_range : [min, max]
    functions : list[dict] with keys ``expr`` (Python/pgfplots), ``label``, ``color``
    """
    x_range = data.get("x_range", [-5, 5])
    y_range = data.get("y_range", [-5, 5])
    functions = data.get("functions", [])

    xmin, xmax = float(x_range[0]), float(x_range[1])
    ymin, ymax = float(y_range[0]), float(y_range[1])

    funcs_tex = ""
    colors = ["blue", "red", "green!60!black", "orange", "purple"]
    for i, fn in enumerate(functions):
        color = fn.get("color", colors[i % len(colors)])
        expr = fn.get("expr", "x")
        label = fn.get("label", "")
        funcs_tex += (
            f"  \\addplot[{color}, thick, domain={xmin}:{xmax}, samples=100] "
            f"{{{{ {expr} }}}};\n"
        )
        if label:
            funcs_tex += f"  \\addlegendentry{{${label}$}}\n"

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[\n"
        "  axis lines=center,\n"
        f"  xmin={xmin}, xmax={xmax},\n"
        f"  ymin={ymin}, ymax={ymax},\n"
        "  xlabel={$x$}, ylabel={$y$},\n"
        "  grid=both, grid style={line width=0.2pt, draw=gray!30},\n"
        "  tick label style={font=\\small},\n"
        "]\n"
        + funcs_tex
        + "\\end{axis}\n"
        "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# scratch_blocks
# ---------------------------------------------------------------------------

@_register("scratch_blocks")
def _render_scratch_blocks(data: dict[str, Any]) -> str:
    """Render Scratch-style blocks as a simple TikZ description.

    Expected data keys
    ------------------
    blocks : list[dict] with keys ``type`` ("hat"|"stack"|"reporter") and ``text``
    """
    blocks: list[dict] = data.get("blocks", [])
    if not blocks:
        return "% empty scratch blocks"

    box_width = 5
    box_height = 0.7
    gap = 0.1
    y = len(blocks) * (box_height + gap)

    tex = "\\begin{tikzpicture}\n"
    for i, block in enumerate(blocks):
        btype = block.get("type", "stack")
        text = block.get("text", "")
        color = {"hat": "orange", "stack": "blue!50", "reporter": "green!50"}.get(btype, "gray!30")
        y_top = y - i * (box_height + gap)
        y_bottom = y_top - box_height
        y_mid = (y_top + y_bottom) / 2
        tex += (
            f"  \\fill[{color}] (0,{y_bottom:.3f}) rectangle ({box_width},{y_top:.3f});\n"
            f"  \\draw (0,{y_bottom:.3f}) rectangle ({box_width},{y_top:.3f});\n"
            f"  \\node[font=\\small] at ({box_width / 2},{y_mid:.3f}) {{{text}}};\n"
        )

    tex += "\\end{tikzpicture}"
    return tex


# ---------------------------------------------------------------------------
# polygon
# ---------------------------------------------------------------------------

@_register("polygon")
def _render_polygon(data: dict[str, Any]) -> str:
    """Render a labeled polygon.

    Expected data keys
    ------------------
    vertices : dict {name: [x, y]}
    labels : dict {name: display}, optional
    marks : list[str] — vertex names to mark with a dot, optional
    """
    vertices: dict[str, list[float]] = data.get("vertices", {})
    labels = data.get("labels", {})
    marks = set(data.get("marks", list(vertices.keys())))

    if not vertices:
        return "% empty polygon"

    vnames = list(vertices.keys())
    path = " -- ".join(f"({vertices[v][0]},{vertices[v][1]})" for v in vnames)

    nodes_tex = ""
    cx = sum(p[0] for p in vertices.values()) / len(vertices)
    cy = sum(p[1] for p in vertices.values()) / len(vertices)

    for vname, (x, y) in vertices.items():
        display = labels.get(vname, vname)
        dx = (x - cx) * 0.2
        dy = (y - cy) * 0.2
        nodes_tex += f"  \\node at ({x + dx:.3f},{y + dy:.3f}) {{${display}$}};\n"
        if vname in marks:
            nodes_tex += f"  \\fill ({x},{y}) circle (1.5pt);\n"

    return (
        "\\begin{tikzpicture}\n"
        f"  \\draw {path} -- cycle;\n"
        + nodes_tex
        + "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# bar_chart
# ---------------------------------------------------------------------------

@_register("bar_chart")
def _render_bar_chart(data: dict[str, Any]) -> str:
    """Render a bar chart using pgfplots.

    Expected data keys
    ------------------
    categories : list[str]
    values : list[number]
    xlabel : str, optional
    ylabel : str, optional
    title : str, optional
    """
    categories = data.get("categories", [])
    values = data.get("values", [])
    xlabel = data.get("xlabel", "")
    ylabel = data.get("ylabel", "")
    title = data.get("title", "")

    coords = " ".join(
        f"({cat},{val})" for cat, val in zip(categories, values)
    )

    title_line = f"  title={{{title}}},\n" if title else ""

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[\n"
        "  ybar,\n"
        "  bar width=0.5cm,\n"
        "  symbolic x coords={" + ",".join(str(c) for c in categories) + "},\n"
        "  xtick=data,\n"
        "  nodes near coords,\n"
        f"  xlabel={{{xlabel}}},\n"
        f"  ylabel={{{ylabel}}},\n"
        + title_line
        + "]\n"
        f"  \\addplot coordinates {{{coords}}};\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}"
    )


# ---------------------------------------------------------------------------
# pie_chart
# ---------------------------------------------------------------------------

@_register("pie_chart")
def _render_pie_chart(data: dict[str, Any]) -> str:
    """Render a pie chart using TikZ.

    Expected data keys
    ------------------
    categories : list[str]
    values : list[number]  (raw counts or percentages — will be normalised)
    """
    categories = data.get("categories", [])
    values = [float(v) for v in data.get("values", [])]

    if not values or not categories:
        return "% empty pie chart"

    total = sum(values)
    if total == 0:
        return "% pie chart: all values are zero"

    colors = [
        "blue!60", "red!60", "green!60", "orange!80", "purple!60",
        "cyan!60", "magenta!50", "yellow!70", "brown!60", "gray!50",
    ]

    tex = "\\begin{tikzpicture}\n"
    start_angle = 90.0
    radius = 2.5

    for i, (cat, val) in enumerate(zip(categories, values)):
        frac = val / total
        sweep = frac * 360
        end_angle = start_angle - sweep
        color = colors[i % len(colors)]

        # Mid-angle for label
        mid_angle = (start_angle + end_angle) / 2
        lx = (radius + 0.5) * math.cos(math.radians(mid_angle))
        ly = (radius + 0.5) * math.sin(math.radians(mid_angle))

        tex += (
            f"  \\fill[{color}] (0,0) -- ({radius}*cos({start_angle:.2f}),"
            f"{radius}*sin({start_angle:.2f})) arc "
            f"({start_angle:.2f}:{end_angle:.2f}:{radius}) -- cycle;\n"
            f"  \\draw (0,0) -- ({radius}*cos({start_angle:.2f}),"
            f"{radius}*sin({start_angle:.2f}));\n"
            f"  \\node[font=\\small] at ({lx:.2f},{ly:.2f}) {{{cat}}};\n"
        )
        start_angle = end_angle

    tex += "\\end{tikzpicture}"
    return tex


# ---------------------------------------------------------------------------
# empty_axes  (repère vide pour tracé de fonctions)
# ---------------------------------------------------------------------------

@_register("empty_axes")
def _render_empty_axes(data: dict[str, Any]) -> str:
    """Render an empty coordinate system (student draws the functions).

    Expected data keys
    ------------------
    x_min : number (default 0)
    x_max : number (default 10)
    y_min : number (default 0)
    y_max : number (default 20)
    """
    x_min = int(_num(data.get("x_min", 0)))
    x_max = int(_num(data.get("x_max", 10)))
    y_min = int(_num(data.get("y_min", 0)))
    y_max = int(_num(data.get("y_max", 20)))

    y_range = y_max - y_min
    # Choose a nice y tick step so there are roughly 8-12 ticks
    y_step = 1
    for step in [1, 2, 5, 10, 20, 25, 50, 100]:
        if y_range / step <= 12:
            y_step = step
            break

    # Optional functions to plot
    functions = data.get("functions", [])
    plot_colors = ["blue!70!black", "red!70!black", "green!60!black", "orange!80!black"]
    funcs_tex = ""
    legend_tex = ""
    for i, fn in enumerate(functions):
        color = fn.get("color", plot_colors[i % len(plot_colors)])
        expr = fn.get("expr", "x")
        label = fn.get("label", "")
        funcs_tex += (
            f"  \\addplot[{color}, thick, domain={x_min}:{x_max}, samples=50] "
            f"{{{{{expr}}}}};\n"
        )
        if label:
            legend_tex += f"  \\addlegendentry{{${label}$}}\n"

    legend_opt = "  legend pos=north west,\n" if legend_tex else ""

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[\n"
        "  axis lines=left,\n"
        "  axis line style={-stealth},\n"
        f"  xmin={x_min}, xmax={x_max + 0.5},\n"
        f"  ymin={y_min}, ymax={y_max + y_step},\n"
        "  xlabel={$x$}, ylabel={$y$},\n"
        "  xlabel style={at={(axis description cs:1,0)}, anchor=north west},\n"
        "  ylabel style={at={(axis description cs:0,1)}, anchor=south east},\n"
        "  grid=both,\n"
        "  grid style={line width=0.3pt, draw=gray!40},\n"
        f"  xtick={{{x_min},{x_min+1},...,{x_max}}},\n"
        f"  ytick={{{y_min},{y_min+y_step},...,{y_max}}},\n"
        "  minor tick num=0,\n"
        "  tick label style={font=\\small},\n"
        "  width=8cm, height=7cm,\n"
        + legend_opt
        + "]\n"
        + funcs_tex
        + legend_tex
        + "\\end{axis}\n"
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# regular_hexagon
# ---------------------------------------------------------------------------

@_register("regular_hexagon")
def _render_regular_hexagon(data: dict[str, Any]) -> str:
    """Render a regular hexagon decomposed into 6 equilateral triangles.

    Expected data keys
    ------------------
    cote : number or string — side length (used as label only)
    """
    cote_str = str(data.get("cote", "?")).strip()

    R = 2.5  # circumradius in TikZ cm (fixed visual size)

    # Flat-top hexagon: vertices at 0°, 60°, 120°, 180°, 240°, 300°
    verts = [
        (R * math.cos(math.radians(i * 60)),
         R * math.sin(math.radians(i * 60)))
        for i in range(6)
    ]

    def pt(p: tuple) -> str:
        return f"({p[0]:.4f},{p[1]:.4f})"

    # Outer hexagon
    hex_path = " -- ".join(pt(v) for v in verts)
    tex = (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        f"  \\draw[thick] {hex_path} -- cycle;\n"
    )

    # Radii from centre to vertices
    for v in verts:
        tex += f"  \\draw (0,0) -- {pt(v)};\n"

    # Centre dot and label
    tex += "  \\fill (0,0) circle (1.5pt);\n"
    tex += "  \\node[below right, font=\\small] at (0,0) {$O$};\n"

    # Height h of the equilateral triangle O–v0–v1:
    # foot of altitude from O to side v0v1 = midpoint of v0v1
    v0, v1 = verts[0], verts[1]
    foot = ((v0[0]+v1[0])/2, (v0[1]+v1[1])/2)
    h_len = math.hypot(foot[0], foot[1])   # = R*sqrt(3)/2

    # Dashed height line
    tex += f"  \\draw[dashed, thick] (0,0) -- {pt(foot)};\n"

    # Right-angle mark at foot
    h_dir = (foot[0]/h_len, foot[1]/h_len)
    s_dx, s_dy = v1[0]-v0[0], v1[1]-v0[1]
    s_len = math.hypot(s_dx, s_dy)
    s_dir = (s_dx/s_len, s_dy/s_len)
    sq = 0.13
    p1 = (foot[0] + sq*s_dir[0],               foot[1] + sq*s_dir[1])
    p2 = (foot[0] + sq*s_dir[0] - sq*h_dir[0], foot[1] + sq*s_dir[1] - sq*h_dir[1])
    p3 = (foot[0] - sq*h_dir[0],               foot[1] - sq*h_dir[1])
    tex += f"  \\draw {pt(foot)} -- {pt(p1)} -- {pt(p2)} -- {pt(p3)};\n"

    # "h" label: perpendicular to the dashed line, to the left
    mid_h = (foot[0]/2, foot[1]/2)
    perp = (-h_dir[1], h_dir[0])
    h_label = (mid_h[0] + perp[0]*0.3, mid_h[1] + perp[1]*0.3)
    tex += f"  \\node[font=\\small] at {pt(h_label)} {{$h$}};\n"

    # Side label on v0–v1 (upper-right edge), positioned outward from midpoint
    label_pos = (foot[0] + h_dir[0]*0.45, foot[1] + h_dir[1]*0.45)
    tex += (
        f"  \\node[font=\\small] at {pt(label_pos)} "
        f"{{\\small $\\mathbf{{{cote_str}}}$~cm}};\n"
    )

    tex += "\\end{tikzpicture}\n\\end{center}"
    return tex


# ---------------------------------------------------------------------------
# pythagore_figure
# ---------------------------------------------------------------------------

@_register("pythagore_figure")
def _render_pythagore_figure(data: dict[str, Any]) -> str:
    """Right triangle for Pythagorean theorem exercises.

    Expected data keys
    ------------------
    a   : number — vertical leg CA (known)
    b   : number — horizontal leg AB (known)
    hyp : number or string, optional — hypotenuse BC label.
          If omitted the hypotenuse is labelled ``?``.
    """
    a_val = _num(data.get("a", 3))
    b_val = _num(data.get("b", 4))

    a_label = f"{data.get('a', '?'):g}" if isinstance(data.get("a"), (int, float)) \
        else str(data.get("a", "?")).strip()
    b_label = f"{data.get('b', '?'):g}" if isinstance(data.get("b"), (int, float)) \
        else str(data.get("b", "?")).strip()

    raw_hyp = data.get("hyp", None)
    if raw_hyp is None:
        hyp_label = "?"
    else:
        h = _num(raw_hyp)
        hyp_label = f"{h:g}" if h != 0 else str(raw_hyp).strip()

    # Scale so the longer leg fits in 3.5 TikZ units
    max_leg = max(a_val, b_val, 0.001)
    s = 3.5 / max_leg

    # A = right-angle vertex at origin, B on x-axis, C on y-axis
    Bx, By = b_val * s, 0.0
    Cx, Cy = 0.0, a_val * s

    sq = 0.25   # right-angle square size

    # Hypotenuse midpoint + outward normal
    hx, hy = (Bx + Cx) / 2, (By + Cy) / 2
    hdx, hdy = Cx - Bx, Cy - By
    hlen = math.hypot(hdx, hdy)
    hnx, hny = hdy / hlen, -hdx / hlen   # rotate 90° CW
    if hnx * hx + hny * hy < 0:          # ensure outward
        hnx, hny = -hnx, -hny
    hlx, hly = hx + hnx * 0.5, hy + hny * 0.5

    hyp_suffix = "" if hyp_label == "?" else "~cm"

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        f"  \\draw (0,0) -- ({Bx:.3f},{By:.3f}) -- ({Cx:.3f},{Cy:.3f}) -- cycle;\n"
        # Right-angle mark at A
        f"  \\draw ({sq:.3f},0) -- ({sq:.3f},{sq:.3f}) -- (0,{sq:.3f});\n"
        # Vertex labels
        f"  \\node[below left] at (0,0) {{$A$}};\n"
        f"  \\node[below right] at ({Bx:.3f},{By:.3f}) {{$B$}};\n"
        f"  \\node[above left] at ({Cx:.3f},{Cy:.3f}) {{$C$}};\n"
        # Leg labels
        f"  \\node[below, font=\\small] at ({Bx/2:.3f},0) {{${b_label}$~cm}};\n"
        f"  \\node[left, font=\\small] at (0,{Cy/2:.3f}) {{${a_label}$~cm}};\n"
        # Hypotenuse label
        f"  \\node[font=\\small] at ({hlx:.3f},{hly:.3f}) {{${hyp_label}${hyp_suffix}}};\n"
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# repere_orthogonal
# ---------------------------------------------------------------------------

@_register("repere_orthogonal")
def _render_repere_orthogonal(data: dict[str, Any]) -> str:
    """Cartesian coordinate system with labeled points.

    Expected data keys
    ------------------
    xmin, xmax, ymin, ymax : number — axis ranges
    points : list[dict] — each dict has 'name', 'x', 'y'
                          e.g. [{'name': 'A', 'x': 2, 'y': 3}]
    grid : bool, optional — show grid lines (default True)
    """
    xmin = _num(data.get("xmin", -5))
    xmax = _num(data.get("xmax", 5))
    ymin = _num(data.get("ymin", -5))
    ymax = _num(data.get("ymax", 5))
    points = data.get("points", [])
    grid = data.get("grid", True)

    grid_str = "grid=major," if grid else ""

    points_tex = ""
    for pt in points:
        name = pt.get("name", "P")
        x = _num(pt.get("x", 0))
        y = _num(pt.get("y", 0))
        points_tex += f"  \\fill ({x},{y}) circle (2pt) node[above right] {{${name}$}};\n"

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        f"  \\draw[->] ({xmin-0.5},0) -- ({xmax+0.5},0) node[right] {{$x$}};\n"
        f"  \\draw[->] (0,{ymin-0.5}) -- (0,{ymax+0.5}) node[above] {{$y$}};\n"
        f"  \\draw[step=1,gray,very thin,{grid_str}opacity=0.3] ({xmin},{ymin}) grid ({xmax},{ymax});\n"
        + points_tex +
        "  \\node[below left] at (0,0) {$O$};\n"
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# patron_pave
# ---------------------------------------------------------------------------

@_register("patron_pave")
def _render_patron_pave(data: dict[str, Any]) -> str:
    """Unfolded net of a rectangular prism.

    Expected data keys
    ------------------
    L : number — length
    l : number — width
    h : number — height
    """
    L = _num(data.get("L", 4))
    l = _num(data.get("l", 3))
    h = _num(data.get("h", 2))

    # Scale to fit
    s = 0.8

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}[scale=" + f"{s}]\n"
        # Bottom face
        f"  \\draw (0,0) rectangle ({L},{l});\n"
        # Front face (below bottom)
        f"  \\draw (0,0) -- (0,{-h}) -- ({L},{-h}) -- ({L},0);\n"
        # Back face (above bottom)
        f"  \\draw (0,{l}) -- (0,{l+h}) -- ({L},{l+h}) -- ({L},{l});\n"
        # Left face (left of bottom)
        f"  \\draw (0,0) -- ({-l},0) -- ({-l},{l}) -- (0,{l});\n"
        # Right face (right of bottom)
        f"  \\draw ({L},0) -- ({L+l},0) -- ({L+l},{l}) -- ({L},{l});\n"
        # Labels (optional dimensions)
        f"  \\node[below, font=\\small] at ({L/2},{-h-0.2}) {{L = {L:g}}};\n"
        f"  \\node[right, font=\\small] at ({L+l+0.2},{l/2}) {{l = {l:g}}};\n"
        f"  \\node[left, font=\\small] at ({-l-0.2},{l/2}) {{h = {h:g}}};\n"
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# paralleles_secante
# ---------------------------------------------------------------------------

@_register("paralleles_secante")
def _render_paralleles_secante(data: dict[str, Any]) -> str:
    """Two parallel lines cut by a transversal showing alternate interior angles.

    Expected data keys
    ------------------
    angle1 : number — angle in degrees (e.g. 65)
    show_angle2 : bool, optional — show the alternate interior angle
    """
    angle1 = _num(data.get("angle1", 65))
    show_angle2 = data.get("show_angle2", False)

    angle2_tex = ""
    if show_angle2:
        angle2_tex = (
            f"  \\draw (3,1.5) arc[start angle=0, end angle={angle1}, radius=0.4];\n"
            f"  \\node[right, font=\\small] at (3.5,1.5) {{${angle1:g}^\\circ$}};\n"
        )

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        # Two parallel horizontal lines
        "  \\draw[thick] (0,0) -- (6,0) node[right] {$d_1$};\n"
        "  \\draw[thick] (0,3) -- (6,3) node[right] {$d_2$};\n"
        # Transversal (sécante)
        "  \\draw[thick] (1,-0.5) -- (5,3.5) node[above right] {$\\Delta$};\n"
        # Angle mark at lower intersection
        f"  \\draw (2,0) arc[start angle=0, end angle={angle1}, radius=0.4];\n"
        f"  \\node[right, font=\\small] at (2.5,0.1) {{${angle1:g}^\\circ$}};\n"
        + angle2_tex +
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# symetrie_centrale_point
# ---------------------------------------------------------------------------

@_register("symetrie_centrale_point")
def _render_symetrie_centrale_point(data: dict[str, Any]) -> str:
    """Central symmetry of a point.

    Expected data keys
    ------------------
    center : dict with 'x', 'y' — center of symmetry O
    point : dict with 'name', 'x', 'y' — point M
    show_image : bool, optional — show the symmetric point M'
    """
    center = data.get("center", {"x": 0, "y": 0})
    cx = _num(center.get("x", 0))
    cy = _num(center.get("y", 0))

    point = data.get("point", {"name": "M", "x": 2, "y": 1})
    pname = point.get("name", "M")
    px = _num(point.get("x", 2))
    py = _num(point.get("y", 1))

    show_image = data.get("show_image", False)

    # Symmetric point M'
    sx = 2 * cx - px
    sy = 2 * cy - py

    image_tex = ""
    if show_image:
        image_tex = (
            f"  \\fill ({sx},{sy}) circle (2pt) node[below left] {{${pname}'$}};\n"
            f"  \\draw[dashed] ({px},{py}) -- ({sx},{sy});\n"
        )

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        # Axes
        "  \\draw[->] (-4,0) -- (4,0);\n"
        "  \\draw[->] (0,-3) -- (0,3);\n"
        # Center O
        f"  \\fill[red] ({cx},{cy}) circle (3pt) node[below right] {{$O$}};\n"
        # Point M
        f"  \\fill ({px},{py}) circle (2pt) node[above right] {{${pname}$}};\n"
        + image_tex +
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# symetrie_centrale_figure
# ---------------------------------------------------------------------------

@_register("symetrie_centrale_figure")
def _render_symetrie_centrale_figure(data: dict[str, Any]) -> str:
    """Central symmetry of a simple triangle.

    Expected data keys
    ------------------
    center : dict with 'x', 'y' — center of symmetry O
    vertices : list of dicts [{'name': 'A', 'x': ..., 'y': ...}, ...]
    show_image : bool, optional — show the symmetric figure
    """
    center = data.get("center", {"x": 0, "y": 0})
    cx = _num(center.get("x", 0))
    cy = _num(center.get("y", 0))

    vertices = data.get("vertices", [])
    show_image = data.get("show_image", False)

    # Draw original figure
    original_tex = "  \\draw[thick] "
    for i, v in enumerate(vertices):
        x = _num(v.get("x", 0))
        y = _num(v.get("y", 0))
        original_tex += f"({x},{y}) -- "
    original_tex += "cycle;\n"

    # Vertex labels
    for v in vertices:
        name = v.get("name", "")
        x = _num(v.get("x", 0))
        y = _num(v.get("y", 0))
        original_tex += f"  \\fill ({x},{y}) circle (1.5pt) node[above] {{${name}$}};\n"

    image_tex = ""
    if show_image:
        image_tex = "  \\draw[thick,dashed] "
        for i, v in enumerate(vertices):
            x = _num(v.get("x", 0))
            y = _num(v.get("y", 0))
            sx = 2 * cx - x
            sy = 2 * cy - y
            image_tex += f"({sx},{sy}) -- "
        image_tex += "cycle;\n"

        # Symmetric vertex labels
        for v in vertices:
            name = v.get("name", "")
            x = _num(v.get("x", 0))
            y = _num(v.get("y", 0))
            sx = 2 * cx - x
            sy = 2 * cy - y
            image_tex += f"  \\fill ({sx},{sy}) circle (1.5pt) node[below] {{${name}'$}};\n"

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        # Axes
        "  \\draw[->] (-5,0) -- (5,0);\n"
        "  \\draw[->] (0,-4) -- (0,4);\n"
        # Center O
        f"  \\fill[red] ({cx},{cy}) circle (3pt) node[below right] {{$O$}};\n"
        + original_tex
        + image_tex +
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )


# ---------------------------------------------------------------------------
# frise
# ---------------------------------------------------------------------------

@_register("frise")
def _render_frise(data: dict[str, Any]) -> str:
    """Frieze pattern with symmetries.

    Expected data keys
    ------------------
    pattern : str — 'triangle', 'arrow', or 'zigzag'
    repetitions : int — number of pattern repetitions (default 4)
    """
    pattern = data.get("pattern", "triangle")
    reps = int(_num(data.get("repetitions", 4)))

    pattern_tex = ""
    if pattern == "triangle":
        for i in range(reps):
            x = i * 2
            pattern_tex += f"  \\draw ({x},0) -- ({x+1},1) -- ({x+2},0);\n"
    elif pattern == "arrow":
        for i in range(reps):
            x = i * 2
            pattern_tex += f"  \\draw[->] ({x},0.5) -- ({x+1.5},0.5);\n"
    else:  # zigzag
        for i in range(reps):
            x = i * 2
            pattern_tex += f"  \\draw ({x},0) -- ({x+1},1) -- ({x+2},0);\n"

    return (
        "\\begin{center}\n"
        "\\begin{tikzpicture}\n"
        + pattern_tex +
        "\\end{tikzpicture}\n"
        "\\end{center}"
    )

