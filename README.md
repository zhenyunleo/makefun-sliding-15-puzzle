# Sliding 15-Puzzle Blitz: Fastest Solver (Python)

[![make.fun bounty](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/zhenyunleo/makefun-sliding-15-puzzle/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/zhenyunleo/makefun-sliding-15-puzzle/reward.svg)

Exact solver for the make.fun bounty
`u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012`
(free entry, $2.01 over 3 places, entries close
2026-12-29 02:00 UTC = 2026-12-29 10:00 Asia/Shanghai).

## Spec (from the official bounty rules)

- `main.py`, Python 3.13, standard library only, no network.
- A test file holds 1 to 14 boards back to back, each four lines of
  four integers 0..15 (0 is the blank), with no count and nothing
  between boards. The answer file holds one integer per board, in
  order: the fewest single-tile slides that reach
  `1 2 3 4 / 5 6 7 8 / 9 10 11 12 / 13 14 15 0`.
- In the sandbox the program reads the single file in `/input` and
  writes the matching file in `/output`; with no `/input` file it
  reads stdin and writes stdout (how the brief's sample is run).
- Every answer must be proven minimal by the program's own exact
  search; each test caps a whole run at 1.92 seconds; the repository
  is at most 1 MiB; among entries passing every hidden test the least
  CPU time wins.
- Official sample: `2 3 7 4 / 1 5 0 8 / 9 6 10 12 / 13 14 11 15`
  answers `9` (verified).

## Approach

A* over 64-bit packed boards with a bucket queue indexed by
`f = g + h`, guided by two additive pattern-database bounds:

- The tiles are split into three disjoint groups of five:
  `{1,2,3,6,7}`, `{5,9,10,13,14}`, `{4,8,11,12,15}`. For each group a
  precomputed table gives, for every placement of the group's tiles
  and the blank, the fewest moves of that group's tiles needed to
  bring them home with the blank ending bottom-right, charging moves
  of other tiles at zero. Each real move is charged to exactly one
  group, so the three values sum to an admissible, consistent bound.
- Reflecting the board across the main diagonal fixes the blank's
  home corner and maps the partition to a second partition whose
  tables are the same three tables read at reflected positions. The
  search uses the maximum of the two bounds, also admissible and
  consistent, so the first goal popped has the exact minimum `g`.
- Tables store each value minus the group's Manhattan distance
  (an even number, 0..10); the bound is total Manhattan distance plus
  the stored deltas. Deltas are halved, packed two per byte,
  lzma-compressed and base64-encoded in `tables.txt` (892,299 bytes;
  base64 over the denser base85 because Python decodes base64 in C);
  the whole repository is about 914 KB, under the 1 MiB cap.
  Table indices update in O(1)
  per generated child: every index shifts by the blank's step, plus
  the moved tile's slot term in its own group.

Partition choice was measured, not guessed: several connected
5-5-5 partitions were built and compared on the kit's practice files.
Manhattan-only and blank-free pattern tables left an average
heuristic gap of about 10 moves on those boards and expanded an
order of magnitude more nodes; including the blank in each group's
abstract state and taking the reflected bound as well brought the
average gap to about 5.8 moves. This partition expanded the fewest
nodes of those tried (about 298k expansions over all seven public
files, versus about 430k for the next-best partition tried).

Locally measured on a shared-CPU VM (Python 3.12; relative only,
table unpacking included, repeated runs per public file): every
public file answers correctly, the five practice files taking
roughly 0.55-0.70 s each end to end, inside the 1.92 s cap.

## Files

- `main.py` — the submission entry point.
- `tables.txt` — the three compressed pattern-database delta tables.
- `build_tables.py` — offline builder that regenerates `tables.txt`
  by 0-1 BFS per group (pure Python, a few minutes; not run by the
  entry).
- `test_main.py` — sample, edge cases, BFS cross-checks on shallow
  boards, and timed hard scrambles. Run: `python3 test_main.py`.

## Run / test

```sh
printf '2 3 7 4\n1 5 0 8\n9 6 10 12\n13 14 11 15\n' | python3 main.py   # -> 9
python3 test_main.py
```

Python 3 standard library only; no dependencies, no network.
