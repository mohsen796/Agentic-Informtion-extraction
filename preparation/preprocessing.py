import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_DIR = ROOT / "resources" / "Corpus" / "Questions"
PAPERS_DIR = ROOT / "resources" / "Corpus" / "Papers"


def normalize_name(name):
    """Normalize a paper identifier or filename for matching."""
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def find_paper(question_path, evidence, paper_paths):
    identifiers = []
    if evidence.get("paper_id"):
        identifiers.append(evidence["paper_id"])
    identifiers.append(question_path.stem.removesuffix("_2"))
    identifiers = [normalize_name(name) for name in identifiers]

    for identifier in identifiers:
        exact_matches = [p for p in paper_paths if normalize_name(p.stem) == identifier]
        if exact_matches:
            return exact_matches[0]

    # Corpus filenames and paper_id values are sometimes truncated at different points.
    for identifier in identifiers:
        candidates = []
        for paper_path in paper_paths:
            paper_name = normalize_name(paper_path.stem)
            if paper_name.startswith(identifier) or identifier.startswith(paper_name):
                candidates.append((min(len(paper_name), len(identifier)), paper_path))
        if candidates:
            return max(candidates, key=lambda candidate: candidate[0])[1]
    return None


def add_evidence_span(evidence, paper):
    sections = paper.get("text", [])
    if paper.get("title"):
        sections = [{"section": "Title", "paragraphs": [paper["title"]]}] + sections
    if paper.get("abstract"):
        sections.insert(1 if paper.get("title") else 0, {
            "section": "Abstract",
            "paragraphs": [paper["abstract"]],
        })

    passage = evidence.get("passage", "")
    section_name = evidence.get("section")
    matching_sections = [
        section for section in sections if section.get("section") == section_name
    ]
    matching_sections += [
        section for section in sections if section not in matching_sections
    ]

    match = None
    for section in matching_sections:
        section_text = "\n\n".join(section.get("paragraphs", []))
        start = section_text.find(passage) if passage else -1
        if start >= 0:
            match = (
                section.get("section"),
                section_text,
                start,
                start + len(passage),
            )
            break

    if match is None:
        evidence.pop("section_text", None)
        evidence.pop("span", None)
        return False

    section_name, section_text, start, end = match
    evidence["section"] = section_name
    evidence["section_text"] = section_text
    evidence["span"] = {"start": start, "end": end}
    return True


def question_type_folder(question):
    question_type = str(question.get("question_type") or "unknown").lower()
    folder = re.sub(r"[^a-z0-9_-]+", "_", question_type).strip("_")
    return folder or "unknown"


def process_split(split):
    question_dir = QUESTIONS_DIR / split
    paper_dir = PAPERS_DIR / split
    paper_paths = list(paper_dir.glob("*.json"))

    for question_path in sorted(question_dir.rglob("*.json")):
        try:
            question = json.loads(question_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(question_path.name)
            continue
        unmatched = False
        paper_cache = {}
        for evidence in question.get("evidence", []):
            if evidence.get("section") is None:
                print(f"{question_path.name}: paper_id={evidence.get('paper_id')}")

            paper_path = find_paper(question_path, evidence, paper_paths)
            if paper_path is None:
                unmatched = True
                continue
            if paper_path not in paper_cache:
                paper_cache[paper_path] = json.loads(
                    paper_path.read_text(encoding="utf-8")
                )
            if not add_evidence_span(evidence, paper_cache[paper_path]):
                unmatched = True

        if unmatched:
            print(question_path.name)
        question_path.write_text(
            json.dumps(question, ensure_ascii=False, indent=4) + "\n",
            encoding="utf-8",
        )

        destination_dir = question_dir / question_type_folder(question)
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / question_path.name
        if destination != question_path:
            if destination.exists():
                print(f"Cannot move {question_path.name}: destination already exists")
            else:
                question_path.rename(destination)


if __name__ == "__main__":
    for split_name in ("dev", "test"):
        process_split(split_name)
