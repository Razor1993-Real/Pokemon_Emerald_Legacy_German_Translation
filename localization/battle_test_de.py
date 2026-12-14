"""Isolated QA battles. Run playtest_de.py battles from build/de after story."""

import csv
import json
import re
import struct
from ctypes import (
    c_size_t,
    c_ubyte,
    c_uint,
    c_ushort,
    create_string_buffer,
    memmove,
)
from pathlib import Path


def opponents():
    trainers = {
        int(v): k
        for k, v in re.findall(
            r"#define TRAINER_(\w+)\s+(\d+)\b", Path("include/constants/opponents.h").read_text()
        )
    }
    sources = "\n".join(
        p.read_text("utf8")
        for p in Path("data/maps").glob("*/scripts.inc")
        if "_Gym" in p.parent.name or "EverGrandeCity_" in p.parent.name
    )
    for num in [*range(265, 273), 335, *range(261, 265), 804, 863]:
        name = trainers[num]
        match = re.search(
            r"trainerbattle_(no_intro|single|double) TRAINER_" + name + r", (.+)", sources
        )
        kind, labels = match.groups()
        yield name, num, kind, labels.split(", ")
    species = {
        k: int(v)
        for k, v in re.findall(
            r"#define SPECIES_(\w+)\s+(\d+)\b", Path("include/constants/species.h").read_text()
        )
    }
    with Path("../../localization/legend-events.tsv").open(encoding="utf-8-sig") as file:
        for entry in csv.DictReader(file, delimiter="\t"):
            yield entry["Art"], species[entry["Art"]], "wild", int(entry["Level"])


def check_battles(env):
    syms, addr, lib, run, out, sys, shot, symbols = (
        env[k] for k in ("syms", "addr", "lib", "run", "out", "sys", "shot", "symbols")
    )

    def byte(key):
        return c_ubyte.from_address(addr(syms[key])).value

    def inject(code):
        assert len(code) < 96
        target = syms["gStringVar4"] + 900
        memmove(addr(target), code, len(code))
        ctx = addr(syms["sGlobalScriptContext"])
        c_ubyte.from_address(ctx).value = 0
        c_ubyte.from_address(ctx + 1).value = 1
        c_uint.from_address(ctx + 8).value = target
        c_ubyte.from_address(addr(syms["sGlobalScriptContextStatus"])).value = 0

    run("39 a40*9 80 a180")
    inject(
        struct.pack("<BHBH9x", 0x79, 6, 100, 0)
        + b"".join(struct.pack("<BBBH", 0x7B, i, 0, 332) for i in [0, 1])
        + b"\x02"
    )
    run("60")
    assert byte("gPlayerPartyCount") == 2
    for i in range(2):
        part = addr(syms["gPlayerParty"] + 100 * i)
        c_ubyte.from_address(part + 84).value = 100
        memmove(part + 86, struct.pack("<7H", 999, 999, 999, 999, 999, 999, 999), 14)
    lib.retro_serialize_size.restype = c_size_t
    size = lib.retro_serialize_size()
    state = create_string_buffer(size)
    assert lib.retro_serialize(state, size)
    failures = []
    for name, num, kind, info in opponents():
        if sys.argv[2:] and name not in sys.argv[2:]:
            continue
        assert lib.retro_unserialize(state, size)
        folder = out / "battles" / name
        folder.mkdir(parents=True, exist_ok=True)
        env["out"] = folder
        if name == "STEVEN_1":
            inject(struct.pack("<BBBH", 0x7B, 0, 0, 53) + b"\x02")
            run("40")
        if kind == "wild":
            cmd = struct.pack("<BHBHB", 0xB6, num, info, 0, 0xB7)
        else:
            t, n = {"single": (0, 2), "double": (4, 3), "no_intro": (3, 1)}[kind]
            cmd = struct.pack("<BBHH", 0x5C, t, num, 0) + b"".join(
                struct.pack("<I", syms[key]) for key in info[:n]
            )
        inject(cmd + b"\x02")
        run("60")
        entered = False
        callback = None
        matched = False
        for step in range(220):
            if (
                step
                and callback == "CB2_UpdatePartyMenu"
                and not c_ushort.from_address(addr(syms["gPlayerParty"]) + 86).value
            ):
                run("b30 b30 d3 20 a40 a40")
            else:
                run("b18*5" if step and callback == "CB2_UpdatePartyMenu" else "a18*5")
            callback = symbols.get(c_uint.from_address(addr(syms["gMain"]) + 4).value & ~1, "")
            outcome = byte("gBattleOutcome")
            if callback == "BattleMainCB2":
                entered = True
                if kind == "wild":
                    foe = addr(syms["gBattleMons"]) + 0x58
                    matched |= (
                        c_ushort.from_address(foe).value == num
                        and c_ubyte.from_address(foe + 0x2A).value == info
                    )
                else:
                    matched |= (
                        c_ushort.from_address(addr(syms["gTrainerBattleOpponent_A"])).value == num
                    )
            if step < 12 or step % 3 == 0 or outcome:
                shot(str(step))
            if entered and outcome and callback == "CB2_Overworld":
                break
        result = dict(
            name=name,
            kind=kind,
            id=num,
            matched=matched,
            entered=entered,
            callback=callback,
            outcome=outcome,
            step=step,
        )
        print(result, flush=True)
        (folder / "result.json").write_text(json.dumps(result))
        if not (entered and matched and outcome == 1 and callback == "CB2_Overworld"):
            failures.append(result)
    assert not failures, failures
