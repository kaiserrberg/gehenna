"""Builds the original play code as a command line program, to check the port against.

It copies `original/linuxdoom-1.10` into `out/reference`, makes the few changes that a
build with today's compiler needs, and compiles it with gcc. The sources in `original/`
are not touched.
"""
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCE = ROOT / "original" / "linuxdoom-1.10"
OUT = ROOT / "out" / "reference"

PARTS = """p_ceilng p_doors p_enemy p_floor p_inter p_lights p_map p_maputl p_mobj p_plats p_pspr
p_setup p_sight p_spec p_switch p_telept p_tick p_user info tables m_random m_fixed m_bbox m_swap
doomstat doomdef d_items w_wad z_zone""".split()

# The renderer of the original, for measuring it (ref_bench.exe).
DRAWING = "r_bsp r_data r_draw r_main r_plane r_segs r_sky r_things v_video".split()


def edit(name, old, new, count=1):
    path = OUT / name
    text = path.read_text(encoding="latin1").replace("\r\n", "\n")
    found = text.count(old)
    if count and found != count:
        sys.exit(f"{name}: expected {count} of {old!r}, found {found}")
    path.write_text(text.replace(old, new), encoding="latin1", newline="\n")


def main():
    if not SOURCE.is_dir():
        sys.exit(f"the original sources are not at {SOURCE}")
    OUT.mkdir(parents=True, exist_ok=True)
    for path in SOURCE.iterdir():
        if path.suffix in (".c", ".h"):
            shutil.copyfile(path, OUT / path.name)
    shutil.copyfile(pathlib.Path(__file__).with_name("ref_main.c"), OUT / "ref_main.c")

    # Headers of old Unix systems.
    (OUT / "values.h").write_text(
        "#include <limits.h>\n#define MAXINT INT_MAX\n#define MININT INT_MIN\n"
        "#define MAXSHORT SHRT_MAX\n#define MINSHORT SHRT_MIN\n")
    (OUT / "alloca.h").write_text("#include <malloc.h>\n")

    # Names the C library of Windows has taken, and reading files as text.
    edit("w_wad.c", "#define O_BINARY", "/* O_BINARY comes from the system */", 0)
    edit("w_wad.c", "void strupr (char* s)", "void w_strupr (char* s)")
    edit("w_wad.c", "int filelength (int handle)", "int w_filelength (int handle)")
    edit("w_wad.c", "filelength(handle)", "w_filelength(handle)")
    edit("w_wad.c", "strupr (name8.s)", "w_strupr (name8.s)")
    text = (OUT / "w_wad.c").read_text(encoding="latin1")
    (OUT / "w_wad.c").write_text(re.sub(r"#define O_BINARY\s+0\n|/\* O_BINARY comes from the system \*/\s+0\n", "", text), encoding="latin1")

    # An array of pointers was sized for pointers of four bytes.
    edit("p_setup.c", "total*4", "total*sizeof(*linebuffer)")
    # Division as the DOS game did it, in integers.
    text = (OUT / "m_fixed.c").read_text(encoding="latin1").replace("\r\n", "\n")
    body = text.index("FixedDiv2")
    start = text.index("#if 0", body)
    end = text.index("\n}", start)
    (OUT / "m_fixed.c").write_text(
        text[:start] + "    long long c = ((long long)a<<16) / ((long long)b);\n    return (fixed_t) c;" + text[end:],
        encoding="latin1", newline="\n")

    # C leaves open which of two calls in one expression runs first; the DOS game took them
    # left to right.
    for name in ["p_enemy.c", "p_map.c", "p_mobj.c", "p_pspr.c"]:
        text = (OUT / name).read_text(encoding="latin1").replace("\r\n", "\n")
        text = re.sub(r"P_Random ?\(\) ?- ?P_Random ?\(\)", "P_SubRandom()", text)
        (OUT / name).write_text("extern int P_SubRandom(void);\n" + text, encoding="latin1", newline="\n")
    with open(OUT / "m_random.c", "a", encoding="latin1", newline="\n") as out:
        out.write("\nint P_SubRandom(void)\n{\n    int first = P_Random();\n    return first - P_Random();\n}\n")

    command = ["gcc", "-w", "-fcommon", "-fno-strict-aliasing", "-fwrapv", "-std=gnu89", "-O1",
               "-DNORMALUNIX", "-I.", "-o", "ref.exe", "ref_main.c"] + [f"{part}.c" for part in PARTS]
    subprocess.run(command, cwd=OUT, check=True)
    print(OUT / "ref.exe")

    # The renderer expects pointers of four bytes in a few places.
    edit("r_data.c", "void\t\t**columndirectory;", "int\t\tcolumndirectory;")
    edit("r_data.c", "numtextures*4", "numtextures*sizeof(void*)", 7)
    edit("r_data.c", "((int)colormaps + 255)&~0xff", "((long long)colormaps + 255)&~0xffLL")
    edit("r_draw.c", "(( (int)translationtables + 255 )& ~255)", "(( (long long)translationtables + 255 )& ~255LL)")
    bench = [word if word != "ref.exe" else "ref_bench.exe" for word in command]
    bench[bench.index("-O1")] = "-O2"
    bench[1:1] = ["-DBENCH"]
    subprocess.run(bench + [f"{part}.c" for part in DRAWING], cwd=OUT, check=True)
    print(OUT / "ref_bench.exe")


if __name__ == "__main__":
    main()
