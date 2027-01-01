from __future__ import annotations
import argparse, csv, json, math, re
from pathlib import Path
from collections import Counter

BASE = Path(__file__).resolve().parent
DOCS = BASE / "docs"
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)

def words(text):
    stopwords = {"a", "an", "and", "are", "as", "at", "be", "before", "by", "for",
                 "from", "in", "is", "it", "of", "on", "or", "the", "to", "what",
                 "when", "where", "who", "with"}
    return [token for token in re.findall(r"\b[\w'-]+\b", text.lower())
            if token not in stopwords]

def chunk_words(text, window=40, overlap=10):
    if window <= 0 or overlap < 0 or overlap >= window:
        raise ValueError("window must be positive and 0 <= overlap < window")
    tokens = re.findall(r"\S+", text)
    step = window - overlap
    chunks = []
    for start in range(0, len(tokens), step):
        part = tokens[start:start + window]
        if not part:
            break
        chunks.append({"start_offset": start, "end_offset": start + len(part), "text": " ".join(part)})
        if start + window >= len(tokens):
            break
    return chunks

def embed(text):
    # Transparent local bag-of-words vector; sorted keys make output deterministic.
    counts = Counter(words(text))
    norm = math.sqrt(sum(v*v for v in counts.values())) or 1.0
    return {k: v/norm for k, v in sorted(counts.items())}

def cosine(a, b):
    if not a or not b:
        return 0.0
    return sum(v * b.get(k, 0.0) for k, v in a.items())

def load_txt_documents():
    docs = []
    for path in sorted(DOCS.glob("*.txt")):
        raw = path.read_text(encoding="utf-8")
        lines = raw.splitlines()
        source_id = next((x.split(":",1)[1].strip() for x in lines if x.startswith("Source ID:")), path.stem.upper())
        pub = next((x.split(":",1)[1].strip() for x in lines if x.startswith("Publication date:")), "unknown")
        audience = next((x.split(":",1)[1].strip() for x in lines if x.startswith("Audience:")), "unspecified")
        body = "\n".join(lines[lines.index("")+1:]) if "" in lines else raw
        docs.append({"filename": path.name, "source_id": source_id, "publication_date": pub,
                     "allowed_audience": audience, "text": body, "page": None, "extraction_status": "success"})
    return docs

def build_store():
    records = []
    for doc in load_txt_documents():
        tokens = re.findall(r"\S+", doc["text"])
        for item in chunk_words(doc["text"], 80, 15):
            records.append({"chunk_id": f'{doc["source_id"]}-{len(records)+1:03d}',
                "filename": doc["filename"], "source_id": doc["source_id"], "page": doc["page"],
                "allowed_audience": doc["allowed_audience"], "start_offset": item["start_offset"],
                "end_offset": item["end_offset"], "text": item["text"], "embedding": embed(item["text"])})
    (DATA / "vector_store.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    with (DATA / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["filename","source_id","publication_date","allowed_audience","extraction_status"])
        writer.writeheader()
        for d in load_txt_documents():
            writer.writerow({k:d[k] for k in writer.fieldnames})
    return records

def retrieve(question, records, top_k=3, audience="Students"):
    qv = embed(question)
    eligible = [r for r in records if audience.lower() in r["allowed_audience"].lower() or "all" in r["allowed_audience"].lower()]
    ranked = sorted(((cosine(qv, r["embedding"]), r) for r in eligible), key=lambda x:x[0], reverse=True)
    return [{"score": round(score, 4), **record} for score, record in ranked[:top_k] if score > 0]

def answer(question, records):
    hits = retrieve(question, records)
    if not hits:
        return "I could not find this information in the fictional knowledge base. Please contact the relevant college office.", []
    # Return the most relevant source passage; do not invent missing policy details.
    best = hits[0]
    return f"According to {best['source_id']} ({best['filename']}): {best['text']}", hits

def pdf_extract(pdf_path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install dependencies with: python -m pip install -r requirements.txt") from exc
    reader = PdfReader(str(pdf_path))
    extracted = []
    for i, page in enumerate(reader.pages[:2], start=1):
        extracted.append(f"--- PAGE {i} ---\n{page.extract_text() or ''}")
    DATA.mkdir(exist_ok=True)
    out = DATA / "pdf_extraction.txt"
    out.write_text("\n\n".join(extracted), encoding="utf-8")
    return out, len(extracted)

def chunk_experiment():
    sample = ("One two three four five six seven eight nine ten. " * 10).strip()
    # Exactly 100 whitespace-separated words for reproducible offsets.
    sample = " ".join(f"word{i}" for i in range(1, 101))
    chunks = chunk_words(sample, 40, 10)
    return chunks

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-pdf", action="store_true")
    args = parser.parse_args()
    if args.extract_pdf:
        path, count = pdf_extract(DATA / "sample_handbook.pdf")
        print(f"Extracted {count} pages to {path}")
        return
    records = build_store()
    print("Northstar College FAQ bot. Ask a question or type 'exit'.")
    while True:
        q = input("You: ").strip()
        if q.lower() in {"exit", "quit"}:
            break
        response, hits = answer(q, records)
        print("Bot:", response)
        if hits:
            print("Retrieved record:", json.dumps({k:hits[0][k] for k in ["source_id","filename","page","score"]}, indent=2))

if __name__ == "__main__":
    main()
