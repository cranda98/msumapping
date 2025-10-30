from __future__ import annotations
from typing import Dict, List, Optional
import pandas as pd
from coursemap import CourseMap

class MSUMap:
    """
    Manager for all majors. Builds and returns CourseMap objects.
    Groups by SUBJECT (dept code) and uses REQUISITE_TYPE=='PRE' for edges.
    """
    def __init__(self):
        self._by_major: Dict[str, CourseMap] = {}

    @staticmethod
    def read_csv(path: str) -> pd.DataFrame:
        """Read CSV trying common encodings + flexible delimiter sniffing."""
        last_err: Optional[Exception] = None
        for enc in ("utf-8", "utf-8-sig", "latin1", "cp1252"):
            try:
                return pd.read_csv(
                    path,
                    sep=None,            # sniff delimiter
                    engine="python",     # required when sep=None
                    encoding=enc,
                    encoding_errors="replace",
                )
            except Exception as e:
                last_err = e
        assert last_err is not None
        raise last_err

    def import_data(self, registrar_csv: str, majors_xlsx: Optional[str] = None):
        """
        Build CourseMaps from the registrar CSV, optionally filtering to CNS subjects
        inferred from the 'Course' column in the CNS Excel file.
        """
        reg = self.read_csv(registrar_csv)

        # --- find key columns (prefer known names, fall back heuristics) ---
        def find(cols, prefer: str, alt_pred):
            if prefer in cols:
                return prefer
            for c in cols:
                if alt_pred(c):
                    return c
            return None

        cols = list(reg.columns)

        subj_col  = find(cols, "SUBJECT",        lambda c: c.lower().startswith("subject"))
        num_col   = find(cols, "CRSE_CODE",      lambda c: "code" in c.lower() or "number" in c.lower())
        reqtype   = find(cols, "REQUISITE_TYPE", lambda c: "requisite_type" in c.lower() or "reqtype" in c.lower())
        rqdet_col = find(cols, "RQDET_CRSE",     lambda c: "rqdet" in c.lower() or "prereq" in c.lower())
        descr_col = find(cols, "DESCR254A",      lambda c: c.lower().startswith("descr"))

        if not subj_col or not num_col:
            raise ValueError(
                "Could not identify SUBJECT/CRSE_CODE columns. "
                f"Available columns: {cols[:20]}"
            )

        # Canonical course code: e.g., 'ACC 201'
        reg["__course"] = (
            reg[subj_col].astype(str).str.strip() + " " + reg[num_col].astype(str).str.strip()
        )

        # --- optional: filter registrar to CNS subjects from Excel 'Course' prefixes ---
        if majors_xlsx:
            mx = pd.read_excel(majors_xlsx)
            course_hdr = "Course" if "Course" in mx.columns else mx.columns[0]
            prefixes = (
                mx[course_hdr].dropna().astype(str)
                  .str.extract(r"^([A-Z]{2,4})")[0]
                  .dropna().unique().tolist()
            )
            if prefixes:
                reg = reg[reg[subj_col].astype(str).isin(prefixes)]

        # --- collapse registrar rows to one record per course with a prereq blob ---
        def combine_prereqs(g: pd.DataFrame) -> pd.Series:
            tokens = []
            if reqtype in g.columns and rqdet_col in g.columns:
                tokens = (
                    g.loc[g[reqtype] == "PRE", rqdet_col]
                     .dropna().astype(str).str.strip().tolist()
                )
            text = ""
            if descr_col in g.columns:
                text = " ; ".join(g[descr_col].dropna().astype(str).unique())[:2000]
            blob = " ; ".join(tokens)
            if text and text not in blob:
                blob = (blob + " ; " + text).strip(" ;")
            return pd.Series({"__prereqs": blob})

        group_keys = ["__course", subj_col]
        try:
            # pandas ≥ 2.2 supports include_groups
            agg = (
                reg.groupby(group_keys, as_index=False)
                   .apply(combine_prereqs, include_groups=False)
                   .reset_index(drop=True)
            )
        except TypeError:
            # older pandas fallback
            agg = (
                reg.groupby(group_keys, as_index=False)
                   .apply(combine_prereqs)
                   .reset_index(drop=True)
            )

        # --- build a CourseMap per SUBJECT (dept code) ---
        self._by_major.clear()
        for subject, g in agg.groupby(subj_col):
            rows = list(zip(g["__course"].astype(str), g["__prereqs"].fillna("")))
            cm = CourseMap(str(subject))
            cm.load(rows)
            self._by_major[str(subject)] = cm

    def get_all_majors(self) -> List[str]:
        return sorted(self._by_major.keys())

    def get_major(self, name: str) -> CourseMap:
        if name not in self._by_major:
            raise KeyError(f"Major '{name}' not found. Available sample: {self.get_all_majors()[:10]}")
        return self._by_major[name]

    def generate_graph(self, major_name: str, **kwargs):
        """Pass plotting kwargs through to CourseMap.show()."""
        return self.get_major(major_name).show(**kwargs)
