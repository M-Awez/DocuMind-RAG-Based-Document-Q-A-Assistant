"""Read each document and prepare small passages for keyword search."""
import re
from pathlib import Path

import pymupdf

from log_code import ROOT, setup_logging

logger = setup_logging("developer")


class DocumentReader:
    def __init__(self, chunk_size=160, overlap=30):
        if not 0 <= overlap < chunk_size <= 250:
            raise ValueError("Use 0 <= overlap < chunk_size <= 250.")
        self.chunk_size = chunk_size
        self.step = chunk_size - overlap

    def split_text(self, text):
        positions = [m.span() for m in re.finditer(r"\S+", text)]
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
                if len(pdf) > 60:
                    raise ValueError("Use a PDF with at most 60 pages.")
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
            if len(text) > 200_000:
                raise ValueError("This page or paragraph is too long for the demo.")
            text = " ".join(text.split())
            if not text:
                logger.warning("Skipped empty %s %d.", kind, number)
                continue
            for piece in self.split_text(text):
                if len(chunks) >= 100 or len(piece) > 4000:
                    raise ValueError("This file is too long for the demo.")
                chunks.append({"file": name, "kind": kind, "number": number, "text": piece})
        if not chunks:
            raise ValueError("No readable text. Scanned pages need OCR first.")
        logger.info("Read %d passages.", len(chunks))
        return chunks


class DocumentStore:
    def __init__(self, root=ROOT):
        self.data = Path(root) / "data"
        self.data.mkdir(parents=True, exist_ok=True)
        self.reader = DocumentReader()

    def build(self, name, data):
        return self.reader.read(name, data)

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
