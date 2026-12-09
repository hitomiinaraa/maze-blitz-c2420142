# Maze batch solver: shortest S-to-E path per grid, tuned for CPU time.
"""Fastest-path solver for a batch of grid mazes.

Each maze is searched with a bit-parallel breadth-first search: the whole
grid is packed into one Python integer (one bit per cell), so expanding a
BFS layer is a handful of big-integer shifts and masks evaluated in C.
Two cheaper paths cover the cases where that is not the best tool:

* Sparse mazes (perfect mazes, serpentine corridors) have long answers
  and narrow frontiers, so a plain queue BFS over a padded byte grid
  wins there.  A low open-cell ratio selects it up front, and a frontier
  that stays at most two cells wide for the first 32 layers switches to
  it mid-search, seeded from the current frontier.
* An endpoint boxed in by walls answers -1 immediately, and otherwise
  the search starts from whichever endpoint sits in sparser
  surroundings, so an exit sealed in a small pocket is found (or ruled
  out) without flooding the open rest of the grid.

Input comes from the single ``/input/<id>.in`` file when present, with
answers written to ``/output/<id>.out``; without such a file the program
reads stdin and writes stdout instead.
"""

import os
import sys

# Map cell characters to bit characters: open/start/exit -> '1', wall -> '0'.
_TABLE = bytes.maketrans(b".SE#", b"1110")
_WALL = 35  # ord('#')


def _plain_bfs(grid, width, queue, dist, target):
    """Queue BFS on a wall-padded byte grid, starting from ``queue``.

    Every cell in ``queue`` is at distance ``dist`` and already marked as
    visited (overwritten with '#') in ``grid``.  Returns the distance to
    ``target``, or -1 when the queue runs dry.
    """
    head = 0
    append = queue.append
    while head < len(queue):
        dist += 1
        end = len(queue)
        while head < end:
            pos = queue[head]
            head += 1
            nxt = pos - 1
            if grid[nxt] != _WALL:
                if nxt == target:
                    return dist
                grid[nxt] = _WALL
                append(nxt)
            nxt = pos + 1
            if grid[nxt] != _WALL:
                if nxt == target:
                    return dist
                grid[nxt] = _WALL
                append(nxt)
            nxt = pos - width
            if grid[nxt] != _WALL:
                if nxt == target:
                    return dist
                grid[nxt] = _WALL
                append(nxt)
            nxt = pos + width
            if grid[nxt] != _WALL:
                if nxt == target:
                    return dist
                grid[nxt] = _WALL
                append(nxt)
    return -1


def _padded_grid(rows, cols):
    """Rows wrapped in a one-cell wall border, as a mutable bytearray."""
    border = b"#" * (cols + 3)
    return bytearray(border + b"##".join(rows) + border)


def _local_density(joined, rows_n, cols, y, x):
    """Fraction of open cells in the 13x13 window around (y, x)."""
    y0 = y - 6 if y >= 6 else 0
    y1 = y + 6 if y + 6 < rows_n else rows_n - 1
    x0 = x - 6 if x >= 6 else 0
    x1 = x + 6 if x + 6 < cols else cols - 1
    open_cells = 0
    for yy in range(y0, y1 + 1):
        segment = joined[yy * cols + x0:yy * cols + x1 + 1]
        open_cells += len(segment) - segment.count(_WALL)
    return open_cells / ((y1 - y0 + 1) * (x1 - x0 + 1))


def _solve_one(rows_n, cols, rows, mask_cache):
    joined = b"".join(rows)
    start = joined.find(83)  # 'S'
    exit_ = joined.find(69)  # 'E'
    start_y, start_x = divmod(start, cols)
    exit_y, exit_x = divmod(exit_, cols)

    # An endpoint with no open neighbour can never be reached.
    for idx, y, x in ((start, start_y, start_x), (exit_, exit_y, exit_x)):
        if ((x == 0 or joined[idx - 1] == _WALL)
                and (x == cols - 1 or joined[idx + 1] == _WALL)
                and (y == 0 or joined[idx - cols] == _WALL)
                and (y == rows_n - 1 or joined[idx + cols] == _WALL)):
            return -1

    total = rows_n * cols
    width = cols + 2
    open_count = joined.count(46) + 2  # '.' cells plus S and E

    # Sparse maze: corridor-like, plain BFS beats layer-by-layer bits.
    if open_count * 1000 < 512 * total:
        grid = _padded_grid(rows, cols)
        start_pos = (start_y + 1) * width + start_x + 1
        grid[start_pos] = _WALL
        return _plain_bfs(grid, width, [start_pos], 0,
                          (exit_y + 1) * width + exit_x + 1)

    # Bit-parallel BFS, starting from the endpoint in sparser
    # surroundings (distance is symmetric, so either end works).
    if total >= 4096 and (_local_density(joined, rows_n, cols, exit_y, exit_x)
                          < _local_density(joined, rows_n, cols, start_y, start_x)):
        src, dst = exit_, start
        dst_y, dst_x = start_y, start_x
    else:
        src, dst = start, exit_
        dst_y, dst_x = exit_y, exit_x

    open_bits = int(joined.translate(_TABLE), 2)
    masks = mask_cache.get((rows_n, cols))
    if masks is None:
        # Column masks repeated for every row.  In the packed integer the
        # first cell is the most significant bit, so moving right is a
        # shift down and moving left a shift up; the masks stop those
        # shifts wrapping between rows.
        repeat = ((1 << total) - 1) // ((1 << cols) - 1)
        not_first_col = ((1 << (cols - 1)) - 1) * repeat
        not_last_col = (((1 << cols) - 1) ^ 1) * repeat
        masks = (not_first_col, not_last_col)
        mask_cache[(rows_n, cols)] = masks
    not_first_col, not_last_col = masks

    frontier = 1 << (total - 1 - src)
    target = 1 << (total - 1 - dst)
    remaining = open_bits ^ frontier  # open cells not yet visited
    dist = 0
    narrow = False

    # First 32 layers: watch for a corridor-like frontier.
    for step in range(1, 33):
        frontier = (((frontier & not_last_col) >> 1)
                    | ((frontier & not_first_col) << 1)
                    | (frontier << cols)
                    | (frontier >> cols)) & remaining
        dist += 1
        if frontier & target:
            return dist
        if not frontier:
            return -1
        remaining ^= frontier
        if step == 16:
            narrow = frontier.bit_count() <= 2
        elif (step == 32 and narrow and frontier.bit_count() <= 2
              and total >= 512 and open_count * 100 < 62 * total):
            # Sustained narrow frontier in a fairly sparse maze: finish
            # with plain BFS seeded from this frontier.
            grid = _padded_grid(rows, cols)
            visited = open_bits ^ remaining
            while visited:
                lowest = visited & -visited
                y, x = divmod(total - lowest.bit_length(), cols)
                grid[(y + 1) * width + x + 1] = _WALL
                visited ^= lowest
            queue = []
            cells = frontier
            while cells:
                lowest = cells & -cells
                y, x = divmod(total - lowest.bit_length(), cols)
                queue.append((y + 1) * width + x + 1)
                cells ^= lowest
            return _plain_bfs(grid, width, queue, dist,
                              (dst_y + 1) * width + dst_x + 1)

    while frontier:
        frontier = (((frontier & not_last_col) >> 1)
                    | ((frontier & not_first_col) << 1)
                    | (frontier << cols)
                    | (frontier >> cols)) & remaining
        dist += 1
        if frontier & target:
            return dist
        remaining ^= frontier
    return -1


def solve(data):
    """Solve a whole input file (bytes) and return the output bytes."""
    tokens = data.split()
    if not tokens:
        return b""
    count = int(tokens[0])
    idx = 1
    answers = []
    mask_cache = {}
    for _ in range(count):
        rows_n = int(tokens[idx])
        cols = int(tokens[idx + 1])
        idx += 2
        rows = tokens[idx:idx + rows_n]
        idx += rows_n
        answers.append(str(_solve_one(rows_n, cols, rows, mask_cache)))
    return ("\n".join(answers) + "\n").encode()


def main():
    data = None
    out_path = None
    try:
        names = os.listdir("/input")
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            with open("/input/" + name, "rb") as handle:
                data = handle.read()
            out_path = "/output/" + name[:-3] + ".out"
            break
    if data is None:
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))
    else:
        os.makedirs("/output", exist_ok=True)
        with open(out_path, "wb") as handle:
            handle.write(solve(data))


if __name__ == "__main__":
    main()
