import json
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from transformers import AutoTokenizer

PAPERS_DIR = Path(__file__).resolve().parents[1] / "resources" / "Corpus" / "Papers"
QUESTIONS_DIR = (
    Path(__file__).resolve().parents[1] / "resources" / "Corpus" / "Questions"
)
PAPER_PLOT_PATH = Path(__file__).resolve().parent / "paper_section_token_lengths.png"
EVIDENCE_PLOT_PATH = (
    Path(__file__).resolve().parent / "evidence_passage_token_lengths.png"
)
MODEL_NAME = "Qwen/Qwen3-Embedding-0.6B"


def token_length(tokenizer, text):
    return len(tokenizer.encode(text, add_special_tokens=False))


def plot_histogram(token_lengths, label, plot_path):
    if not token_lengths:
        print(f"No {label.lower()} found.")
        return

    median = float(np.median(token_lengths))
    percentile_90 = float(np.percentile(token_lengths, 90))
    figure, axes = plt.subplots(1, 2, figsize=(14, 5))
    for axis, log_scale, scale_name in (
        (axes[0], False, "linear count"),
        (axes[1], True, "log count"),
    ):
        axis.hist(token_lengths, bins="auto", log=log_scale, edgecolor="black")
        axis.axvline(median, color="red", linestyle="--", label=f"Median: {median:.0f}")
        axis.axvline(
            percentile_90,
            color="darkorange",
            linestyle=":",
            label=f"90th percentile: {percentile_90:.0f}",
        )
        axis.set_title(f"{label} token lengths ({scale_name})")
        axis.set_xlabel("Token length")
        axis.set_ylabel(f"Number of {label.lower()}")
        axis.grid(axis="y", alpha=0.25)
        axis.legend()

    figure.tight_layout()
    figure.savefig(plot_path, dpi=160)
    print(
        f"{label}: {len(token_lengths)} items; median={median:.0f}, 90th percentile={percentile_90:.0f} tokens."
    )
    print(f"Saved histogram to {plot_path}")


def collect_paper_token_lengths(tokenizer):
    token_lengths = []
    for path in sorted(PAPERS_DIR.rglob("*.json")):
        try:
            with path.open(encoding="utf-8") as paper_file:
                paper = json.load(paper_file)
        except (OSError, json.JSONDecodeError) as error:
            print(f"Could not read {path}: {error}")
            continue

        if not isinstance(paper, dict):
            continue

        for field in ("title", "abstract"):
            value = paper.get(field)
            if isinstance(value, str):
                length = token_length(tokenizer, value)
                if length:
                    token_lengths.append(length)

        sections = paper.get("text", [])
        if not isinstance(sections, list):
            continue
        for section in sections:
            if not isinstance(section, dict):
                continue
            paragraphs = section.get("paragraphs", [])
            if isinstance(paragraphs, list):
                body = "\n".join(
                    paragraph for paragraph in paragraphs if isinstance(paragraph, str)
                )
            elif isinstance(paragraphs, str):
                body = paragraphs
            else:
                body = ""
            length = token_length(tokenizer, body)
            if length:
                token_lengths.append(length)
    return token_lengths


def collect_evidence_token_lengths(tokenizer):
    token_lengths = []
    for path in sorted(QUESTIONS_DIR.rglob("*.json")):
        try:
            with path.open(encoding="utf-8") as question_file:
                question = json.load(question_file)
        except (OSError, json.JSONDecodeError) as error:
            print(f"Could not read {path}: {error}")
            continue

        evidence = question.get("evidence", []) if isinstance(question, dict) else []
        if not isinstance(evidence, list):
            continue
        for item in evidence:
            passages = item.get("passage", []) if isinstance(item, dict) else []
            if isinstance(passages, str):
                passages = [passages]
            if not isinstance(passages, list):
                continue
            for passage in passages:
                if isinstance(passage, str):
                    length = token_length(tokenizer, passage)
                    if length:
                        token_lengths.append(length)
    return token_lengths


def find_duplicate_section_headings():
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
            section["section"].strip()
            for section in sections
            if isinstance(section, dict)
            and isinstance(section.get("section"), str)
            and section["section"].strip()
        ]
        counts = Counter(heading.casefold() for heading in headings)
        duplicates = sorted(
            {heading for heading in headings if counts[heading.casefold()] > 1},
            key=str.casefold,
        )
        if duplicates:
            print(f"{path.name}: {', '.join(duplicates)}")


def main():
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, local_files_only=True)
    paper_token_lengths = collect_paper_token_lengths(tokenizer)
    evidence_token_lengths = collect_evidence_token_lengths(tokenizer)

    plot_histogram(paper_token_lengths, "Paper sections", PAPER_PLOT_PATH)
    plot_histogram(evidence_token_lengths, "Evidence passages", EVIDENCE_PLOT_PATH)
    # Uncomment to check paper text for repeated section headings.
    # find_duplicate_section_headings()
    plt.show()


if __name__ == "__main__":
    main()
