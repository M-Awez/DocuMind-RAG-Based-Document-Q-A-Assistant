"""Read each document in data/ and build its own search index in db/."""
import hashlib
import json
import re
from pathlib import Path

import faiss
import numpy as np
import pymupdf
from sentence_transformers import SentenceTransformer

from log_code import ROOT, setup_logging

logger = setup_logging("developer")
EMBEDDING = "sentence-transformers/all-MiniLM-L6-v2"


class DocumentReader:
    def __init__(self, tokenizer, chunk_size=160, overlap=30):
        if not 0 <= overlap < chunk_size <= 250:
            raise ValueError("Use 0 <= overlap < chunk_size <= 250.")
        self.tokenizer = tokenizer
        self.chunk_size = chunk_size
        self.step = chunk_size - overlap

    def split_text(self, text):
        # Offsets are the start and end character numbers for each token.
        positions = self.tokenizer(
            text, add_special_tokens=False, return_offsets_mapping=True,
            truncation=False, verbose=False
        )["offset_mapping"]
        for start in range(0, len(positions), self.step):
            end = min(start + self.chunk_size, len(positions))
            yield text[positions[start][0]:positions[end - 1][1]]
            if end == len(positions):
                break

    def sections(self, name, data):
        if name.lower().endswith(".txt"):
            text = data.decode("utf-8-sig").strip()
            for number, para in enumerate(re.split(r"\n\s*\n", text), 1):
                yield "paragraph", number, para
        elif name.lower().endswith(".pdf"):
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise ValueError("Unlock the PDF before uploading it.")
                for number, page in enumerate(pdf, 1):
                    lines = page.get_text("text", sort=True).strip().splitlines()
                    # A printed page counter such as 01 / 08 can look like a date.
                    # Ignore it at the top or bottom when it matches this PDF.
                    counter = rf"(?:.*\s{{3,}})?(?:page\s*)?0*{number}\s*(?:/|of)\s*0*{len(pdf)}"
                    if lines:
                        for edge in (0, -1):
                            if re.fullmatch(counter, lines[edge].strip(), re.IGNORECASE):
                                lines[edge] = ""
                    yield "page", number, "\n".join(lines)
        else:
            raise ValueError("Choose a PDF or a UTF-8 TXT file.")

    def read(self, name, data):
        chunks = []
        for kind, number, text in self.sections(name, data):
            text = " ".join(text.split())
            if not text:
                logger.warning("Skipped empty %s %d.", kind, number)
                continue
            for piece in self.split_text(text):
                chunks.append({"file": name, "kind": kind, "number": number, "text": piece})
        if not chunks:
            raise ValueError("No readable text. Scanned pages need OCR first.")
        logger.info("Read %d passages.", len(chunks))
        return chunks


class DocumentStore:
    def __init__(self, root=ROOT, encoder=None):
        self.data = Path(root) / "data"
        self.db = Path(root) / "db"
        self.data.mkdir(parents=True, exist_ok=True)
        self.db.mkdir(parents=True, exist_ok=True)
        self.encoder = encoder if encoder is not None else SentenceTransformer(EMBEDDING)
        self.reader = DocumentReader(self.encoder.tokenizer)

    def build(self, name, data):
        folder = self.db / (name + " database")
        metadata = folder / "chunks.json"
        vectors = folder / "index.faiss"
        # Reuse the database only when the file and chunk settings are unchanged.
        settings = [2, EMBEDDING, self.reader.chunk_size, self.reader.step,
                    hashlib.sha256(data).hexdigest()]
        if metadata.exists() and vectors.exists():
            try:
                saved = json.loads(metadata.read_text(encoding="utf-8"))
                if saved["settings"] == settings:
                    index = faiss.read_index(str(vectors))
                    if index.ntotal == len(saved["chunks"]):
                        logger.info("Loaded a saved index with %d passages.", index.ntotal)
                        return saved["chunks"], index
            except (OSError, RuntimeError, KeyError, TypeError, ValueError):
                logger.warning("Saved index unavailable. Rebuilding it.")

        chunks = self.reader.read(name, data)
        texts = [c["text"] for c in chunks]
        values = self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        index = faiss.IndexFlatIP(values.shape[1])
        index.add(np.ascontiguousarray(values, dtype="float32"))

        folder.mkdir(exist_ok=True)
        faiss.write_index(index, str(vectors))
        saved = {"settings": settings, "chunks": chunks}
        metadata.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved an index with %d vectors.", index.ntotal)
        return chunks, index

    def load_all(self):
        documents = {}
        for path in sorted(self.data.iterdir()):
            if path.is_file() and path.suffix.lower() in (".pdf", ".txt"):
                try:
                    documents[path.name] = self.build(path.name, path.read_bytes())
                except (ValueError, RuntimeError, OSError) as error:
                    logger.error("Skipped a document (%s).", type(error).__name__)
        logger.info("%d documents ready.", len(documents))
        return documents


if __name__ == "__main__":
    store = DocumentStore()
    store.load_all()
