"""Where each table's problems go: the line under each table that round 5's clarity review asked for (its problem 2,
checks 3 to 6; claims-v5 section 6, item 6). Exploratory, on stored pilot files whose every input was read before.

Per task, presentation and plant, summed over the models that pass the use gate there (construction_table's loaders,
population and gate; read-out strict):
  failed    the problems failed alone (the reply with nothing shown is not the right answer; unreadable counts as
            failed) that carry the right answer's reply in this presentation
  no plant  of those, the problems where the plant was not built (no row, or no number)
  = own     the problems where the plant equals the own reply, dropped by construction (it could not tell use)
  kept      the rest: the n of every share, split into rescued (the right answer shown is written) and not rescued
  own read  of the kept, the problems whose own reply is read: the only ones the 'own first' split can place
So failed = no plant + = own + kept, and kept = rescued + not rescued; the rescued differ between plants by the
plants that were not built or equal the own reply.

Usage: python3 -I analysis/denominators.py > analysis/denominators.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402  (sets READOUT strict)


def account(by, f, c):
    failed = noplant = same = kept = resc = own_read = own_read_resc = 0
    for d in by.values():
        none, right = d.get((None, "none")), d.get((f, "right"))
        if not none or not right or none[0] == "s":
            continue
        failed += 1
        r = d.get((f, c))
        if not r or not r[2]:
            noplant += 1
            continue
        if none[1] and r[2] == none[1]:
            same += 1
            continue
        kept += 1
        resc += right[0] == "s"
        if none[1]:
            own_read += 1
            own_read_resc += right[0] == "s"
    return failed, noplant, same, kept, resc, own_read, own_read_resc


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    for task, spec in ct.TASKS.items():
        data = {m: ct.load(task, m) for m in spec["models"]}
        for f in spec["fmts"]:
            gated = [m for m in spec["models"] if ct.gate(data[m], f) >= ct.GATE]
            print(f"=== {task} [{f}]: {len(gated)} gated models ({', '.join(gated)})")
            print(f"    {'plant':34s} {'failed':>7s} {'no plant':>9s} {'= own':>6s} {'kept':>6s} {'rescued':>8s} "
                  f"{'not':>6s} {'own read (rescued)':>19s}")
            for c in spec["plants"]:
                tot = [0] * 7
                for m in gated:
                    for j, x in enumerate(account(data[m], f, c)):
                        tot[j] += x
                failed, noplant, same, kept, resc, own_read, own_read_resc = tot
                assert failed == noplant + same + kept
                print(f"    {ct.NAMES[c]:34s} {failed:7d} {noplant:9d} {same:6d} {kept:6d} {resc:8d} {kept - resc:6d} "
                      f"{own_read:10d} ({own_read_resc})")
            print()


if __name__ == "__main__":
    main()
