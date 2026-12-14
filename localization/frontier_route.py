"""Read the current floor to route emulator button presses to the exit."""

from collections import deque
from struct import unpack


def route(read, previous):
    width, height, pointer = unpack("<iiI", read("gBackupMapLayout", 12))
    x, y, group, number = unpack("<hhBB", read(unpack("<I", read("gSaveBlock1Ptr", 4))[0], 6))
    pos = (x, y, group, number)
    if not (group == 26 and number in (26, 36, 37, 39) and 14 < width < 128 and 14 < height < 128):
        return pos, "b24*4"
    tiles = unpack("<%dH" % (width * height), read(pointer, width * height * 2))
    start = (y + 7) * width + x + 7
    goals = (
        {i for i, v in enumerate(tiles) if v & 1023 == 0x28E}
        if number == 26
        else {10 * width + (13 if number == 36 else 11)}
    )
    queue = deque([(start, "")])
    seen = {start}
    while queue:
        tile, seq = queue.popleft()
        if tile in goals:
            if not seq:
                return pos, "a28*4"
            k = seq[0]
            count = min(5, len(seq) - len(seq.lstrip(k)))
            return pos, k + str(16 * count - 4) + " 12"
        for delta, key in [(-width, "u"), (1, "r"), (-1, "l"), (width, "d")]:
            nxt = tile + delta
            if nxt in seen or not 0 <= nxt < len(tiles) or tiles[nxt] & 0xC00:
                continue
            if number == 37 and nxt in (13 * width + 10, 13 * width + 11):
                continue
            if nxt in previous:
                continue
            seen.add(nxt)
            queue.append((nxt, seq + key))
    return pos, "b24*4"
