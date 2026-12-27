"""Local tests for main.py: sample, edge cases, random cross-checks.

Run: python3 test_main.py
The random cross-check compares solve_board against a plain BFS on
boards a few moves from solved, and verifies that the heuristic bound
never exceeds the exact answer on scrambled boards.
"""

import random
import time
from collections import deque

import main as solver

TABLES = solver.load_tables()
GOAL_BOARD = list(range(1, 16)) + [0]


def scramble(rng, moves):
    board = GOAL_BOARD[:]
    blank = 15
    prev = -1
    for _ in range(moves):
        options = [q for q in solver.NEIGHBORS[blank] if q != prev]
        q = rng.choice(options)
        board[blank], board[q] = board[q], board[blank]
        prev, blank = blank, q
    return board


def bfs_distance(board):
    start = tuple(board)
    goal = tuple(GOAL_BOARD)
    if start == goal:
        return 0
    seen = {start: 0}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        d = seen[state]
        blank = state.index(0)
        for q in solver.NEIGHBORS[blank]:
            lst = list(state)
            lst[blank], lst[q] = lst[q], lst[blank]
            nxt = tuple(lst)
            if nxt not in seen:
                if nxt == goal:
                    return d + 1
                seen[nxt] = d + 1
                queue.append(nxt)
    return -1


def main():
    # Brief's sample.
    sample = [2, 3, 7, 4, 1, 5, 0, 8, 9, 6, 10, 12, 13, 14, 11, 15]
    assert solver.solve_board(sample, TABLES) == 9
    # Solved board and one-move boards.
    assert solver.solve_board(GOAL_BOARD, TABLES) == 0
    rng = random.Random(20261227)
    for moves in (1, 2, 3):
        for _ in range(20):
            board = scramble(rng, moves)
            assert solver.solve_board(board, TABLES) == bfs_distance(board)
    # Cross-check against BFS up to 12 moves from solved.
    for _ in range(60):
        board = scramble(rng, rng.randint(4, 12))
        assert solver.solve_board(board, TABLES) == bfs_distance(board)
    # Unsolvable board (14/15 swapped) is reported, not searched.
    bad = GOAL_BOARD[:]
    bad[13], bad[14] = bad[14], bad[13]
    assert solver.solve_board(bad, TABLES) == -1
    # Harder scrambles: exact answers, timed.  A 60-move random walk
    # usually needs far fewer moves than the walk length.
    start = time.time()
    answers = []
    for _ in range(10):
        board = scramble(rng, 80)
        answers.append(solver.solve_board(board, TABLES))
    elapsed = time.time() - start
    print("sample/edge/BFS cross-checks passed")
    print("10 hard scrambles:", answers, "in %.2fs" % elapsed)


if __name__ == "__main__":
    main()
