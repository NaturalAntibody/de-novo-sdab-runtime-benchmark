"""End-of-job consistency check for a benchmark run (docs/protocol.md §5).

Compares the events log (what the analysis counts) with the tool's own outputs and the stage timings, and reports
anything that does not add up. Writes logs/<run_id>/check.txt and prints one summary line ("check=ok" or
"check=FAIL ...") for meta.txt. Exit code 0 = ok or warnings only, 3 = at least one failure.

Usage: check_run.py <mber|rfab|bg> <bench_dir> <out_dir>

Checks
  all    timing.tsv exists and every stage exited 0 (mBER: 0 or 124 = budget stop); events.tsv has >= 1 unit;
         event times increase and lie between job start and the check; accepted <= generated in every unit
  mber   accepted in events.tsv == rows of <out>/accepted.csv == PDBs in <out>/Accepted (complex models);
         finished trajectories (design_summary.yaml) == units in events.tsv
  rfab   one event per chunk dir with per_design.tsv; generated == NB*NS per chunk (warning);
         accepted in events.tsv == pass in the merged per_design.tsv
  bg     one event per chunk dir; generated == num_designs per chunk (warning); accepted in events.tsv ==
         pass_filters True summed over the chunks' all_designs_metrics.csv
"""
import csv
import re
import sys
import time
from pathlib import Path


def read_tsv(p):
    return list(csv.DictReader(open(p), delimiter="\t")) if Path(p).exists() else None


def meta_value(meta, key):
    m = re.search(rf"\b{key}=(\S+)", meta)
    return m.group(1) if m else None


def main(tool, bench_dir, out_dir):
    bench, out = Path(bench_dir), Path(out_dir)
    fails, warns, info = [], [], []
    meta = (bench / "meta.txt").read_text() if (bench / "meta.txt").exists() else ""

    # --- common -------------------------------------------------------------------------------------------------
    timing = read_tsv(bench / "timing.tsv")
    if not timing:
        fails.append("timing.tsv missing or empty")
    else:
        ok_rc = {"0", "124"} if tool == "mber" else {"0"}
        bad = [f"{r['stage']}:rc={r['exit_code']}" for r in timing if r["exit_code"] not in ok_rc]
        if bad:
            fails.append("stages failed: " + ",".join(bad))
        t0 = float(timing[0]["start_epoch"])

    ev = read_tsv(bench / "events.tsv")
    if not ev:
        fails.append("events.tsv missing or has no units")
        ev = []
    ev_acc = sum(int(r["accepted"]) for r in ev)
    ev_gen = sum(int(r["generated"]) for r in ev)
    info.append(f"units={len(ev)} generated={ev_gen} accepted={ev_acc}")
    ts = [float(r["t_epoch"]) for r in ev]
    if any(b < a for a, b in zip(ts, ts[1:])):
        fails.append("event times not increasing")
    if timing and ts and (ts[0] < t0 - 1 or ts[-1] > time.time() + 1):
        fails.append("event times outside the job window")
    over = [r["unit"] for r in ev if int(r["accepted"]) > int(r["generated"])]
    if over:
        fails.append("accepted > generated in " + ",".join(over))

    # --- per tool -----------------------------------------------------------------------------------------------
    if tool == "mber":
        f = out / "accepted.csv"
        n_csv = sum(1 for _ in csv.DictReader(open(f))) if f.exists() else 0
        n_pdb = len([p for p in (out / "Accepted").rglob("*.pdb") if "relaxed" not in p.name.lower()]) \
            if (out / "Accepted").exists() else 0
        n_done = len(list((out / "runs").glob("*/design_summary.yaml"))) if (out / "runs").exists() else 0
        info.append(f"accepted.csv={n_csv} Accepted_pdbs={n_pdb} finished_trajectories={n_done}")
        if n_csv != ev_acc:
            fails.append(f"accepted: events.tsv {ev_acc} != accepted.csv {n_csv}")
        if n_pdb and n_pdb != n_csv:
            warns.append(f"Accepted/ has {n_pdb} complex PDBs vs {n_csv} accepted.csv rows")
        if n_done != len(ev):
            fails.append(f"finished trajectories {n_done} != events units {len(ev)}")

    elif tool == "rfab":
        layout = meta_value(meta, "layout") or "x"
        nb, ns = (int(x) for x in layout.split("x")) if re.fullmatch(r"\d+x\d+", layout) else (0, 0)
        chunks = sorted(p.parent.name for p in out.glob("c*/per_design.tsv")) or \
            (["c000"] if (out / "per_design.tsv").exists() else [])
        if len(chunks) != len(ev):
            fails.append(f"chunk dirs with per_design.tsv {len(chunks)} != events units {len(ev)}")
        short = [r["unit"] for r in ev if nb and int(r["generated"]) != nb * ns]
        if short:
            warns.append(f"generated != {nb}x{ns} in " + ",".join(short))
        pd_rows = read_tsv(bench / "per_design.tsv")
        if pd_rows is not None:
            n_pass = sum(int(r["pass"]) for r in pd_rows)
            info.append(f"per_design.tsv rows={len(pd_rows)} pass={n_pass}")
            if n_pass != ev_acc:
                fails.append(f"accepted: events.tsv {ev_acc} != per_design.tsv pass {n_pass}")
            if len(pd_rows) != ev_gen:
                fails.append(f"generated: events.tsv {ev_gen} != per_design.tsv rows {len(pd_rows)}")
        else:
            fails.append("per_design.tsv missing in bench dir")

    elif tool == "bg":
        n = int(meta_value(meta, "num_designs") or 0)
        dirs = sorted(out.glob("c[0-9][0-9][0-9]")) or [out]
        n_pass, n_rows, missing = 0, 0, []
        for d in dirs:
            f = d / "final_ranked_designs" / "all_designs_metrics.csv"
            if not f.exists():
                missing.append(d.name)
                continue
            rows = list(csv.DictReader(open(f)))
            n_rows += len(rows)
            n_pass += sum(r.get("pass_filters") == "True" for r in rows)
        info.append(f"chunk_dirs={len(dirs)} metrics_rows={n_rows} pass_filters={n_pass}")
        if missing:
            fails.append("chunks without all_designs_metrics.csv: " + ",".join(missing))
        if len(dirs) != len(ev):
            fails.append(f"chunk dirs {len(dirs)} != events units {len(ev)}")
        if n_pass != ev_acc:
            fails.append(f"accepted: events.tsv {ev_acc} != pass_filters {n_pass}")
        short = [r["unit"] for r in ev if n and int(r["generated"]) != n]
        if short:
            warns.append(f"generated != {n} in " + ",".join(short))
    else:
        raise SystemExit(f"unknown tool {tool}")

    status = "FAIL" if fails else ("ok_with_warnings" if warns else "ok")
    lines = [f"check={status}"] + [f"info: {x}" for x in info] + [f"WARN: {x}" for x in warns] + \
            [f"FAIL: {x}" for x in fails]
    (bench / "check.txt").write_text("\n".join(lines) + "\n")
    summary = f"check={status} " + " ".join(info) + "".join(f" | FAIL: {x}" for x in fails) + \
              "".join(f" | WARN: {x}" for x in warns)
    print(summary)
    return 3 if fails else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
