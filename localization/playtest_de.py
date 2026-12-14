"""Run from build/de. Use start, story, team in order, then optional counter checks."""

import re
import struct
import subprocess
import sys
from ctypes import (
    CDLL,
    CFUNCTYPE,
    POINTER,
    Structure,
    addressof,
    byref,
    c_bool,
    c_char_p,
    c_int16,
    c_short,
    c_size_t,
    c_ubyte,
    c_uint,
    c_uint64,
    c_ushort,
    c_void_p,
    cast,
    create_string_buffer,
    memmove,
    string_at,
)
from pathlib import Path
from shutil import copyfile

from PIL import Image
from toolchain import NM
from toolchain import TOOLS as root

lib = CDLL(str(root / "mgba_libretro.dll"))
u, p, z = c_uint, c_void_p, c_size_t


class Info(Structure):
    _fields_ = [("path", c_char_p), ("data", p), ("size", z), ("meta", c_char_p)]


refs = []


def hook(key, fn, *types):
    cb = CFUNCTYPE(*types)(fn)
    refs.append(cb)
    getattr(lib, "retro_set_" + key)(cb)


class Desc(Structure):
    _fields_ = [
        ("flags", c_uint64),
        ("ptr", p),
        ("offset", z),
        ("start", z),
        ("select", z),
        ("disconnect", z),
        ("length", z),
        ("space", c_char_p),
    ]


class Map(Structure):
    _fields_ = [("desc", POINTER(Desc)), ("n", u)]


banks = {}


def env(cmd, data):
    if (cmd & 65535) == 36:
        m = cast(data, POINTER(Map)).contents
        for d in m.desc[: m.n]:
            if d.ptr:
                banks[d.start] = (d.ptr + d.offset, d.length)
        return True
    if cmd == 10:
        global fmt
        fmt = cast(data, POINTER(u))[0]
        return True

    if cmd in (9, 31, 30):
        cast(data, POINTER(c_char_p))[0] = directory
        return True
    return False


directory = bytes(str(root), "utf8")

button = -1


def press(port, device, index, key):
    return int(not port and key == button)


frame = 0
hook("environment", env, c_bool, u, p)

fmt = 0


def capture(data, w, h, stride):
    if data and snap:
        im = Image.frombytes(
            "RGB",
            (w, h),
            string_at(data, h * stride),
            "raw",
            ["BGR;15", "BGRX", "BGR;16"][fmt],
            stride,
        )
        im.save(out / "now.png")


hook("video_refresh", capture, None, p, u, u, z)
hook("audio_sample", lambda *args: None, None, c_short, c_short)
hook("audio_sample_batch", lambda data, n: n, z, p, z)
hook("input_poll", lambda: None, None)
hook("input_state", press, c_int16, u, u, u, u)
lib.retro_init()
raw = Path("pokeemerald.gba").read_bytes()
assert sum(raw[0xA0:0xBE]) + 25 & 255 == 0
buf = create_string_buffer(raw)
info = Info(b"pokeemerald.gba", addressof(buf), len(raw), None)
lib.retro_load_game.restype = c_bool
assert lib.retro_load_game(byref(info))
lib.retro_get_memory_data.restype = p
lib.retro_get_memory_size.restype = z

out = Path("../qa8")
out.mkdir(exist_ok=True)
snap = False
save = lib.retro_get_memory_data(0)
if sys.argv[1] == "journey":
    out = out / "journey"
    out.mkdir(exist_ok=True)
    copyfile(out.parent / "phase8.sav", out / "phase8.sav")
if sys.argv[1] != "start":
    initial = {
        "front-liga": "journey/phase8.sav",
        "front-badges": "journey/phase8.sav",
        "postgame": "front-badges/league.sav",
    }
    initial.update({"front-link1": "journey/phase8.sav", "front-link2": "journey/phase8.sav"})
    data = (out / initial.get(sys.argv[1], "phase8.sav")).read_bytes()
    assert len(data) == lib.retro_get_memory_size(0)
    if sys.argv[1] == "recovery":
        # Flip a checksum bit in generation 2, only in the emulator input.
        assert struct.unpack_from("<I", data, 4092)[0] == 2
        data = data[:4086] + bytes([data[4086] ^ 1]) + data[4087:]
    memmove(save, data, len(data))
lib.retro_run()
ram = lib.retro_get_memory_data(2)
size = lib.retro_get_memory_size(2)
print("RAM", size, flush=True)
syms = {}
symbols = {}
for line in subprocess.check_output([NM, "pokeemerald.elf"]).decode().splitlines():
    parts = line.split()
    if len(parts) == 3:
        address = int(parts[0], 16)
        symbols[address] = parts[2]
        syms[parts[2]] = address
        if parts[2] == "gMain":
            main = address
        if parts[2] == "gStringVar4":
            var = address
        if parts[2] == "gTasks":
            tasks = address
print("gMain", hex(main), [hex(k) for k in banks], flush=True)
if size == 32768 and 0x3000000 not in banks:
    offset = main - 0x3000000
elif 0x3000000 in banks:
    ram, size = banks[0x3000000]
    offset = main - 0x3000000
else:
    offset = main - 0x3000000 + 0x40000
assert 0 <= offset < size - 8


def run(cmd):
    global frame, button, snap
    for op in cmd.split():
        if op == "save":
            (out / "phase8.sav").write_bytes(string_at(save, lib.retro_get_memory_size(0)))
            continue
        for _ in range(int(op.split("*")[1]) if "*" in op else 1):
            k, t = re.fullmatch(r"([a-z]?)(\d*)", op.split("*")[0]).groups()
            n = int(t or 20)
            for i in range(n):
                frame += 1
                button = "byxsudlra".index(k) if k and (i < 2 or k in "udlr") else -1
                lib.retro_run()
    snap = True
    button = -1
    frame += 1
    lib.retro_run()
    snap = False
    print(frame, cmd, flush=True)


def addr(n):
    start = n & 0xFF000000
    ptr, cap = banks[start]
    assert 0 <= n - start < cap - 4
    return ptr + n - start


def warp(group, number, x, y):
    # Only for isolated counter checks, never persisted.
    code = struct.pack("<BBBBHHBB", 0x39, group, number, 255, x, y, 0x27, 2)
    if mode in ("kabel", "funk", "club"):
        # Reuse the linked checkflag operand. Legacy has extra trainer flags.
        pos = syms["CableClub_EventScript_WirelessClubAttendant"] - 0x08000000
        assert raw[pos : pos + 3] == bytes([0x6A, 0x5A, 0x2B])
        code = bytes([0x29]) + raw[pos + 3 : pos + 5] + code
    target = syms["gStringVar3"]
    memmove(addr(target), code, len(code))
    ctx = addr(syms["sGlobalScriptContext"])
    c_ubyte.from_address(ctx).value = 0
    c_ubyte.from_address(ctx + 1).value = 1
    u.from_address(ctx + 8).value = target
    c_ubyte.from_address(addr(syms["sGlobalScriptContextStatus"])).value = 0
    run("240")
    sb1 = u.from_address(addr(syms["gSaveBlock1Ptr"])).value
    assert string_at(addr(sb1 + 4), 2) == bytes([group, number]), (group, number)


def shot(name):
    copyfile(out / "now.png", out / (name + ".png"))


if sys.argv[1] == "battles":
    from battle_test_de import check_battles

    check_battles(globals())
    lib.retro_unload_game()
    lib.retro_deinit()
    sys.exit(0)

counters = {
    "turm": (26, 5, 6, 7),
    "dom": (26, 18, 5, 12),
    "fabrik": (26, 31, 4, 9),
    "palast": (26, 22, 5, 8),
    "pyramide": (26, 25, 7, 14),
    "arena": (26, 28, 7, 9),
    "vipitis": (26, 34, 5, 7),
    "liga": (16, 10, 9, 3),
    "kabel": (13, 7, 10, 4),
    "funk": (13, 7, 2, 4),
    "club": (13, 7, 6, 4),
    "insel": (26, 9, 13, 24),
}
mode = sys.argv[1]
counters["gesperrt"] = counters["kabel"]
if mode == "journey":
    for index, keys in enumerate(
        Path("../../localization/journey_de.txt").read_text().splitlines()
    ):
        run(keys)
        shot(str(index))
elif mode == "postgame":
    out = out / "postgame"
    out.mkdir(exist_ok=True)
    for index, keys in enumerate(sys.argv[2:]):
        run(keys)
        shot(str(index))
elif mode.startswith("front-"):
    out = out / mode
    out.mkdir(exist_ok=True)
    run("39 a40*9 80 a180")
    species_list = (282, 285, 279) if mode == "front-link1" else (6, 9, 3)
    if mode == "front-link2":
        sb2 = u.from_address(addr(syms["gSaveBlock2Ptr"])).value
        memmove(addr(sb2), bytes([0xBC] * 7 + [255]), 8)
        memmove(addr(sb2 + 10), bytes([13, 15, 7, 9]), 4)
        species_list = (285, 279, 282)
    code = b"".join(struct.pack("<BHBH9x", 0x79, species, 50, 0) for species in species_list)
    code += b"".join(struct.pack("<BBBH", 0x7B, i, 0, 332) for i in [0, 1, 2, 3])
    if mode == "front-badges":
        # State after Wally's tutorial. The first four gym events increment it to 6.
        code += struct.pack("<BHH", 0x16, 0x4085, 2)
        code += b"".join(struct.pack("<BH", 0x2A, flag) for flag in (0x304, 0x391, 0x28))
        code += struct.pack("<BH", 0x29, 0x27)
    target = syms["gStringVar4"] + 900
    memmove(addr(target), code + bytes([2]), len(code) + 1)
    ctx = addr(syms["sGlobalScriptContext"])
    c_ubyte.from_address(ctx).value = 0
    c_ubyte.from_address(ctx + 1).value = 1
    u.from_address(ctx + 8).value = target
    c_ubyte.from_address(addr(syms["sGlobalScriptContextStatus"])).value = 0
    run("80")
    assert c_ubyte.from_address(addr(syms["gPlayerPartyCount"])).value == 4
    if mode.startswith("front-link"):
        warp(*counters["kabel"])
        run("b30*42")
        warp(*counters["kabel"])
    elif mode in ("front-liga", "front-badges"):
        party = addr(syms["gPlayerParty"])
        first = string_at(party, 100)
        memmove(party, party + 100, 100)
        memmove(party + 100, first, 100)
        if mode == "front-liga":
            warp(16, 0, 6, 13)
    else:
        warp(*counters[mode[6:]])
    lib.retro_serialize_size.restype = z
    size = lib.retro_serialize_size()
    state = create_string_buffer(size)
    current_gym = None
    for index, keys in enumerate(sys.argv[2:]):
        if keys == "gate" and mode == "front-badges":
            warp(*counters["liga"])
            current_gym = "league"
            run("u5 16 a120")
            shot("gate")
            continue
        if keys.startswith("gym"):
            if keys == "gym7":
                party = addr(syms["gPlayerParty"])
                second = string_at(party + 100, 100)
                memmove(party + 100, party + 200, 100)
                memmove(party + 200, second, 100)
            places = [
                (11, 3, 5, 3),
                (3, 3, 4, 4),
                (10, 0, 5, 3),
                (4, 1, 13, 10),
                (8, 1, 4, 3),
                (12, 1, 15, 3),
                (14, 0, 23, 8),
                (15, 0, 8, 3),
            ]
            warp(*places[int(keys[3:]) - 1])
            run("u5 16 a110")
            shot(keys)
            current_gym = keys
            continue
        if keys.startswith("resume"):
            data = (out / (keys + ".state")).read_bytes()
            assert len(data) == size and lib.retro_unserialize(data, size)
            continue
        if keys.startswith("checkpoint"):
            assert lib.retro_serialize(state, size)
            (out / ("resume" + keys[10:] + ".state")).write_bytes(state.raw)
            continue
        if keys == "export":
            assert mode in ("front-liga", "front-badges", "front-link1", "front-link2")
            (out / ("link.sav" if mode.startswith("front-link") else "league.sav")).write_bytes(
                string_at(save, lib.retro_get_memory_size(0))
            )
            continue
        if keys.startswith("rounds"):
            last = None
            seen_battle = False
            previous = set()
            lastpos = None
            stuck = 0

            def read(key, n):
                return string_at(addr(syms[key] if isinstance(key, str) else key), n)

            for step in range(int(keys[6:])):
                callback = symbols.get(u.from_address(addr(syms["gMain"]) + 4).value & ~1, "")
                if callback == "BattleMainCB2":
                    seen_battle = True
                    # Synthetic test stats for the active lead only.
                    lead = addr(syms["gBattleMons"])
                    memmove(lead + 2, struct.pack("<5H", 999, 999, 999, 999, 999), 10)
                    if mode in ("front-liga", "front-badges"):
                        # The button macro always selects slot one. Avoid an
                        # endless Fire vs Flash Fire loop after learning moves.
                        if mode == "front-badges" and current_gym in (None, "league"):
                            c_ushort.from_address(lead + 12).value = 332
                        c_ubyte.from_address(lead + 36).value = 20
                        c_ushort.from_address(lead + 40).value = c_ushort.from_address(
                            lead + 44
                        ).value
                        if mode == "front-badges" and current_gym == "gym7":
                            memmove(
                                lead + 2 * 0x58 + 2, struct.pack("<5H", 999, 999, 999, 999, 999), 10
                            )
                if mode == "front-fabrik" and callback in (
                    "Swap_CB2",
                    "CB2_InitSummaryScreen",
                    "MainCB2",
                ):
                    active = {
                        symbols.get(u.from_address(addr(syms["gTasks"]) + 40 * i).value & ~1)
                        for i in range(16)
                    }
                    if callback != "Swap_CB2":
                        run("b60")
                    elif "Swap_Task_HandleYesNo" in active:
                        run("a60")
                    elif active.intersection(
                        ("Swap_Task_HandleChooseMons", "Swap_Task_HandleMenu")
                    ):
                        run("b60")
                    else:
                        run("60")
                elif mode in ("front-liga", "front-badges") and callback == "CB2_UpdatePartyMenu":
                    run("b24*4")
                elif mode in ("front-vipitis", "front-pyramide") and callback == "CB2_Overworld":
                    from frontier_route import route

                    pos, keys2 = route(read, previous)
                    print("MAP", pos, keys2)
                    if lastpos == pos:
                        stuck += 1
                        if stuck % 4 == 0 and keys2[0] in "ulrd":
                            width = u.from_address(addr(syms["gBackupMapLayout"])).value
                            previous.add(
                                (pos[1] + 7) * width
                                + pos[0]
                                + 7
                                + dict(u=-width, d=width, r=1, l=-1)[keys2[0]]
                            )
                        if stuck % 2:
                            keys2 = "b24*4"
                        if stuck % 8 == 0:
                            previous.clear()
                    else:
                        if not lastpos or lastpos[3] != pos[3]:
                            previous.clear()
                        stuck = 0
                    lastpos = pos
                    if pos[3] in (25, 34) and step > 4:
                        break
                    run(keys2)
                else:
                    run("a18*6")
                outcome = c_ubyte.from_address(addr(syms["gBattleOutcome"])).value
                if (callback, outcome) != last or step % 4 == 0:
                    shot(f"r{index}-{step}")
                    print("STEP", step, callback, outcome)
                last = (callback, outcome)
                if (
                    mode in ("front-liga", "front-badges")
                    and seen_battle
                    and callback == "CB2_Overworld"
                ):
                    assert outcome == 1
                    run("b30*12" if mode == "front-liga" else "b35*52")
                    break
            if mode == "front-badges":
                assert seen_battle and outcome == 1 and callback == "CB2_Overworld"
                if current_gym and current_gym.startswith("gym"):
                    # SaveBlock1.flags and FLAG_BADGE01_GET in this Legacy build.
                    sb1 = u.from_address(addr(syms["gSaveBlock1Ptr"])).value
                    badges = (
                        c_ushort.from_address(addr(sb1 + 0x13D8 + 0x8C7 // 8)).value >> 7
                    ) & 255
                    print(current_gym, hex(badges))
                    assert badges == (1 << int(current_gym[3:])) - 1, (current_gym, badges)
        else:
            run(keys)
        shot(str(index))
elif mode in counters:
    run("39 a40*9 80 a180")
    warp(*counters[mode])
    run("u17 10 a120")
    shot(mode)
    run("a64")
    shot(mode + "2")
    run("a65")
    shot(mode + "3")
elif mode == "recovery":
    run("39 a40*9 180")
    shot("warnung")
    run("a150")
    shot("ersatz")
    run("a190")
    shot("rueckkehr")
elif mode == "start":
    run("39 a40*121 1 l31 131 d18 l42 161 r105 241 a45*18 1 a45*8 s46 d2 15 d2 15 a90")
    shot("start6951")
    run("150")
    shot("start7102")
    run("360 save")
    shot("start7463")
elif mode == "story":
    run("39 a40*9 80")
    shot("story480")
    run("a180")
    shot("story661")
    run("u70 85")
    shot("story817")
    run("l31 u6 a100")
    shot("story955")
    run("l15 10 u5 10 a120")
    shot("story1116")
    run("b50 r12 12 u4 9 a95")
    shot("story1299")
    run("b60 r12 12 u4 9 a95")
    shot("story1492")
    run("a45*2 100")
    shot("story1683")
    run("r42 a70")
    shot("story1796")
    run("a45*14")
    shot("story2427")
    run("u2 9 a45*15")
    shot("story3114")
    run("r50 115")
    shot("story3280")
    run("u24 250")
    shot("story3555")
    run("l12 15 u23 260")
    shot("story3866")
    run("a45*8")
    shot("story4227")
    run("a45*10")
    shot("story4678")
    run("r60 d80 40")
    shot("story4859")
    run("d14 12 r123 25")
    shot("story5034")
    run("r27 12 u38 210")
    shot("story5322")
    run("u45 160")
    shot("story5528")
    run("a45*14 u70 15")
    shot("story6244")
    run("b42*8 u75 20")
    shot("story6676")
    run("u25 110")
    shot("story6812")
    run("r60 15 d29 10 a180")
    shot("story7107")
    run("a45*6")
    shot("story7378")
    run("b45*14 l62 20 u24 120")
    shot("story8235")
    run("b45*9 l62 20 u24 120")
    shot("story8867")
    run("l60 20 u27 120 d120 110")
    shot("story9325")
    run("r14 20 u94 100")
    shot("story9554")
    run("d122 90 l78 15 u109 160")
    shot("story10129")
    run("u130 185")
    shot("story10445")
    run("r30 14 u155 220")
    shot("story10865")
    run("b50*7 u156 240")
    shot("story11612")
    run("b50*3 u156 240")
    shot("story12159")
    run("a45*6 120")
    shot("story12550")
    run("a45*6 l62 15 u4 9 a120")
    shot("story13031")
    run("l3 40 a65")
    shot("story13140")
    run("a45*8 120")
    shot("story13621")
    run("a45*7")
    shot("story13937")
    run("a34*33")
    shot("story15060")
    run("a34*32")
    shot("story16149")
    run("a34*18")
    shot("story16762")
    run("a45*4")
    shot("story16943")
    run("b50*6")
    shot("story17244")
    run("a45*14 b45*6 s55")
    shot("story18200")
    run("d2 14 d2 14 d2 14 a100")
    shot("story18349")
    run("450 save")
    shot("story18800")
elif mode == "team":
    run("39 a40*9 80")
    shot("team480")
    run("a170 s45 a110")
    shot("team806")
else:
    raise ValueError(mode)
if mode in ("start", "story"):
    data = (out / "phase8.sav").read_bytes()
    assert len(data) == 131072
    for generation in range(1, 2 if mode == "start" else 3):
        ids = set()
        for i in range(14):
            pos = (14 * (generation % 2) + i) * 4096
            sector, checksum, signature, count = struct.unpack_from("<HHII", data, pos + 4084)
            assert signature == 0x8012025 and count == generation
            total = sum(struct.unpack_from("<992I", data, pos)) & 0xFFFFFFFF
            assert (total + (total >> 16)) & 65535 == checksum
            ids.add(sector)
        assert ids == set(range(14))
        print("Save verified", generation)
lib.retro_unload_game()
lib.retro_deinit()
