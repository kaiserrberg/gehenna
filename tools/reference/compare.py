"""Plays the same games in the port and in the original code and compares them tic by tic.

    python tools/reference/compare.py              the recorded games inside the data files
    python tools/reference/compare.py random       random games on every map
    python tools/reference/compare.py random --skill 4 --seed 7 MAP30 E1M1

The port must be built (`synd build --release`) and the reference too (`build.py`).
In random games the player cannot die, has every weapon and key and is moved about the map,
so that far more of the world comes to life than in a short walk.
"""
import argparse
import pathlib
import random
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PORT = ROOT / "out" / "gehenna.exe"
REFERENCE = ROOT / "out" / "reference" / "ref.exe"
DATA = ROOT / "data" / "freedoom-0.13.0"
GAMES = ROOT / "out" / "reference" / "games"

WORLD = "tic x y z angle momx momy health armor rnd objects sum".split()
OBJECT = ("tic n kind x y z angle momx momy momz health state tics flags movedir movecount "
          "reactiontime threshold").split()

RECORDED = [("freedoom1", "DEMO1"), ("freedoom2", "DEMO1"), ("freedoom2", "DEMO3")]


def run(command):
    done = subprocess.run([str(part) for part in command], cwd=ROOT, capture_output=True, text=True, timeout=600)
    return done.returncode, done.stdout, done.stderr.strip()[-200:]


def rows(text, mark):
    return [line.split()[1:] for line in text.splitlines() if line.startswith(mark + " ")]


def port(wad, demo, extra, tics=999999):
    return run([PORT, "shot", tics, *extra, "demo", demo, wad])


def differing_objects(wad, demo, god, tic):
    """Every object at the first differing tic, to see what went another way."""
    _, ours, _ = port(wad, demo, ["objects", tic] + (["god"] if god else []), tic)
    _, theirs, _ = run([REFERENCE, wad, demo, tic] + (["god"] if god else []))
    a, b = rows(ours, "M"), rows(theirs, "M")
    if len(a) != len(b):
        print(f"    objects: {len(a)} rows in the port, {len(b)} in the original")
    different = [(x, y) for x, y in zip(a, b) if x != y]
    for x, y in different[:5]:
        print(f"    tic {y[0]} object {y[1]} kind {y[2]}: "
              + ", ".join(f"{n} {p} instead of {q}" for n, p, q in zip(OBJECT, x, y) if p != q))


def compare(label, wad, demo, god):
    extra = ["dump"] + (["god"] if god else [])
    port_code, ours, port_error = port(wad, demo, extra)
    original_code, theirs, original_error = run([REFERENCE, wad, demo] + ([0, "god"] if god else []))
    a, b = rows(ours, "T"), rows(theirs, "T")
    for x, y in zip(a, b):
        if x != y:
            wrong = ", ".join(f"{n} {p} instead of {q}" for n, p, q in zip(WORLD, x, y) if p != q)
            print(f"{label}: differs at tic {x[0]}: {wrong}")
            differing_objects(wad, demo, god, x[0])
            return False, len(a)
    if len(a) != len(b) or not a or port_code or original_code:
        print(f"{label}: port {len(a)} tics, exit {port_code} {port_error}; original {len(b)} tics, exit {original_code} {original_error}")
        return False, len(a)
    return True, len(a)


def record(path, skill, episode, level, tics, seed):
    """A recorded game of random walking, turning, shooting and pressing."""
    chance = random.Random(f"{seed}-{episode}-{level}")
    data = bytearray([109, skill, episode, level, 0, 0, 0, 0, 0, 1, 0, 0, 0])
    forward = side = turn = 0
    fire = False
    for tic in range(tics):
        if tic % 20 == 0:
            forward = chance.choice([50, 50, 50, 25, 0, -25])
            side = chance.choice([0, 0, 0, 24, -24, 40])
            turn = chance.choice([0, 0, 0, 0, 3, -3, 8, -8])
            fire = chance.random() < 0.4
        buttons = 1 if fire else 0
        if chance.random() < 0.08:
            buttons |= 2
        if tic % 300 == 150:
            buttons = 4 | chance.randrange(8) << 3
        data += bytes([forward & 255, side & 255, turn & 255, buttons])
    path.write_bytes(data + b"\x80")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", choices=["recorded", "random"], default="recorded")
    parser.add_argument("maps", nargs="*", help="only these maps, such as E1M1 or MAP07")
    parser.add_argument("--skill", type=int, default=3, help="0 to 4")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--tics", type=int, default=3000)
    options = parser.parse_args()
    for needed in [PORT, REFERENCE, DATA]:
        if not needed.exists():
            sys.exit(f"missing: {needed}")

    results = []
    if options.what == "recorded":
        for wad, demo in RECORDED:
            results.append(compare(f"{wad} {demo}", DATA / f"{wad}.wad", demo, False))
    else:
        GAMES.mkdir(parents=True, exist_ok=True)
        maps = [("freedoom1", e, m, f"E{e}M{m}") for e in range(1, 5) for m in range(1, 10)]
        maps += [("freedoom2", 1, m, f"MAP{m:02}") for m in range(1, 33)]
        for wad, episode, level, name in maps:
            if options.maps and name not in options.maps:
                continue
            game = GAMES / f"{name}.lmp"
            record(game, options.skill, episode, level, options.tics, options.seed)
            results.append(compare(name, DATA / f"{wad}.wad", game, True))

    same = sum(1 for good, _ in results if good)
    print(f"identical: {same} of {len(results)} games, {sum(tics for _, tics in results)} tics compared")
    sys.exit(0 if results and same == len(results) else 1)


if __name__ == "__main__":
    main()
