#!/usr/bin/env python3
import argparse, os, csv
import matplotlib.pyplot as plt
from msumap import MSUMap

def _parse_levels(s: str):
    return {int(x) for x in s.split(",")} if s else None

def _parse_figsize(s: str):
    # "14x10" -> (14, 10)
    if not s:
        return (14.0, 10.0)
    w, h = s.lower().split("x")
    return (float(w), float(h))

def main():
    p = argparse.ArgumentParser(description="Generate course-map images")
    p.add_argument("--registrar", required=True, help="Registrar CSV")
    p.add_argument("--majors_xlsx", help="Majors Excel (optional filter)")
    p.add_argument("--out", default="out", help="Output folder for PNGs")
    p.add_argument("--major", help="Only build one major (exact SUBJECT code)")
    p.add_argument("--dpi", type=int, default=200)

    # graph appearance / filtering
    p.add_argument("--layout", default="dot", choices=["dot", "kamada", "spring", "shell"])
    p.add_argument("--levels", help="Comma list of levels, e.g. 100,200,300,400")
    p.add_argument("--ego", help='Center course code, e.g. "CMSE 201"')
    p.add_argument("--radius", type=int, default=2)
    p.add_argument("--hide-isolated", action="store_true")
    p.add_argument("--same-subject", help='Only nodes with this prefix, e.g. "CMSE"')
    p.add_argument("--figsize", default="14x10", help='e.g. "14x10"')
    p.add_argument("--node-size", type=int, default=900)
    p.add_argument("--font-size", type=int, default=7)
    p.add_argument("--edge-alpha", type=float, default=0.5)

    # cycle checking
    p.add_argument("--check-cycles", action="store_true", help="Detect cycles per major")
    p.add_argument("--cycles-csv", help="Optional CSV to write cycle details")
    args = p.parse_args()

    os.makedirs(args.out, exist_ok=True)

    m = MSUMap()
    m.import_data(args.registrar, args.majors_xlsx)

    majors = [args.major] if args.major else m.get_all_majors()
    print(f"Generating graphs for {len(majors)} major(s)…")

    writer = None
    if args.check_cycles and args.cycles_csv:
        os.makedirs(os.path.dirname(args.cycles_csv) or ".", exist_ok=True)
        f = open(args.cycles_csv, "w", newline="")
        writer = csv.writer(f)
        writer.writerow(["major", "cycle_index", "cycle_nodes"])

    total_cycles = 0
    for major in majors:
        fig = m.generate_graph(
            major,
            layout=args.layout,
            levels=_parse_levels(args.levels) if args.levels else None,
            ego=args.ego,
            radius=args.radius,
            hide_isolated=args.hide_isolated,
            same_subject=args.same_subject,
            figsize=_parse_figsize(args.figsize),
            node_size=args.node_size,
            font_size=args.font_size,
            edge_alpha=args.edge_alpha,
        )
        # after saving
        fig.savefig(os.path.join(args.out, f"{major}.png"), dpi=args.dpi)
        plt.close(fig)  # <-- close instead of fig.clf()


        if args.check_cycles:
            cycles = m.get_major(major).detect_cycle()
            if cycles:
                total_cycles += len(cycles)
                print(f"[CYCLES] {major}: {len(cycles)} cycle(s)")
                for i, cyc in enumerate(cycles, 1):
                    print(f"  - {i}: {' -> '.join(cyc + [cyc[0]])}")
                    if writer:
                        writer.writerow([major, i, " | ".join(cyc)])
            else:
                print(f"[OK] {major}: no cycles")

    if args.check_cycles:
        print(f"\nCycle check complete. Total cycles found: {total_cycles}")
        if writer:
            f.close()
            print(f"Details written to: {args.cycles_csv}")
    print("Done.")

if __name__ == "__main__":
    main()
