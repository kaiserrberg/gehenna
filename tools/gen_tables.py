"""Writes src/tables.bin from original/linuxdoom-1.10: the tables are data, so they are not retyped.

Layout: finetangent 4096, finesine 10240, tantoangle 2049 as int32 little-endian, then gamma 5 x 256 bytes.
"""
import pathlib
import re
import struct

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "original" / "linuxdoom-1.10"


def numbers(file: str, name: str) -> list[int]:
    text = (SOURCE / file).read_text(encoding="latin-1")
    start = re.search(rf"\b{name}\s*(\[[^\]]*\])+\s*=", text).end()
    end = text.index(";", start)
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", text[start:end], flags=re.S)
    return [int(value) for value in re.findall(r"-?\d+", body)]


def main() -> None:
    out = b""
    for name, count in (("finetangent", 4096), ("finesine", 10240), ("tantoangle", 2049)):
        values = numbers("tables.c", name)
        assert len(values) == count, (name, len(values))
        out += struct.pack(f"<{count}i", *values)
    gamma = numbers("v_video.c", "gammatable")
    assert len(gamma) == 5 * 256, len(gamma)
    out += bytes(gamma)
    (ROOT / "src" / "tables.bin").write_bytes(out)
    print(f"src/tables.bin: {len(out)} bytes")


if __name__ == "__main__":
    main()
