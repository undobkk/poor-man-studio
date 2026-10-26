#!/usr/bin/env python3
"""Generate many panels across several accounts at once.

Web-UI image generation is metered per account and each frame takes ~40-90s, so
a long batch on one account is mostly waiting. This splits the work across the
ChatGPT tabs you pass and runs one worker per tab in parallel — two accounts
roughly halves the wall clock.

Panels are dealt out **alternately**, not in contiguous blocks: if one account
caps out mid-run the holes are then spread across the board instead of leaving
one whole scene blank, and a board with scattered holes is still reviewable.

Usage:
    python3 gen_batch.py prompts.json ART_DIR --tabs ID_A,ID_B \\
        [--only 24,40,41] [--ref approved.png] [--ref other.png]

Each worker keeps its own account's failover list, so a capped or hung tab
still rolls onto the next one rather than killing the batch.
"""
import argparse
import json
import os
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))


def worker(tab_order, ids, prompts, art_dir, refs, results, name):
    for pid in ids:
        out = os.path.join(art_dir, f"panel-{int(pid):02d}.png")
        cmd = [sys.executable, os.path.join(HERE, "gen_frame.py"),
               prompts, str(pid), out, "--tab", ",".join(tab_order)]
        for r in refs:
            cmd += ["--ref", r]
        p = subprocess.run(cmd, capture_output=True, text=True)
        ok = p.returncode == 0 and os.path.exists(out)
        results.append((pid, ok))
        tail = (p.stdout or p.stderr or "").strip().splitlines()
        print(f"[{name}] panel {pid}: {'ok' if ok else 'FAILED — ' + (tail[-1] if tail else '?')}",
              flush=True)
        if not ok:
            # A refusal is about the prompt, so the rest of this worker's queue
            # is probably fine — keep going and report the failures at the end.
            continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts")
    ap.add_argument("art_dir")
    ap.add_argument("--tabs", required=True, help="comma-separated CDP target ids")
    ap.add_argument("--only", default="", help="comma-separated panel ids; default all")
    ap.add_argument("--ref", action="append", default=[])
    a = ap.parse_args()

    ids = ([x.strip() for x in a.only.split(",") if x.strip()]
           or sorted(json.load(open(a.prompts, encoding="utf-8")), key=int))
    tabs = [t.strip() for t in a.tabs.split(",") if t.strip()]
    refs = [os.path.abspath(r) for r in a.ref]

    lanes = [ids[i::len(tabs)] for i in range(len(tabs))]
    for i, (t, lane) in enumerate(zip(tabs, lanes)):
        print(f"lane {i + 1} ({t[:8]}): {', '.join(lane) or '-'}", flush=True)

    results, threads = [], []
    for i, (t, lane) in enumerate(zip(tabs, lanes)):
        if not lane:
            continue
        # Each lane starts on its own tab, then falls over to the others.
        order = [t] + [x for x in tabs if x != t]
        th = threading.Thread(target=worker,
                              args=(order, lane, a.prompts, a.art_dir, refs,
                                    results, f"lane{i + 1}"))
        th.start()
        threads.append(th)
    for th in threads:
        th.join()

    bad = [p for p, ok in results if not ok]
    print(f"\ndone — {len(results) - len(bad)}/{len(results)} generated"
          + (f", failed: {', '.join(bad)}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
