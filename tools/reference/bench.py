"""Times the port against the original code on the same games: the play code and the drawing apart.

    python tools/reference/bench.py              the recorded games inside the data files
    python tools/reference/bench.py random       random games on every map

Both play the same orders and draw the view after every tic, without a window and without the
status bar. The original is built by `build.py` with `gcc -O2`, the port by
`synd build --release`.
"""
import argparse
import ctypes
import ctypes.wintypes
import pathlib
import re
import statistics
import subprocess
import sys

import compare

PORT = compare.PORT
ORIGINAL = compare.ROOT / "out" / "reference" / "ref_bench.exe"
LINE = re.compile(r"time: tics (\d+) sim ([\d.]+) ms draw ([\d.]+) ms")


class Counters(ctypes.Structure):
    _fields_ = [("cb", ctypes.wintypes.DWORD), ("faults", ctypes.wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in
        ("peak_set", "set", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]


def run(command):
    """The times a run printed and the most memory it held."""
    process = subprocess.Popen([str(part) for part in command], cwd=compare.ROOT,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    text = process.communicate(timeout=900)[0]
    counters = Counters(cb=ctypes.sizeof(Counters))
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.wintypes.HANDLE(int(process._handle)),
                                             ctypes.byref(counters), counters.cb)
    found = LINE.search(text)
    if process.returncode or not found:
        raise RuntimeError(f"exit {process.returncode}: {text[-300:]}")
    loaded = re.search(r"loaded in ([\d.]+) ms", text)
    return {"tics": int(found[1]), "sim": float(found[2]), "draw": float(found[3]),
            "load": float(loaded[1]), "memory": counters.peak_set / 2**20}


def measure(wad, demo, god, repeats):
    extra = ["god"] if god else []
    results = []
    for command in ([PORT, "shot", 999999, "time", *extra, "demo", demo, wad], [ORIGINAL, wad, demo, *extra]):
        runs = [run(command) for _ in range(repeats)]
        results.append({key: statistics.median(one[key] for one in runs) for key in runs[0]})
    return results


def report(rows):
    """Per tic and per frame, the port beside the original."""
    print(f"{'game':20}{'tics':>7}  {'play, us/tic':>20}{'x':>6}  {'drawing, ms/frame':>20}{'x':>6}")
    total = [{"tics": 0, "sim": 0.0, "draw": 0.0}, {"tics": 0, "sim": 0.0, "draw": 0.0}]
    for label, (port, original) in rows:
        for sum_, one in zip(total, (port, original)):
            for key in sum_:
                sum_[key] += one[key]
    for label, (port, original) in rows + [("all together", total)]:
        tics = port["tics"]
        play = [one["sim"] / one["tics"] * 1000 for one in (port, original)]
        draw = [one["draw"] / one["tics"] for one in (port, original)]
        print(f"{label:20}{tics:7}  {play[0]:9.1f} vs {play[1]:6.1f}{play[0] / play[1]:6.2f}"
              f"  {draw[0]:9.3f} vs {draw[1]:6.3f}{draw[0] / draw[1]:6.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", choices=["recorded", "random"], default="recorded")
    parser.add_argument("maps", nargs="*")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--tics", type=int, default=1000, help="length of a random game")
    options = parser.parse_args()
    for needed in [PORT, ORIGINAL, compare.DATA]:
        if not needed.exists():
            sys.exit(f"missing: {needed}")

    rows = []
    if options.what == "recorded":
        for wad, demo in compare.RECORDED:
            rows.append((f"{wad} {demo}", measure(compare.DATA / f"{wad}.wad", demo, False, options.repeats)))
    else:
        compare.GAMES.mkdir(parents=True, exist_ok=True)
        maps = [("freedoom1", e, m, f"E{e}M{m}") for e in range(1, 5) for m in range(1, 10)]
        maps += [("freedoom2", 1, m, f"MAP{m:02}") for m in range(1, 33)]
        for wad, episode, level, name in maps:
            if options.maps and name not in options.maps:
                continue
            game = compare.GAMES / f"bench_{name}.lmp"
            compare.record(game, 3, episode, level, options.tics, 1)
            try:
                rows.append((name, measure(compare.DATA / f"{wad}.wad", game, True, 1)))
            except RuntimeError as error:
                print(f"{name}: left out, {str(error).splitlines()[0]}")
    report(rows)
    for index, label in enumerate(["port", "original"]):
        print(f"{label}: load {statistics.median(pair[index]['load'] for _, pair in rows):.1f} ms, "
              f"peak memory {statistics.median(pair[index]['memory'] for _, pair in rows):.0f} MB "
              f"(most {max(pair[index]['memory'] for _, pair in rows):.0f} MB)")


if __name__ == "__main__":
    main()
