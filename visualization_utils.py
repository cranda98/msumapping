# visualization_utils.py
from __future__ import annotations
from typing import Iterable, Optional, Tuple, Union
import re, json                      # <-- add json
import networkx as nx

try:
    from pyvis.network import Network
except Exception as e:
    raise RuntimeError(
        "PyVis is not installed. Run: pip install pyvis\n"
        f"Underlying import error: {e}"
    )

# ---- helpers ---------------------------------------------------------------

def _filter_graph(
    G: nx.DiGraph,
    same_subject: Optional[str] = None,
    levels: Optional[Iterable[int]] = None,
    ego: Optional[str] = None,
    radius: int = 2,
    hide_isolated: bool = True,
) -> nx.DiGraph:
    """Return a filtered copy of G using the same semantics as CourseMap.show()."""
    H = G.copy()

    # subject filter (e.g., keep only "CMSE XXX")
    if same_subject:
        keep = {n for n in H.nodes if str(n).split()[0] == same_subject}
        H = H.subgraph(keep).copy()

    # level filter (keep only 100/200/etc buckets)
    if levels:
        L = set(int(x) for x in levels)
        def level_of(n: str) -> Optional[int]:
            m = re.search(r"\b(\d{3})\b", str(n))
            return (int(m.group(1)) // 100) * 100 if m else None
        keep = [n for n in H.nodes if level_of(n) in L]
        H = H.subgraph(keep).copy()

    # ego filter
    if ego:
        if ego not in H:
            raise ValueError(f"{ego} not in graph")
        nodes = nx.ego_graph(H, ego, radius=radius, undirected=False).nodes
        H = H.subgraph(nodes).copy()

    if hide_isolated:
        H.remove_nodes_from(list(nx.isolates(H)))

    return H


def _apply_hierarchical_options(net, left_to_right: bool = True) -> None:
    """Nice defaults: hierarchical layout + gentle physics for readability."""
    options = {
        "layout": {
            "hierarchical": {
                "enabled": True,
                "direction": "LR" if left_to_right else "UD",
                "sortMethod": "directed",
                "nodeSpacing": 120,
                "treeSpacing": 180,
                "levelSeparation": 160,
            }
        },
        "physics": {"enabled": False},
        "edges": {
            "arrows": {"to": {"enabled": True}},
            "smooth": {"enabled": True, "type": "cubicBezier"},
        },
        "nodes": {"shape": "box", "margin": 8, "font": {"size": 12}},
        "interaction": {"hover": True, "tooltipDelay": 100},
    }
    net.set_options(json.dumps(options))



def _styled_label(n: str) -> str:
    """Shorten very long labels by inserting a break after the space."""
    s = str(n)
    return s if len(s) <= 10 else s.replace(" ", "<br>", 1)


# ---- public API ------------------------------------------------------------

def to_pyvis_network(
    graph_or_coursemap: Union[nx.DiGraph, object],
    *,
    same_subject: Optional[str] = None,
    levels: Optional[Iterable[int]] = None,
    ego: Optional[str] = None,
    radius: int = 2,
    hide_isolated: bool = True,
    left_to_right: bool = True,
    height: str = "800px",
    width: str = "100%",
    bgcolor: str = "#ffffff",
) -> Network:
    """
    Build a PyVis Network from either:
      - a NetworkX DiGraph, or
      - your CourseMap instance (has a protected _to_nx() method).

    Returns a configured pyvis.Network ready to .show("file.html") or .write_html(...).
    """
    # Accept CourseMap or DiGraph
    if isinstance(graph_or_coursemap, nx.DiGraph):
        G = graph_or_coursemap
    else:
        # duck-typing: CourseMap has _to_nx()
        if not hasattr(graph_or_coursemap, "_to_nx"):
            raise TypeError("Expected a networkx.DiGraph or CourseMap with _to_nx().")
        G = graph_or_coursemap._to_nx()

    # Filter for readability (mirrors CourseMap.show options)
    H = _filter_graph(
        G,
        same_subject=same_subject,
        levels=levels,
        ego=ego,
        radius=radius,
        hide_isolated=hide_isolated,
    )

    # Build PyVis graph
    net = Network(height=height, width=width, directed=True, bgcolor=bgcolor, notebook=False)
    _apply_hierarchical_options(net, left_to_right=left_to_right)

    # Add nodes
    for n in H.nodes():
        net.add_node(
            n,
            label=_styled_label(n),
            title=str(n),           # tooltip
            shape="box",
        )

    # Add edges; if you later store edge kinds (e.g., "coreq") in attributes,
    # you can style them here via attrs = H[u][v]
    for u, v in H.edges():
        net.add_edge(u, v)

    return net


def export_major_to_html(
    msu_map,               # MSUMap instance
    major_name: str,       # subject code, e.g., "CMSE"
    out_html: str,         # path like "out/CMSE.html"
    *,
    same_subject: Optional[str] = None,
    levels: Optional[Iterable[int]] = None,
    ego: Optional[str] = None,
    radius: int = 2,
    hide_isolated: bool = True,
    left_to_right: bool = True,
    height: str = "800px",
    width: str = "100%",
    bgcolor: str = "#ffffff",
) -> None:
    """
    Convenience: pull a major from MSUMap and export to an interactive HTML graph.
    """
    cm = msu_map.get_major(major_name)
    net = to_pyvis_network(
        cm,
        same_subject=same_subject,
        levels=levels,
        ego=ego,
        radius=radius,
        hide_isolated=hide_isolated,
        left_to_right=left_to_right,
        height=height,
        width=width,
        bgcolor=bgcolor,
    )
    # Use write_html so we don't try to open a browser automatically.
    net.write_html(out_html, open_browser=False)
