
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent

DOCS = BASE / "docs" if (BASE / "docs").exists() else BASE
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)


def words(text):
    stopwords = {
        "a", "an", "and", "are", "as", "at", "be",
        "before", "by", "for", "from", "in", "is",
        "it", "of", "on", "or", "the", "to", "what",
        "when", "where", "who", "with"
    }

    return [
        token for token in re.findall(r"\b[\w'-]+\b", text.lower())
        if token not in stopwords
    ]


def chunk_words(text, window=40, overlap=10):
    if window <= 0 or overlap < 0 or overlap >= window:
        raise ValueError("Invalid chunk settings")

    tokens = re.findall(r"\S+", text)
    step = window - overlap
    chunks = []

    for start in range(0, len(tokens), step):
        part = tokens[start:start + window]

        if not part:
            break

        chunks.append({
            "start_offset": start,
            "end_offset": start + len(part),
            "text": " ".join(part)
        })

        if start + window >= len(tokens):
            break

    return chunks


def embed(text):
    counts = Counter(words(text))

    norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0

    return {
        key: value / norm
        for key, value in sorted(counts.items())
    }


def cosine(a, b):
    if not a or not b:
        return 0.0

    return sum(value * b.get(key, 0.0)
               for key, value in a.items())


def load_txt_documents():
    docs = []

    for path in sorted(DOCS.glob("*.txt")):
        raw = path.read_text(encoding="utf-8")
        lines = raw.splitlines()

        source_id = next(
            (x.split(":", 1)[1].strip()
             for x in lines if x.lower().startswith("source id:")),
            path.stem.upper()
        )

        pub = next(
            (x.split(":", 1)[1].strip()
             for x in lines if x.lower().startswith("publication date:")),
            "unknown"
        )

        audience = next(
            (x.split(":", 1)[1].strip()
             for x in lines if x.lower().startswith("audience:")),
            "All"
        )

        body = "\n".join(lines[lines.index("") + 1:]) if "" in lines else raw

        docs.append({
            "filename": path.name,
            "source_id": source_id,
            "publication_date": pub,
            "allowed_audience": audience,
            "text": body,
            "page": None,
            "extraction_status": "success"
        })

    return docs


def build_store():
    records = []
    docs = load_txt_documents()

    for doc in docs:
        chunks = chunk_words(doc["text"], 40, 10)

        for item in chunks:
            records.append({
                "chunk_id": f'{doc["source_id"]}-{len(records) + 1:03d}',
                "filename": doc["filename"],
                "source_id": doc["source_id"],
                "page": doc["page"],
                "allowed_audience": doc["allowed_audience"],
                "start_offset": item["start_offset"],
                "end_offset": item["end_offset"],
                "text": item["text"],
                "embedding": embed(item["text"])
            })

    store_path = DATA / "vector_store.json"
    store_path.write_text(
        json.dumps(records, indent=2),
        encoding="utf-8"
    )

    with (DATA / "manifest.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "filename",
                "source_id",
                "publication_date",
                "allowed_audience",
                "extraction_status"
            ]
        )

        writer.writeheader()

        for doc in docs:
            writer.writerow({
                key: doc[key] for key in writer.fieldnames
            })

    return records


def retrieve(question, records, top_k=3, audience="Students"):
    qv = embed(question)

    eligible = [
        record for record in records
        if audience.lower() in record["allowed_audience"].lower()
        or "all" in record["allowed_audience"].lower()
        or "members" in record["allowed_audience"].lower()
    ]

    ranked = sorted(
        (
            (cosine(qv, record["embedding"]), record)
            for record in eligible
        ),
        key=lambda x: x[0],
        reverse=True
    )

    return [
        {"score": round(score, 4), **record}
        for score, record in ranked[:top_k]
        if score > 0
    ]


def answer(question, records):
    hits = retrieve(question, records)

    if not hits:
        return (
            "I could not find this information in the "
            "fictional knowledge base. Please contact "
            "the relevant office."
        ), []

    best = hits[0]

    response = (
        f'According to {best["source_id"]} '
        f'({best["filename"]}): {best["text"]}'
    )

    return response, hits


def pdf_extract(pdf_path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "Install dependencies using: "
            "python -m pip install -r requirements.txt"
        ) from exc

    reader = PdfReader(str(pdf_path))
    extracted = []

    for i, page in enumerate(reader.pages[:2], start=1):
        extracted.append(
            f"--- PAGE {i} ---\n{page.extract_text() or ''}"
        )

    out = DATA / "pdf_extraction.txt"

    out.write_text(
        "\n\n".join(extracted),
        encoding="utf-8"
    )

    return out, len(extracted)


def chunk_experiment():
    sample = " ".join(
        f"word{i}" for i in range(1, 101)
    )

    return chunk_words(sample, 40, 10)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--extract-pdf",
        action="store_true"
    )

    args = parser.parse_args()

    if args.extract_pdf:
        pdf_path = DATA / "sample_handbook.pdf"

        if not pdf_path.exists():
            pdf_path = BASE / "sample_handbook.pdf"

        if not pdf_path.exists():
            raise FileNotFoundError(
                "sample_handbook.pdf was not found"
            )

        path, count = pdf_extract(pdf_path)

        print(f"Extracted {count} pages to {path}")
        return

    records = build_store()

    print("Northstar College FAQ bot.")
    print("Ask a question or type 'exit'.")

    while True:
        question = input("You: ").strip()

        if question.lower() in {"exit", "quit"}:
            break

        response, hits = answer(question, records)

        print("Bot:", response)

        if hits:
            print(
                "Retrieved record:",
                json.dumps(
                    {
                        key: hits[0][key]
                        for key in [
                            "source_id",
                            "filename",
                            "page",
                            "score"
                        ]
                    },
                    indent=2
                )
            )


if __name__ == "__main__":
    main()
