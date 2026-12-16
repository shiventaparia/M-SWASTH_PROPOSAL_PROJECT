"""Compare paired single-leg hinge readings offline. Angles are in degrees."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean

TARGETS = (0, 30, 60, 90)
FIELDS = (
    "rig_id", "pair_id", "mount_operator", "reader", "target_deg", "stage", "reference_deg", "device_deg",
)


def load(path):
    groups = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("Use the columns and order in readings-template.csv.")
        for row in reader:
            rig, pair, mount, observer = (row[key].strip() for key in FIELDS[:4])
            if not all((rig, pair, mount, observer)) or mount == observer:
                raise ValueError(f"Line {reader.line_num}: identify two distinct operators.")
            target = int(row["target_deg"])
            stage = row["stage"].strip()
            reference, device = (float(row[key]) for key in FIELDS[-2:])
            if target not in TARGETS or stage not in ("before", "after") or not all(map(math.isfinite, (reference, device))):
                raise ValueError(f"Line {reader.line_num}: invalid target, stage or angle.")
            records = groups.setdefault((rig, pair), {})
            key = (target, stage)
            if key in records:
                raise ValueError(f"Line {reader.line_num}: duplicate target and stage.")
            records[key] = (mount, observer, reference, device)
    if not groups:
        raise ValueError("No readings.")
    return groups


def evaluate(groups):
    rows = []
    expected = {(target, stage) for target in TARGETS for stage in ("before", "after")}
    for (rig, pair), records in sorted(groups.items()):
        if records.keys() != expected:
            raise ValueError(f"Incomplete pair {rig}/{pair}. Record both stages at all four targets.")
        roles = {(value[0], value[1]) for value in records.values()}
        if len(roles) != 1:
            raise ValueError(f"Operator roles changed within pair {rig}/{pair}.")
        mount, reader = roles.pop()
        for target in TARGETS:
            _, _, r0, d0 = records[target, "before"]
            _, _, r1, d1 = records[target, "after"]
            e0, e1 = d0 - r0, d1 - r1
            rows.append(dict(rig_id=rig, pair_id=pair, mount_operator=mount, reader=reader,
                             target_deg=target, reference_before_deg=r0, device_before_deg=d0,
                             reference_after_deg=r1, device_after_deg=d1,
                             signed_error_before_deg=e0, signed_error_after_deg=e1,
                             reference_change_deg=r1-r0, device_change_deg=d1-d0,
                             paired_error_change_deg=e1-e0, absolute_error_change_deg=abs(e1)-abs(e0)))

    def metrics(items):
        before, after = ([r[f"signed_error_{stage}_deg"] for r in items] for stage in ("before", "after"))
        return dict(paired_targets=len(items), mean_signed_before_deg=mean(before),
                    mean_signed_after_deg=mean(after), mae_before_deg=mean(map(abs, before)),
                    mae_after_deg=mean(map(abs, after)),
                    mean_paired_error_change_deg=mean(r["paired_error_change_deg"] for r in items),
                    mean_absolute_paired_error_change_deg=mean(abs(r["paired_error_change_deg"]) for r in items))

    return dict(pairs=len(groups), aggregate=metrics(rows),
                by_target={str(t): metrics([row for row in rows if row["target_deg"] == t]) for t in TARGETS},
                by_rig_and_mount_operator=[
                    dict(rig_id=rig, mount_operator=op,
                         **metrics([r for r in rows if r["rig_id"] == rig and r["mount_operator"] == op]))
                    for rig, op in sorted({(r["rig_id"], r["mount_operator"]) for r in rows})],
                readings=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, help="Save summary JSON to a new local file")
    args = parser.parse_args()
    try:
        output = json.dumps(evaluate(load(args.input)), indent=2, allow_nan=False) + "\n"
        if args.out:
            with args.out.open("x", encoding="utf-8") as stream:
                stream.write(output)
        else:
            print(output, end="")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
