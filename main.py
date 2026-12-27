"""Exact minimum set cover, solved as fast as possible.

Reads one batch (T instances) from the single .in file in the input
directory (MAKEFUN_INPUT_DIR, default /input) and writes one answer per
instance to the matching .out file in the output directory
(MAKEFUN_OUTPUT_DIR, default /output).  With no .in file present it falls
back to reading the batch from stdin and writing answers to stdout.

Method, per instance: subsets as integer bitmasks; empty, duplicate and
dominated subsets dropped.  A lower bound comes from greedy packings of
pairwise incompatible elements and from the largest subset sizes; a
greedy cover gives an upper bound.  Between the two, iterative deepening
checks budgets lower, lower+1, ... with a best-first search over residual
(uncovered) masks: branch on the uncovered element contained in the
fewest subsets, discard branches whose gain is too small for the budget
that remains, expand the residual needing the smallest average gain per
remaining subset first (bucket queue keyed by uncovered/remaining), and
remember residuals already reached with at least as much budget.
"""

import os
import sys

# Bucket index for every (uncovered count, subsets remaining) pair,
# ordered by uncovered/remaining: the average gain each remaining subset
# must achieve.  Counts are at most 40 and budgets at most 64.
_RATIOS = sorted({c / r for c in range(41) for r in range(1, 65)})
_RANK = {v: i for i, v in enumerate(_RATIOS)}
_RTAB = [[_RANK[c / r] if r else 0 for r in range(65)] for c in range(41)]
_NBUCK = len(_RATIOS)


def solve(U, masks):
    full = (1 << U) - 1
    union = 0
    for m in masks:
        union |= m
    if union != full:
        return -1
    # Drop empty and duplicate subsets, then dominated ones (a subset of
    # another subset is never needed in a minimum cover).
    masks = [m for m in set(masks) if m]
    masks.sort(key=int.bit_count, reverse=True)
    kept = []
    for m in masks:
        for k in kept:
            if m & k == m:
                break
        else:
            kept.append(m)
    masks = kept
    if masks[0] == full:
        return 1

    # Subsets containing each element (largest first, as masks is sorted),
    # and co[e]: every element sharing a subset with e.
    elem_sets = [[] for _ in range(U)]
    for m in masks:
        x = m
        while x:
            b = x & -x
            elem_sets[b.bit_length() - 1].append(m)
            x ^= b
    co = [0] * U
    for e in range(U):
        u = 0
        for m in elem_sets[e]:
            u |= m
        co[e] = u
    # Elements by fewest containing subsets first: the first uncovered
    # one in this order is the branching element.
    order = sorted(range(U), key=lambda e: len(elem_sets[e]))
    bits = [1 << e for e in range(U)]
    order_pairs = [(bits[e], elem_sets[e]) for e in order]

    # Lower bound: greedy packings of pairwise incompatible elements (no
    # subset holds two of them, so each needs its own subset), and the
    # largest subset sizes (pref[r] = most elements r subsets can cover).
    lb = 0
    for seq in (order, sorted(range(U), key=lambda e: co[e].bit_count())):
        blocked = 0
        cnt = 0
        for e in seq:
            if not blocked & bits[e]:
                cnt += 1
                blocked |= co[e]
        if cnt > lb:
            lb = cnt
    pref = [0]
    for m in masks:
        pref.append(pref[-1] + m.bit_count())
    while pref[lb] < U:
        lb += 1

    # Greedy cover: an upper bound, and the answer if it meets lb.
    uncovered = full
    ub = 0
    while uncovered:
        best = max(masks, key=lambda m: (m & uncovered).bit_count())
        uncovered &= ~best
        ub += 1
    if ub == lb:
        return ub

    def search(limit):
        """Can the universe be covered by at most `limit` subsets?"""
        buckets = [[] for _ in range(_NBUCK)]
        cur = _RTAB[U][limit]
        buckets[cur].append((full, U, limit))
        seen = {full: limit}
        remaining = 1
        while remaining:
            while not buckets[cur]:
                cur += 1
            uncovered, c, r = buckets[cur].pop()
            remaining -= 1
            if seen.get(uncovered, -1) > r:
                continue
            if not c:
                return True
            if not r:
                continue
            for bit, branches in order_pairs:
                if uncovered & bit:
                    break
            # A branch must gain at least this many new elements, or the
            # r-1 subsets after it cannot cover what is left.
            need = c - pref[r - 1]
            r1 = r - 1
            for m in branches:
                rm = m & uncovered
                g = rm.bit_count()
                if g < need:
                    continue
                cc = c - g
                if not cc:
                    return True
                if not r1:
                    continue
                child = uncovered ^ rm
                if r1 == 1:
                    # One subset left: it must cover the whole residual.
                    for bit2, branches2 in order_pairs:
                        if child & bit2:
                            break
                    for m2 in branches2:
                        if m2 & child == child:
                            return True
                    continue
                if seen.get(child, -1) >= r1:
                    continue
                seen[child] = r1
                bk = _RTAB[cc][r1]
                buckets[bk].append((child, cc, r1))
                remaining += 1
                if bk < cur:
                    cur = bk
        return False

    for limit in range(lb, ub):
        if search(limit):
            return limit
    return ub


def run(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    t = nums[0]
    pos = 1
    out = []
    for _ in range(t):
        u = nums[pos]
        m = nums[pos + 1]
        pos += 2
        masks = []
        for _ in range(m):
            k = nums[pos]
            pos += 1
            mask = 0
            for _ in range(k):
                mask |= 1 << nums[pos]
                pos += 1
            masks.append(mask)
        out.append(str(solve(u, masks)))
    return ("\n".join(out) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = [n for n in os.listdir(in_dir) if n.endswith(".in")]
    except OSError:
        names = []
    if names:
        for name in sorted(names):
            with open(os.path.join(in_dir, name), "rb") as f:
                data = f.read()
            with open(os.path.join(out_dir, name[:-3] + ".out"), "wb") as f:
                f.write(run(data))
    else:
        data = sys.stdin.buffer.read()
        if data:
            sys.stdout.buffer.write(run(data))


if __name__ == "__main__":
    main()
