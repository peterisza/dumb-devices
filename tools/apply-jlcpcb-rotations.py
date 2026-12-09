"""Apply confirmed top-side JLCPCB rotations to a Fabrication Toolkit export."""

import argparse
import csv
from decimal import Decimal
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        return reader.fieldnames, list(reader)


def wrap(angle):
    return (angle % 360 + 360) % 360


def same_angle(left, right):
    # KiCad's raw CSV rounds angles to six decimal places.
    return abs(wrap(left - right + 180) - 180) <= Decimal("0.000001")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, help="KiCad board used for the export")
    parser.add_argument("output", type=Path, help="new corrected placement CSV")
    parser.add_argument("--kicad-cli", default="kicad-cli", help="path to kicad-cli")
    args = parser.parse_args()

    production = args.board.parent / "production"
    _, bom = read_csv(production / "bom.csv")
    fields, placements = read_csv(production / "positions.csv")
    _, rules = read_csv(Path(__file__).with_name("jlcpcb-rotations.csv"))
    corrections = {
        (row["lcsc"], row["footprint"]): (
            Decimal(row["toolkit_offset_ccw"]),
            Decimal(row["correction_ccw"]),
        )
        for row in rules
    }
    parts = {
        ref.strip(): (row["LCSC Part #"], row["Footprint"])
        for row in bom
        for ref in row["Designator"].split(",")
    }

    with TemporaryDirectory() as temporary:
        raw_path = Path(temporary) / "raw.csv"
        subprocess.run(
            [args.kicad_cli, "pcb", "export", "pos", "--format", "csv",
             "--units", "mm", "--output", str(raw_path), str(args.board)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        _, raw_placements = read_csv(raw_path)
    raw_by_ref = {row["Ref"]: row for row in raw_placements}

    for row in placements:
        ref = row["Designator"]
        part = parts.get(ref)
        if row["Layer"].lower() != "top" or part not in corrections:
            continue
        raw = raw_by_ref.get(ref)
        if raw is None or raw["Package"] != part[1] or raw["Side"] != "top":
            parser.error(f"{ref} does not match the KiCad board. Regenerate the export.")
        toolkit_offset, correction = corrections[part]
        baseline = wrap(Decimal(raw["Rot"]) + toolkit_offset)
        target = wrap(baseline + correction)
        current = wrap(Decimal(row["Rotation"]))
        if same_angle(current, target):
            continue
        if not same_angle(current, baseline):
            parser.error(f"{ref} is at {current:g}°, expected {baseline:g}° or {target:g}°.")
        print(f"{ref} ({part[0]}): {current:g}° -> {target:g}°")
        row["Rotation"] = format(target.normalize(), "f")

    with args.output.open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(placements)


if __name__ == "__main__":
    main()
