"""Build tables.txt, the three pattern-database delta tables main.py uses.

For one group of five tiles the abstract state is the blank's cell plus
the five tiles' cells, packed as base-16 digits (blank least
significant, then the tiles in group order), giving a 16**6-byte table.
The abstract goal has the group's tiles home and the blank in the
bottom-right corner.  Sliding the blank past a tile of the group costs
1 (that move is charged to this group); sliding it past any other tile
costs 0.  A 0-1 BFS from the goal therefore fills in, for every
abstract state, the fewest moves of this group's tiles in any solution
that starts there.  Summed over the three disjoint groups this is an
admissible lower bound, because each real move is charged to exactly
one group.

What is stored is that value minus the group's Manhattan distance
(always an even number from 0 to 10), which compresses far better; the
search adds the board's total Manhattan distance back.  Indices whose
six digits are not all distinct are never queried and are stored as 0.
Deltas are halved and packed two per byte (low nibble first), then
each table is lzma-compressed and base64-encoded, one per line.
Base64 is used rather than the denser base85 because Python decodes
base64 in C and base85 in Python; at this size the denser encoding
costs about a tenth of a second more to unpack on every run.

This is an offline build step: it takes a few minutes of pure Python
and its output, tables.txt, is committed to the repository.  The entry
program itself only reads and decompresses the tables.
"""

import base64
import lzma
from collections import deque

GROUPS = ((1, 2, 3, 6, 7), (5, 9, 10, 13, 14), (4, 8, 11, 12, 15))

NEIGHBORS = []
for _b in range(16):
    _r, _c = divmod(_b, 4)
    _ns = []
    if _r > 0:
        _ns.append(_b - 4)
    if _r < 3:
        _ns.append(_b + 4)
    if _c > 0:
        _ns.append(_b - 1)
    if _c < 3:
        _ns.append(_b + 1)
    NEIGHBORS.append(tuple(_ns))


def build_group(tiles):
    """Delta table (bytes, 16**6) for one group of five tiles."""
    size = 16 ** 6
    dist = bytearray(b"\xff" * size)
    goal = 15
    for slot, tile in enumerate(tiles, 1):
        goal |= (tile - 1) << (4 * slot)
    dist[goal] = 0
    queue = deque([goal])
    while queue:
        key = queue.popleft()
        d = dist[key]
        blank = key & 15
        positions = [(key >> (4 * slot)) & 15 for slot in range(1, 6)]
        for q in NEIGHBORS[blank]:
            slot = 0
            for i, p in enumerate(positions, 1):
                if p == q:
                    slot = i
                    break
            new_key = (key & ~15) | q
            if slot:
                new_key &= ~(15 << (4 * slot))
                new_key |= blank << (4 * slot)
                nd = d + 1
            else:
                nd = d
            if nd < dist[new_key]:
                dist[new_key] = nd
                if slot:
                    queue.append(new_key)
                else:
                    queue.appendleft(new_key)
    # Convert values to deltas over the group's Manhattan distance.
    manhattan = []
    for tile in tiles:
        home = tile - 1
        manhattan.append([abs(cell // 4 - home // 4)
                          + abs(cell % 4 - home % 4) for cell in range(16)])
    table = bytearray(size)
    for key in range(size):
        value = dist[key]
        if value == 255:
            continue
        delta = value
        for slot in range(1, 6):
            delta -= manhattan[slot - 1][(key >> (4 * slot)) & 15]
        table[key] = delta
    return bytes(table)


def main():
    lines = []
    for tiles in GROUPS:
        table = build_group(tiles)
        # Halve each delta and pack two per byte, low nibble first.
        packed = bytes((table[i] // 2) | ((table[i + 1] // 2) << 4)
                       for i in range(0, len(table), 2))
        compressed = lzma.compress(packed, preset=9 | lzma.PRESET_EXTREME)
        lines.append(base64.b64encode(compressed).decode("ascii"))
        print(tiles, "table", len(table), "packed", len(packed),
              "compressed", len(compressed), "base64", len(lines[-1]))
    with open("tables.txt", "w", encoding="ascii") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
