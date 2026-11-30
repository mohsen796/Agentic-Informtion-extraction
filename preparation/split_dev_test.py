"""Create reproducible dev/test copies of questions and analyzed papers."""

from __future__ import annotations

import json
import random
import re
import shutil
import unicodedata
from collections import defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
QUESTION_SOURCE = PROJECT_ROOT / "resources" / "questions" / "split"
PAPER_SOURCE = PROJECT_ROOT / "resources" / "analyzed_papers"
SEED = 42


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def question_paper_ids(record: dict) -> set[str]:
    ids = {str(record["paper_id"])} if record.get("paper_id") else set()
    ids.update(
        str(item["paper_id"])
        for item in (record.get("evidence") or [])
        if isinstance(item, dict) and item.get("paper_id")
    )
    return ids


def split_data() -> None:
    rng = random.Random(SEED)
    question_files = sorted(QUESTION_SOURCE.glob("*.json"))
    paper_files = sorted(PAPER_SOURCE.glob("*.json"))
    paper_names = {path: normalize(path.stem) for path in paper_files}

    parent = list(range(len(question_files)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    question_records = [
        json.loads(path.read_text(encoding="utf-8")) for path in question_files
    ]
    question_ids = [question_paper_ids(record) for record in question_records]
    id_owner: dict[str, int] = {}
    paper_owner: dict[Path, int] = {}
    matches_by_id: dict[str, list[Path]] = {}

    for index, ids in enumerate(question_ids):
        for paper_id in ids:
            if paper_id in id_owner:
                union(index, id_owner[paper_id])
            else:
                id_owner[paper_id] = index

            key = normalize(paper_id)
            matches = [
                path
                for path in paper_files
                if paper_names[path] == key or paper_names[path].startswith(key)
            ]
            if not matches:
                raise ValueError(f"No analyzed paper matches paper_id {paper_id!r}")
            matches_by_id[paper_id] = matches
            for path in matches:
                if path in paper_owner:
                    union(index, paper_owner[path])
                else:
                    paper_owner[path] = index

    groups: dict[int, list[int]] = defaultdict(list)
    for index in range(len(question_files)):
        groups[find(index)].append(index)

    question_groups = list(groups.values())
    rng.shuffle(question_groups)
    question_groups.sort(key=len, reverse=True)
    question_side: dict[int, str] = {}
    question_counts = {"dev": 0, "test": 0}
    for group in question_groups:
        if question_counts["dev"] == question_counts["test"]:
            side = rng.choice(("dev", "test"))
        else:
            side = min(question_counts, key=question_counts.get)
        question_counts[side] += len(group)
        for index in group:
            question_side[index] = side

    id_side = {
        paper_id: question_side[index]
        for index, ids in enumerate(question_ids)
        for paper_id in ids
    }
    paper_side: dict[Path, str] = {}
    for paper_id, side in id_side.items():
        for path in matches_by_id[paper_id]:
            previous = paper_side.setdefault(path, side)
            if previous != side:
                raise ValueError(f"Paper {path.name!r} maps to both splits")

    unrelated_papers = [path for path in paper_files if path not in paper_side]
    rng.shuffle(unrelated_papers)
    midpoint = (len(unrelated_papers) + 1) // 2
    for index, path in enumerate(unrelated_papers):
        paper_side[path] = "dev" if index < midpoint else "test"

    for side in ("dev", "test"):
        question_output = PROJECT_ROOT / "resources" / "questions" / side
        paper_output = PAPER_SOURCE / side
        question_output.mkdir(parents=True, exist_ok=True)
        paper_output.mkdir(parents=True, exist_ok=True)
        for index, path in enumerate(question_files):
            if question_side[index] == side:
                shutil.copy2(path, question_output / path.name)
        for path, assigned_side in paper_side.items():
            if assigned_side == side:
                shutil.copy2(path, paper_output / path.name)

    print(f"Seed: {SEED}")
    print(f"Questions: dev={question_counts['dev']}, test={question_counts['test']}")
    print(
        "Unreferenced papers: "
        f"dev={sum(paper_side[p] == 'dev' for p in unrelated_papers)}, "
        f"test={sum(paper_side[p] == 'test' for p in unrelated_papers)}"
    )


if __name__ == "__main__":
    split_data()
