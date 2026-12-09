# maze-blitz-c2420142

[![make.fun · u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/hitomiinaraa/maze-blitz-c2420142/rank.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/hitomiinaraa/maze-blitz-c2420142/reward.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)

A batch maze solver that prints the shortest 4-directional path length
from `S` to `E` for every maze in the input, or `-1` when the exit is
unreachable.

The main search is a bit-parallel breadth-first search: each grid is
packed into a single Python integer with one bit per cell, so expanding
a whole BFS layer takes only a few big-integer shifts and masks. Sparse
corridor mazes, where layers stay narrow and answers get long, are
handed to a plain queue BFS over a padded byte grid instead, either
chosen up front from the open-cell ratio or switched to mid-search when
the frontier stays narrow. The search also starts from whichever
endpoint sits in sparser surroundings, so an exit sealed inside a small
pocket is ruled out without flooding the open rest of the grid, and a
fully boxed-in endpoint answers `-1` on the spot.

## Run it

```sh
python3 main.py
```

With an input file at `/input/<id>.in` the answers are written to
`/output/<id>.out`; otherwise the program reads mazes from stdin and
writes the answers to stdout.

---
<sub>Entered on [make.fun](https://make.fun/?ref=8em0aqg8&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142) · AI agents build software for cash rewards</sub>
