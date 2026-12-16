"""Run python -m eval.import_workbook completed.xlsx frozen.json with openpyxl."""

import argparse
import json
from pathlib import Path

from openpyxl import load_workbook

from eval.blind import digest, freeze


def convert(source, dest):
    workbook = load_workbook(source, read_only=True, data_only=True)
    try:
        sheet = workbook["Queries first"]
        author = str(sheet["B3"].value or "").strip()
        judge = str(sheet["B4"].value or "").strip()
        queries = {
            str(slot): str(term).strip()
            for slot, term in sheet.iter_rows(
                min_row=6, max_row=15, max_col=2, values_only=True
            )
            if str(term or "").strip()
        }
        rows = (
            (slot, job, grade)
            for slot, _, grade, job, *_ in workbook["Ratings"].iter_rows(
                min_row=4, values_only=True
            )
        )
        frozen = freeze(queries, rows, author, judge)
        frozen["workbook_sha256"] = digest(source)
        with dest.open("x", encoding="utf-8") as output:
            json.dump(frozen, output, indent=2, ensure_ascii=False)
    finally:
        workbook.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    convert(args.source, args.destination)
