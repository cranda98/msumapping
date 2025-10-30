from __future__ import annotations
from typing import Dict, List, Iterable, Set, Tuple, Optional
import re
import networkx as nx
import matplotlib.pyplot as plt

class CourseMap:
    """
    Directed prereq graph for a subject/major.
    Edge u -> v means “u is a prereq for v”.
    """

    def __init__(self, major_name: str):
        self.major = major_name
        self.adj_list: Dict[str, List[str]] = {}   # prereq -> [dependents]
        self.courses: Set[str] = set()

    # ---------- core API ----------
    def load(self, rows: Iterable[Tuple[str, str]]) -> None:
        """
        rows: iterable of (course_code, prereq_expr)
        prereq_expr examples: "CEM 141 AND (MTH 103 OR MTH 116)" or "" (none)
        """
        for course, expr in rows:
            course = str(course).strip()
            self.courses.add(course)
            for prereq in self._extract_prereq_tokens(expr):
                self._add_edge(prereq, course)

        # ensure every course appears as a key
        for c in self.courses:
            self.adj_list.setdefault(c, [])

    def show(
        self,
        layout: str = "dot",
        levels: Optional[Iterable[int]] = None,
        ego: Optional[str] = None,
        radius: int = 2,
        hide_isolated: bool = True,
        same_subject: Optional[str] = None,
        figsize: Tuple[float, float] = (14, 10),
        node_size: int = 900,
        font_size: int = 7,
        edge_alpha: float = 0.5,
    ):
        """
        layout: 'dot' (graphviz), 'kamada', 'spring', or 'shell'
        levels: e.g. {100,200,300,400} to keep only those course levels
        ego: center course code for an ego graph; 'radius' is hop distance
        same_subject: e.g. 'CMSE' to keep only that subject prefix
        """
        G = self._to_nx()

        # optional subject filter
        if same_subject:
            keep = {n for n in G.nodes if str(n).split()[0] == same_subject}
            G = G.subgraph(keep).copy()

        # optional level filter
        if levels:
            L = set(levels)
            def level_of(n: str) -> Optional[int]:
                m = re.search(r"\b(\d{3})\b", str(n))
                return (int(m.group(1)) // 100) * 100 if m else None
            keep = [n for n in G.nodes if level_of(n) in L]
            G = G.subgraph(keep).copy()

        # optional ego view
        if ego:
            if ego not in G:
                raise ValueError(f"{ego} not in graph")
            nodes = nx.ego_graph(G, ego, radius=radius).nodes
            G = G.subgraph(nodes).copy()

        if hide_isolated:
            G.remove_nodes_from(list(nx.isolates(G)))

        # ---- Layouts ----
        pos = None
        if layout == "dot":
            try:
                from networkx.drawing.nx_agraph import graphviz_layout
                pos = graphviz_layout(G, prog="dot")
            except Exception as e:
                # graceful fallback if graphviz/pygraphviz not installed
                # print(f"[WARN] Graphviz not available ({e}); falling back to shell layout.")
                layout = "shell"

        if pos is None:
            if layout == "kamada":
                pos = nx.kamada_kawai_layout(G)
            elif layout == "shell":
                # rings by course level for a pseudo-hierarchy
                buckets: Dict[int, List[str]] = {}
                for n in G.nodes:
                    m = re.search(r"\b(\d{3})\b", str(n))
                    lvl = int(m.group(1)) // 100 if m else 0
                    buckets.setdefault(lvl, []).append(n)
                shells = [buckets[k] for k in sorted(buckets)]
                pos = nx.shell_layout(G, shells)
            else:
                pos = nx.spring_layout(G, seed=7)

        # draw
        plt.figure(figsize=figsize)
        nx.draw_networkx_edges(G, pos, alpha=edge_alpha, width=0.7, arrows=True, arrowsize=8)
        nx.draw_networkx_nodes(G, pos, node_size=node_size)
        labels = {n: (str(n).replace(" ", "\n") if len(str(n)) > 9 else str(n)) for n in G.nodes}
        nx.draw_networkx_labels(G, pos, labels=labels, font_size=font_size)
        plt.axis("off")
        plt.title(f"{self.major} Course Map ({layout})")
        return plt.gcf()

    def detect_cycle(self) -> List[List[str]]:
        """Return list of cycles (node lists). Empty if DAG."""
        G = self._to_nx()
        return [cycle for cycle in nx.simple_cycles(G)]

    # ---------- convenience ----------
    def to_adjacency_matrix(self):
        """Return (index_map, matrix) where matrix[i][j]=1 if i -> j."""
        idx = {c: i for i, c in enumerate(sorted(self.courses))}
        n = len(idx)
        mat = [[0] * n for _ in range(n)]
        for u, nbrs in self.adj_list.items():
            for v in nbrs:
                mat[idx[u]][idx[v]] = 1
        return idx, mat

    # ---------- internals ----------
    def _add_edge(self, u: str, v: str):
    # skip self loops
        if u == v:
                return
        self.courses.update([u, v])
        self.adj_list.setdefault(u, [])
        self.adj_list.setdefault(v, [])
        if v not in self.adj_list[u]:
            self.adj_list[u].append(v)


    def _to_nx(self) -> nx.DiGraph:
        G = nx.DiGraph()
        G.add_nodes_from(self.courses)
        for u, nbrs in self.adj_list.items():
            for v in nbrs:
                G.add_edge(u, v)
        return G

    def _extract_prereq_tokens(self, expr: str) -> List[str]:
        """
        Extract tokens that look like course codes (e.g., 'CEM 141', 'PHY 232C').
        """
        if not expr:
            return []
        rx = re.compile(r"\b[A-Z]{2,4}\s*\d{3}[A-Z]?\b")
        return [t.replace("  ", " ").strip() for t in rx.findall(str(expr).upper())]
