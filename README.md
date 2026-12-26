# Exact Set Cover Benchmark

[![make.fun](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/Maskedhero430/exact-set-cover-benchmark/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/Maskedhero430/exact-set-cover-benchmark/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

`main.py` solves a batch of set cover instances and outputs the exact minimum number of subsets needed to cover `{0..U-1}` for each case, or `-1` if no cover exists.

Uses the Python standard library only (no third-party dependencies, no network access).

## I/O

- **Grader mode:** if `/input` contains a `.in` file, `main.py` reads the sole `/input/<id>.in` file, creates `/output` if needed, and writes the answer to `/output/<id>.out`.
- **Local fallback:** if `/input` does not exist or contains no `.in` files, `main.py` reads from `stdin` and writes to `stdout`.

## Input / Output Format

- Line 1: integer `T` (`1 <= T <= 64`).
- For each test case:
  - Header line: `U M` (`1 <= U <= 40`, `1 <= M <= 64`).
  - Next `M` lines: integer `k` followed by `k` element indices in `[0, U-1]`.
- Output: one integer per line — the exact minimum cover size, or `-1` if impossible.

### Sample input

```text
2
5 4
3 0 1 2
2 2 3
2 3 4
3 0 2 4
4 3
2 0 1
2 1 2
1 0
```

### Sample output

```text
2
-1
```

## Run

```bash
# Grader mode (reads /input/<id>.in, writes /output/<id>.out)
python3 main.py

# Local fallback (no .in file in /input)
python3 main.py < input
```

## Test

```bash
python3 test_main.py
```

## Algorithm

- Fast token parsing over raw bytes (`bytes.split()`) with integer bitmasks.
- Fixed-point exact reductions: remove empty/duplicate subsets, force uniquely covering sets, and drop dominated elements and dominated sets.
- Split independent connected components and compact active element bits.
- Single max-cover greedy upper bound and root lower bound combining volume, top-`k` sum, and static-order disjoint covering-set packing with residual volume (no dual ascent).
- Iterative-deepening search without sibling exclusion plus `failed` memoization (`cur -> max infeasible k`), static-order branching element (ordered by covering degree ascending), fast `k=1`/`k=2` base cases, volume/top-`k` bounds, static-order packing bound with residual volume, and candidates ordered by descending overlap.
