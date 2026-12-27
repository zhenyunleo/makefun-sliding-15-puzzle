"""Exact 15-puzzle solver: A* with two additive pattern-database bounds.

The 15 tiles are split into three disjoint groups of five.  For each
group a precomputed table (tables.txt, built by build_tables.py) gives,
for every placement of the group's tiles and the blank, the fewest
moves of that group's tiles needed to bring them home while the blank
ends in the bottom-right corner; moves of other tiles cost nothing in
that group's table.  Every real move slides exactly one tile, so it is
charged to exactly one group, and the sum of the three table values is
an admissible, consistent lower bound on the moves still needed.

The tables store each value minus the group's Manhattan distance, so
the bound is the board's total Manhattan distance plus the sum of the
three stored deltas.  Reflecting the board across its main diagonal
fixes the blank's home corner and maps the tile partition to a second
partition whose tables are the same three tables read at reflected
positions; the maximum of the two bounds is also admissible and
consistent, and is what the search uses.

Search is A* over 64-bit packed boards with a bucket queue indexed by
f = g + h (f is a small integer), expanding the most recently pushed
node of the smallest f first.  The first time the goal board is popped
its g is the exact minimum number of moves, which is the answer.

Input is one file holding 1 to 14 boards back to back, each four lines
of four integers (0 is the blank); the answer file holds one integer
per board, in order.  In the grading sandbox the input is the single
file in /input and the answer goes to the matching file in /output;
with no /input file the program reads standard input and writes
standard output instead, which is how the brief's sample is run.
"""

import base64
import lzma
import os
import sys

GROUPS = ((1, 2, 3, 6, 7), (5, 9, 10, 13, 14), (4, 8, 11, 12, 15))
GOAL = sum(t << (4 * (t - 1)) for t in range(1, 16))


def _reflect(cell):
    """Cell reflected across the main diagonal."""
    return (cell % 4) * 4 + cell // 4


def _reflect_tile(tile):
    """Tile whose home is the reflection of this tile's home."""
    return _reflect(tile - 1) + 1


# Per-tile search constants, indexed by tile number (1..15).
GROUP_OF = [0] * 16     # group containing the tile
GROUP_W = [0] * 16      # table-index weight of the tile's slot
TGROUP_OF = [0] * 16    # group of the reflected tile
TGROUP_W = [0] * 16     # table-index weight of the reflected slot
MANHATTAN = [None] * 16  # MANHATTAN[t][cell]: distance cell -> t's home
for _g, _tiles in enumerate(GROUPS):
    for _slot, _t in enumerate(_tiles, 1):
        GROUP_OF[_t] = _g
        GROUP_W[_t] = 16 ** _slot
for _t in range(1, 16):
    _rt = _reflect_tile(_t)
    TGROUP_OF[_t] = GROUP_OF[_rt]
    TGROUP_W[_t] = GROUP_W[_rt]
    _home = _t - 1
    MANHATTAN[_t] = tuple(
        abs(cell // 4 - _home // 4) + abs(cell % 4 - _home % 4)
        for cell in range(16)
    )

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
NEIGHBORS = tuple(NEIGHBORS)
REFLECT = tuple(_reflect(cell) for cell in range(16))


def load_tables():
    """Read tables.txt: three base64/lzma delta tables, one per group.

    Each table holds 16**6 deltas (pattern-database value minus the
    group's Manhattan distance, an even number from 0 to 10; 0 at
    unused indices where two of the six positions coincide).  Deltas
    are halved and packed two per byte, low nibble first, then
    lzma-compressed and base64-encoded.  Unpacking expands each table
    back to one byte per index, blank + sum(pos[tile] * 16**slot),
    using byte-translation tables and strided assignment so the work
    runs at C speed: even indices take the low nibble, odd indices
    the high nibble, each doubled.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "tables.txt")
    with open(path, "rb") as fh:
        parts = fh.read().split()
    low = bytes((b & 15) * 2 for b in range(256))
    high = bytes((b >> 4) * 2 for b in range(256))
    tables = []
    for part in parts:
        packed = lzma.decompress(base64.b64decode(part))
        table = bytearray(16 ** 6)
        table[0::2] = packed.translate(low)
        table[1::2] = packed.translate(high)
        tables.append(bytes(table))
    return tuple(tables)


def solve_board(tiles, tables):
    """Exact minimum number of slides solving one board (list of 16)."""
    board = 0
    pos = [0] * 16
    for cell, tile in enumerate(tiles):
        board |= tile << (4 * cell)
        pos[tile] = cell
    if board == GOAL:
        return 0
    # Solvability parity (tests only hold solvable boards; this just
    # keeps an unsolvable board from searching forever).
    inversions = 0
    seq = [t for t in tiles if t]
    for i in range(15):
        ti = seq[i]
        for j in range(i + 1, 15):
            if seq[j] < ti:
                inversions += 1
    # Solvable iff inversions plus the blank's row counted from the
    # bottom (1-based) is odd; the goal has 0 inversions and the blank
    # one row from the bottom.
    if (inversions + (4 - pos[0] // 4)) % 2 == 0:
        return -1

    blank = pos[0]
    manhattan = sum(MANHATTAN[t][pos[t]] for t in range(1, 16))
    # Table indices for the partition and for its reflection.  The
    # blank is the least significant digit; group tiles follow in slot
    # order.  A move changes every index by the blank's step, plus the
    # moved tile's slot term in its own group, so indices update in
    # O(1) per child.
    idx = [0, 0, 0]
    tidx = [0, 0, 0]
    for g, group in enumerate(GROUPS):
        value = blank
        tvalue = REFLECT[blank]
        for slot, tile in enumerate(group, 1):
            value += pos[tile] * (16 ** slot)
            tvalue += REFLECT[pos[_reflect_tile(tile)]] * (16 ** slot)
        idx[g] = value
        tidx[g] = tvalue
    dsum = tables[0][idx[0]] + tables[1][idx[1]] + tables[2][idx[2]]
    tdsum = tables[0][tidx[0]] + tables[1][tidx[1]] + tables[2][tidx[2]]

    # Node: (board, blank, prev_blank, g, manhattan, dsum, tdsum,
    #        idx0, idx1, idx2, tidx0, tidx1, tidx2)
    buckets = [[] for _ in range(256)]
    start_f = manhattan + (dsum if dsum >= tdsum else tdsum)
    buckets[start_f].append(
        (board, blank, -1, 0, manhattan, dsum, tdsum,
         idx[0], idx[1], idx[2], tidx[0], tidx[1], tidx[2]))
    best_g = {board: 0}
    best_get = best_g.get
    group_of = GROUP_OF
    group_w = GROUP_W
    tgroup_of = TGROUP_OF
    tgroup_w = TGROUP_W
    manhattan_of = MANHATTAN
    neighbors = NEIGHBORS
    reflect = REFLECT
    goal = GOAL

    f = start_f
    while f < 256:
        bucket = buckets[f]
        while bucket:
            (board, blank, prev, g, manhattan, dsum, tdsum,
             i0, i1, i2, ti0, ti1, ti2) = bucket.pop()
            if best_get(board, 999) < g:
                continue
            if board == goal:
                return g
            ng = g + 1
            idx = (i0, i1, i2)
            tidx = (ti0, ti1, ti2)
            blank_shift = 4 * blank
            for q in neighbors[blank]:
                if q == prev:
                    continue
                tile = (board >> (4 * q)) & 15
                child = board ^ (tile << blank_shift) ^ (tile << (4 * q))
                if best_get(child, 999) <= ng:
                    continue
                step = q - blank
                gt = group_of[tile]
                ni = [i0 + step, i1 + step, i2 + step]
                ni[gt] -= step * group_w[tile]
                ndsum = dsum - tables[gt][idx[gt]] + tables[gt][ni[gt]]
                tstep = reflect[q] - reflect[blank]
                tgt = tgroup_of[tile]
                nti = [ti0 + tstep, ti1 + tstep, ti2 + tstep]
                nti[tgt] -= tstep * tgroup_w[tile]
                ntdsum = tdsum - tables[tgt][tidx[tgt]] + tables[tgt][nti[tgt]]
                nmanhattan = (manhattan + manhattan_of[tile][blank]
                              - manhattan_of[tile][q])
                best_g[child] = ng
                nf = ng + nmanhattan + (ndsum if ndsum >= ntdsum else ntdsum)
                buckets[nf].append(
                    (child, q, blank, ng, nmanhattan, ndsum, ntdsum,
                     ni[0], ni[1], ni[2], nti[0], nti[1], nti[2]))
        f += 1
    return -1


def main():
    tables = load_tables()
    in_path = None
    out_path = None
    if os.path.isdir("/input"):
        names = sorted(n for n in os.listdir("/input") if n.endswith(".in"))
        if names:
            in_path = os.path.join("/input", names[0])
            out_path = os.path.join("/output", names[0][:-3] + ".out")
    if in_path is not None:
        with open(in_path, "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    numbers = list(map(int, data.split()))
    answers = []
    for start in range(0, len(numbers) - 15, 16):
        answers.append(str(solve_board(numbers[start:start + 16], tables)))
    text = "\n".join(answers)
    if text:
        text += "\n"
    if out_path is not None:
        os.makedirs("/output", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
