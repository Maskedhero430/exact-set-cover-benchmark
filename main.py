"""Exact Set Cover Benchmark solver."""

import os
import sys


def _reduce_instance(rem: int, sets: list[int]) -> tuple[int, list[int], int]:
    """Apply exact reductions to (rem, sets).

    Returns (new_rem, new_sets, forced_count). If impossible, returns (-1, [], -1).
    """
    chosen = 0
    cur_sets = [s & rem for s in sets]
    while True:
        if rem == 0:
            return 0, [], chosen

        unique_sets = list({s for s in cur_sets if s})
        if not unique_sets:
            return -1, [], -1

        union = 0
        for s in unique_sets:
            if s == rem:
                return 0, [], chosen + 1
            union |= s
        if union != rem:
            return -1, [], -1

        elem_cov: dict[int, int] = {}
        tmp = rem
        while tmp:
            lsb = tmp & -tmp
            elem_cov[lsb] = 0
            tmp ^= lsb

        for i, s in enumerate(unique_sets):
            bit = 1 << i
            t = s
            while t:
                lsb = t & -t
                elem_cov[lsb] |= bit
                t ^= lsb

        # Force sets uniquely covering any uncovered element.
        forced_mask = 0
        for cov in elem_cov.values():
            if cov & (cov - 1) == 0:
                forced_mask |= cov

        if forced_mask:
            t = forced_mask
            while t:
                lsb = t & -t
                chosen += 1
                rem &= ~unique_sets[lsb.bit_length() - 1]
                t ^= lsb
            cur_sets = [s & rem for s in unique_sets if s & rem]
            continue

        # Element dominance: if cov(e1) is a subset of cov(e2), e2 is redundant.
        elems = sorted(elem_cov.keys(), key=lambda e: elem_cov[e].bit_count())
        drop_elems = 0
        kept_covs: list[int] = []
        for e in elems:
            c = elem_cov[e]
            dominated = False
            for kc in kept_covs:
                if (kc & c) == kc:
                    dominated = True
                    break
            if dominated:
                drop_elems |= e
            else:
                kept_covs.append(c)

        if drop_elems:
            rem &= ~drop_elems
            cur_sets = [s & rem for s in unique_sets]
            continue

        # Set dominance: drop any set that is a subset of another set.
        unique_sets.sort(key=int.bit_count, reverse=True)
        nondom: list[int] = []
        for s in unique_sets:
            is_sub = False
            for k in nondom:
                if (k & s) == s:
                    is_sub = True
                    break
            if not is_sub:
                nondom.append(s)

        if len(nondom) != len(unique_sets):
            cur_sets = nondom
            continue

        return rem, nondom, chosen


def _split_components(rem: int, sets: list[int]) -> list[tuple[int, list[int]]]:
    """Split reduced instance into independent connected components."""
    comps: list[tuple[int, list[int]]] = []
    unseen_elems = rem
    remaining_sets = sets
    while unseen_elems:
        comp_elems = unseen_elems & -unseen_elems
        comp_sets: list[int] = []
        pending = remaining_sets
        changed = True
        while changed:
            changed = False
            next_pending: list[int] = []
            for s in pending:
                if s & comp_elems:
                    comp_sets.append(s)
                    new_elems = comp_elems | s
                    if new_elems != comp_elems:
                        comp_elems = new_elems
                        changed = True
                else:
                    next_pending.append(s)
            pending = next_pending
        comps.append((comp_elems, comp_sets))
        unseen_elems &= ~comp_elems
        remaining_sets = pending
    return comps


def _compact(rem: int, sets: list[int]) -> tuple[int, list[int]]:
    """Remap set bits of rem to contiguous indices 0..k-1."""
    bit_map: list[tuple[int, int]] = []
    tmp = rem
    pos = 0
    while tmp:
        lsb = tmp & -tmp
        bit_map.append((lsb, 1 << pos))
        tmp ^= lsb
        pos += 1
    full = (1 << pos) - 1
    if pos == rem.bit_length():
        return full, sets
    compacted: list[int] = []
    for s in sets:
        ns = 0
        for old_b, new_b in bit_map:
            if s & old_b:
                ns |= new_b
        compacted.append(ns)
    return full, compacted


def _solve_component(rem: int, sets: list[int]) -> int:
    """Exact minimum set cover for a single reduced connected component."""
    full, sets = _compact(rem, sets)
    u = full.bit_count()
    if u == 0:
        return 0
    if not sets:
        return -1

    sets = sorted(sets, key=int.bit_count, reverse=True)
    elem_cov: list[int] = [0] * u
    elem_sb: list[list[int]] = [[] for _ in range(u)]
    for i, s in enumerate(sets):
        bit = 1 << i
        t = s
        while t:
            lsb = t & -t
            e = lsb.bit_length() - 1
            elem_cov[e] |= bit
            elem_sb[e].append(s)
            t ^= lsb

    # Single greedy upper bound (max uncovered elements per step).
    r = full
    ub = 0
    while r:
        best_s = max(sets, key=lambda s: (s & r).bit_count())
        r &= ~best_s
        ub += 1

    # Cheap root lower bound: volume, top-k, static-order packing + residual.
    sizes0 = [s.bit_count() for s in sets]
    max_s = sizes0[0]
    lb = (u + max_s - 1) // max_s
    acc = 0
    for k, sz in enumerate(sizes0, 1):
        acc += sz
        if acc >= u:
            if k > lb:
                lb = k
            break

    static_order = sorted(range(u), key=lambda e: elem_cov[e].bit_count())
    static_pairs = [(e, 1 << e) for e in static_order]

    used = 0
    p = 0
    p_max = 0
    for e in static_order:
        cov = elem_cov[e]
        if not (cov & used):
            p += 1
            used |= cov
            # sets is sorted descending by size, so lowest bit of cov has max size.
            p_max += sizes0[(cov & -cov).bit_length() - 1]
    if p > lb:
        lb = p
    if p_max < u:
        res_lb = p + (u - p_max + max_s - 1) // max_s
        if res_lb > lb:
            lb = res_lb
    if lb >= ub:
        return ub

    # cur -> maximum k already proven infeasible (pure function of cur, no sibling exclusion).
    failed: dict[int, int] = {}

    def can(cur: int, k: int) -> bool:
        if cur == 0:
            return True
        if k <= 0:
            return False
        if failed.get(cur, -1) >= k:
            return False

        best_e = -1
        for e, eb in static_pairs:
            if cur & eb:
                best_e = e
                break

        if k == 1:
            for sm in elem_sb[best_e]:
                if (sm & cur) == cur:
                    return True
            failed[cur] = 1
            return False

        if k == 2:
            for sm in elem_sb[best_e]:
                r2 = cur & ~sm
                if r2 == 0:
                    return True
                e2 = (r2 & -r2).bit_length() - 1
                for sm2 in elem_sb[e2]:
                    if (sm2 & r2) == r2:
                        return True
            failed[cur] = 2
            return False

        rem_cnt = cur.bit_count()
        sizes = [g for s in sets if (g := (s & cur).bit_count())]
        if len(sizes) <= k:
            return True
        sizes.sort(reverse=True)
        max_s = sizes[0]
        if rem_cnt > k * max_s:
            failed[cur] = k
            return False
        top_km1 = sum(sizes[: k - 1])
        if top_km1 + sizes[k - 1] < rem_cnt:
            failed[cur] = k
            return False

        used = 0
        p = 0
        p_max = 0
        for e, eb in static_pairs:
            if cur & eb:
                cov = elem_cov[e]
                if not (cov & used):
                    p += 1
                    if p > k:
                        failed[cur] = k
                        return False
                    used |= cov
                    ms = 0
                    for sm in elem_sb[e]:
                        c = (sm & cur).bit_count()
                        if c > ms:
                            ms = c
                    p_max += ms
                    if rem_cnt - p_max > (k - p) * max_s:
                        failed[cur] = k
                        return False

        cands = [((sm & cur).bit_count(), sm) for sm in elem_sb[best_e]]
        cands.sort(reverse=True)
        for ov, sm in cands:
            if ov + top_km1 < rem_cnt:
                break
            if can(cur & ~sm, k - 1):
                return True

        failed[cur] = k
        return False

    # Iterative deepening from lb to ub - 1; first hit is optimal.
    for target in range(lb, ub):
        if can(full, target):
            return target
    return ub


def solve_case(u: int, masks: list[int]) -> int:
    """Return exact minimum number of subsets covering 0..u-1, or -1 if impossible."""
    if u < 1:
        raise ValueError(f"U must be >= 1, got {u}")
    full = (1 << u) - 1
    rem, reduced_sets, forced = _reduce_instance(full, masks)
    if rem == -1:
        return -1
    if rem == 0:
        return forced

    total = forced
    for comp_rem, comp_sets in _split_components(rem, reduced_sets):
        res = _solve_component(comp_rem, comp_sets)
        if res == -1:
            return -1
        total += res
    return total


def solve_bytes(raw: bytes) -> bytes:
    data = raw.split()
    if not data:
        raise ValueError("Empty input")
    it = iter(data)

    try:
        t = int(next(it))
    except StopIteration as exc:
        raise ValueError("Missing T") from exc
    if t < 1:
        raise ValueError(f"T must be >= 1, got {t}")

    out: list[str] = []
    for _ in range(t):
        try:
            u = int(next(it))
            m = int(next(it))
        except StopIteration as exc:
            raise ValueError("Truncated test case header") from exc
        if u < 1:
            raise ValueError(f"U must be >= 1, got {u}")
        if m < 0:
            raise ValueError(f"M must be >= 0, got {m}")

        masks: list[int] = []
        for _ in range(m):
            try:
                k = int(next(it))
            except StopIteration as exc:
                raise ValueError("Truncated subset size") from exc
            if k < 0:
                raise ValueError(f"k must be >= 0, got {k}")
            mask = 0
            for _ in range(k):
                try:
                    e = int(next(it))
                except StopIteration as exc:
                    raise ValueError("Truncated subset element") from exc
                if e < 0 or e >= u:
                    raise ValueError(f"Element {e} out of range [0, {u - 1}]")
                mask |= 1 << e
            if mask:
                masks.append(mask)

        out.append(str(solve_case(u, masks)))

    return ("\n".join(out) + "\n").encode()


def main(input_dir: str = "/input", output_dir: str = "/output") -> None:
    in_files = (
        sorted(
            f
            for f in os.listdir(input_dir)
            if f.endswith(".in") and os.path.isfile(os.path.join(input_dir, f))
        )
        if os.path.isdir(input_dir)
        else []
    )
    if in_files:
        if len(in_files) != 1:
            raise ValueError(f"Expected 1 .in file in {input_dir}, found {len(in_files)}")
        name = in_files[0]
        with open(os.path.join(input_dir, name), "rb") as fh:
            result = solve_bytes(fh.read())
        os.makedirs(output_dir, exist_ok=True)
        with open(os.path.join(output_dir, f"{name[:-3]}.out"), "wb") as fh:
            fh.write(result)
    else:
        sys.stdout.buffer.write(solve_bytes(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
