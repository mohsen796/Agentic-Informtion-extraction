"""Split concatenated question records into one JSON file per record."""

from __future__ import annotations

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_FILE = PROJECT_ROOT / "resources" / "questions" / "1.json"
OUTPUT_DIR = PROJECT_ROOT / "resources" / "questions" / "split"


def read_records(path: Path) -> list[dict]:
    """Read concatenated JSON objects, skipping malformed records when possible."""
    content = path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    records = []
    position = 0

    while position < len(content):
        while position < len(content) and content[position].isspace():
            position += 1
        if position == len(content):
            break
        try:
            record, position = decoder.raw_decode(content, position)
        except json.JSONDecodeError as e:
            # Records are concatenated, so the next root object follows a closing
            # brace. Nested evidence objects are separated by commas and won't
            # match this boundary.
            boundary = re.search(r"}\s*{", content[position + 1 :])
            if boundary is None:
                print(f"Skipping malformed record near character {position}; no later record found")
                break
            next_position = position + 1 + boundary.end() - 1
            print(
                f"Skipping malformed record near character {position}; "
                f"resuming near character {next_position}"
            )
            position = next_position
            continue
        if not isinstance(record, dict):
            print(f"Skipping non-object JSON value ending near character {position}")
            continue
        records.append(record)

    return records


def paper_id_for(record: dict) -> str | None:
    """Return a top-level or evidence paper_id, if one is available."""
    top_level_id = record.get("paper_id")
    if top_level_id:
        paper_id = str(top_level_id).strip()
        safe_id = re.sub(r"[^\w.-]+", "_", paper_id, flags=re.UNICODE)
        safe_id = safe_id.strip("._")
        if safe_id:
            return safe_id

    evidence = record.get("evidence")
    if not isinstance(evidence, list):
        raise ValueError("Record is missing an evidence list")

    for item in evidence:
        if isinstance(item, dict) and item.get("paper_id"):
            paper_id = str(item["paper_id"]).strip()
            safe_id = re.sub(r"[^\w.-]+", "_", paper_id, flags=re.UNICODE)
            safe_id = safe_id.strip("._")
            if safe_id:
                return safe_id

    return None


def split_records(input_path: Path, output_dir: Path) -> int:
    """Write each record to its own paper_id-named JSON file."""
    records = read_records(input_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    name_counts: dict[str, int] = {}

    for index, record in enumerate(records, start=1):
        paper_id = paper_id_for(record) or f"question_{index}"
        name_counts[paper_id] = name_counts.get(paper_id, 0) + 1
        suffix = "" if name_counts[paper_id] == 1 else f"_{name_counts[paper_id]}"
        destination = output_dir / f"{paper_id}{suffix}.json"
        destination.write_text(
            json.dumps(record, ensure_ascii=False, indent=4) + "\n",
            encoding="utf-8",
        )

    return len(records)


def main() -> None:
    count = split_records(INPUT_FILE, OUTPUT_DIR)
    print(f"Wrote {count} records to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
