import json
from collections import Counter
from pathlib import Path


PAPERS_DIR = Path(__file__).resolve().parents[1] / "resources" / "Corpus" / "Papers"


def main():
    papers_updated = 0
    for path in sorted(PAPERS_DIR.rglob("*.json")):
        try:
            with path.open(encoding="utf-8") as paper_file:
                paper = json.load(paper_file)
        except (OSError, json.JSONDecodeError) as error:
            print(f"Could not read {path}: {error}")
            continue

        sections = paper.get("text", []) if isinstance(paper, dict) else []
        if not isinstance(sections, list):
            continue

        headings = [
            section.get("section", "").strip()
            if isinstance(section, dict) and isinstance(section.get("section", ""), str)
            else None
            for section in sections
        ]
        counts = Counter(heading.casefold() for heading in headings if heading)
        if not any(count > 1 for count in counts.values()):
            continue

        used = {
            heading.casefold()
            for heading in headings
            if heading and counts[heading.casefold()] == 1
        }
        occurrence_counts = Counter()
        changes = []
        for section, heading in zip(sections, headings):
            if not heading or counts[heading.casefold()] < 2:
                continue
            occurrence_counts[heading.casefold()] += 1
            number = occurrence_counts[heading.casefold()]
            new_heading = f"{heading} {number}"
            while new_heading.casefold() in used:
                number += 1
                new_heading = f"{heading} {number}"
            used.add(new_heading.casefold())
            section["section"] = new_heading
            changes.append(new_heading)

        with path.open("w", encoding="utf-8") as paper_file:
            json.dump(paper, paper_file, ensure_ascii=False, indent=2)
            paper_file.write("\n")
        papers_updated += 1
        print(path.name)
        print("\n".join(changes))
        print("-" * 40)

    print(f"Papers updated with unique section headings: {papers_updated}")


if __name__ == "__main__":
    main()
