"""Writes src/info.synd and src/info.bin from original/linuxdoom-1.10: the game tables are data, not retyped.

info.bin, all int32 little-endian: states (7 numbers each), then object kinds (23 numbers each), then 256 random bytes.
"""
import ast
import operator
import pathlib
import re
import struct

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "original" / "linuxdoom-1.10"


def read(name: str) -> str:
    text = (SOURCE / name).read_text(encoding="latin-1")
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def strip_line_comments(text: str) -> str:
    return re.sub(r"//[^\n]*", "", text)


OPERATORS = {ast.BitOr: operator.or_, ast.Mult: operator.mul, ast.Add: operator.add, ast.Sub: operator.sub}


def evaluate(expression: str, names: dict[str, int]) -> int:
    """Numbers, known names, `| * + -` and nothing else: the sources are downloaded files."""

    def walk(node: ast.AST) -> int:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Name):
            return names[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](walk(node.left), walk(node.right))
        raise ValueError(f"not a table value: {expression!r}")

    return walk(ast.parse(expression.strip(), mode="eval").body)


def enum(text: str, last: str) -> list[str]:
    """The names of the enum whose closing word is `last`."""
    end = re.search(r"\}\s*" + last + r"\s*;", text).start()
    start = text.rindex("{", 0, end) + 1
    body = strip_line_comments(text[start:end])
    return [item.split("=")[0].strip() for item in body.split(",") if item.strip()]


def table(text: str, header: str) -> str:
    start = text.index("{", re.search(header, text).end()) + 1
    depth = 1
    i = start
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start : i - 1]


def groups(body: str) -> list[str]:
    """The top-level {...} items of a table, braces inside them kept."""
    found, depth, start = [], 0, 0
    for i, char in enumerate(body):
        if char == "{":
            if depth == 0:
                start = i + 1
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                found.append(body[start:i])
    return found


def main() -> None:
    header = read("info.h")
    source = strip_line_comments(read("info.c"))
    sprites = [n for n in enum(header, "spritenum_t") if n != "NUMSPRITES"]
    states = [n for n in enum(header, "statenum_t") if n != "NUMSTATES"]
    kinds = [n for n in enum(header, "mobjtype_t") if n != "NUMMOBJTYPES"]
    sounds = [n for n in enum(read("sounds.h"), "sfxenum_t") if n != "NUMSFX"]
    music = [n for n in enum(read("sounds.h"), "musicenum_t") if n != "NUMMUSIC"]
    flags_text = strip_line_comments(read("p_mobj.h"))
    flags = {name: int(value, 0) for name, value in re.findall(r"\b(MF_[A-Z_]+)\s*=\s*(0x[0-9a-fA-F]+|\d+)", flags_text)}

    values = {"FRACUNIT": 65536, "NULL": 0, **flags}
    values.update({name: i for i, name in enumerate(sprites)})
    values.update({name: i for i, name in enumerate(states)})
    values.update({name: i for i, name in enumerate(sounds)})

    def number(expression: str) -> int:
        return evaluate(expression, values)

    actions = ["A_NONE"]
    state_rows = []
    for item in groups(table(source, r"state_t\s+states\[NUMSTATES\]\s*=")):
        sprite, frame, tics, action, next_state, misc1, misc2 = [p.strip() for p in re.split(r",(?![^{]*\})", item) if p.strip()]
        name = action.strip("{} ")
        if name != "NULL" and name not in actions:
            actions.append(name)
        action_number = 0 if name == "NULL" else actions.index(name)
        state_rows.append([number(sprite), number(frame), number(tics), action_number, number(next_state), number(misc1), number(misc2)])
    assert len(state_rows) == len(states), (len(state_rows), len(states))

    kind_rows = []
    for item in groups(table(source, r"mobjinfo_t\s+mobjinfo\[NUMMOBJTYPES\]\s*=")):
        row = [number(p) for p in item.split(",") if p.strip()]
        assert len(row) == 23, row
        kind_rows.append(row)
    assert len(kind_rows) == len(kinds), (len(kind_rows), len(kinds))

    names_block = table(source, r"char\s*\*\s*sprnames\[[^\]]*\]\s*=")
    sprite_names = re.findall(r'"(\w{4})"', names_block)
    assert len(sprite_names) == len(sprites), (len(sprite_names), len(sprites))

    random = [int(v) for v in re.findall(r"\d+", table(strip_line_comments(read("m_random.c")), r"rndtable\[256\]\s*="))]
    assert len(random) == 256, len(random)

    data = b"".join(struct.pack("<7i", *row) for row in state_rows)
    data += b"".join(struct.pack("<23i", *row) for row in kind_rows)
    data += bytes(random)
    (ROOT / "src" / "info.bin").write_bytes(data)

    out = [
        "// Written by tools/gen_info.py from info.c, info.h, sounds.h, p_mobj.h and m_random.c,",
        "// Copyright (C) 1993-1996 by id Software, Inc. (GPL-2.0). Do not edit by hand.",
        "use std/mem",
        "",
        'TABLES:const embed_file "info.bin"',
        "",
        f"NUMSTATES:const:pub {len(states)}",
        f"NUMKINDS:const:pub {len(kinds)}",
        f'SPRITE_NAMES:const:pub "{" ".join(sprite_names)}"',
        # The lump of a sound is DS and its name.
        f'SOUND_NAMES:const:pub "{" ".join(s.removeprefix("sfx_").upper() for s in sounds)}"',
        "",
    ]
    for prefix, names in (("", sprites), ("", states), ("", kinds), ("", actions), ("", [s.upper() for s in sounds]), ("", [m.upper() for m in music])):
        out += [f"{prefix}{name}:const:pub {i}" for i, name in enumerate(names)]
        out.append("")
    out += [f"{name}:const:pub {value}" for name, value in flags.items()]
    kinds_at = len(states) * 28
    random_at = kinds_at + len(kinds) * 92
    out += [
        "",
        "struct:pub State",
        "\tsprite(int):pub",
        "\tframe(int):pub",
        "\ttics(int):pub",
        "\taction(int):pub",
        "\tnextstate(int):pub",
        "\tmisc1(int):pub",
        "\tmisc2(int):pub",
        "",
        "// What every object of one kind starts with.",
        "struct:pub Kind",
    ]
    fields = "doomednum spawnstate spawnhealth seestate seesound reactiontime attacksound painstate painchance painsound meleestate missilestate deathstate xdeathstate deathsound speed radius height mass damage activesound flags raisestate".split()
    out += [f"\t{field}(int):pub" for field in fields]
    out += [
        "",
        "fn number at(int) -> int",
        "\tfound TABLES.read<i32> at or 0",
        "\tret found.to_int",
        "",
        "fn:pub state i(int) -> State",
        "\tat i * 28",
        "\tret State " + " ".join(f"(number (at + {n * 4}))" for n in range(7)),
        "",
        "fn:pub kind i(int) -> Kind",
        f"\tat {kinds_at} + i * 92",
        "\tret Kind " + " ".join(f"(number (at + {n * 4}))" for n in range(23)),
        "",
        "fn:pub random_byte i(int) -> int",
        f"\tfound TABLES.get ({random_at} + i % 256) or 0",
        "\tret found.to_int",
        "",
    ]
    (ROOT / "src" / "info.synd").write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"states {len(states)}, kinds {len(kinds)}, actions {len(actions)}, sounds {len(sounds)}, sprites {len(sprites)}")


if __name__ == "__main__":
    main()
