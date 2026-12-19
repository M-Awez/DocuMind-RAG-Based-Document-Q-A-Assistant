"""Search the selected documents, generate an answer and check its source."""
import os
import re

from collections import Counter
from math import log
from dotenv import load_dotenv
from werkzeug.utils import secure_filename

from developer import DocumentStore
from log_code import ROOT, setup_logging

logger = setup_logging("rag")
load_dotenv(ROOT / ".env")
NO_ANSWER = "I couldn't verify an answer in the selected documents."


class SectionReader:
    """Read a named section from the original file, before it is split into chunks."""

    # Each group lists different headings used for the same section.
    groups = {
        "professional summary": ("professional summary", "summary", "profile summary",
                                 "career summary", "professional profile", "about me",
                                 "executive summary", "personal profile", "profile"),
        "technical skills": ("technical skills", "skills", "key skills", "core competencies",
                             "technical expertise", "skills and tools"),
        "experience": ("experience", "professional experience", "work experience",
                       "employment history", "work history", "internship experience"),
        "projects": ("projects", "academic projects", "personal projects", "key projects"),
        "education": ("education", "academic background", "educational qualifications"),
        "certifications": ("certifications", "certificates", "licenses and certifications"),
        "objective": ("objective", "career objective", "professional objective"),
    }
    aliases = {alias: group for group, labels in groups.items() for alias in labels}
    boundaries = {"achievements", "awards", "languages", "interests", "hobbies",
                  "declaration", "references", "training", "publications", "volunteering",
                  "contact", "personal details", "internships", "additional information",
                  "soft skills", "strengths", "positions of responsibility"}

    @classmethod
    def requested(cls, question):
        # Match whole section requests only. Ordinary questions still use RAG.
        text = " ".join(question.casefold().split()).strip(" .?!:\"'")
        text = re.sub(r"^(?:(?:can|could|would) you )?(?:please )?", "", text)
        text = re.sub(r"^(?:extract|show|list|display|copy|get|give|read|print|"
                      r"what is|what are|what's|provide)(?: me)? ", "", text)
        text = re.sub(r"^(?:the |my |his |her |their |candidate's )+", "", text)
        text = re.sub(r" (?:from|of|in|on) (?:(?:the|my|this|uploaded|selected) )*"
                      r"(?:resume|résumé|cv|file|document|pdf)$", "", text)
        text = re.sub(r" section$", "", text)
        return cls.aliases.get(text)

    @classmethod
    def heading(cls, line):
        # Accept separate headings and inline headings like "Summary: Engineer ...".
        clean = line.strip(" #*_•|")
        parts = re.split(r"\s*[:：]\s*|\s+[–—-]\s+", clean, maxsplit=1)
        label = parts[0].strip().casefold().replace("&", "and")
        if label in cls.aliases or label in cls.boundaries:
            return cls.aliases.get(label, label), parts[0], parts[1] if len(parts) > 1 else ""
        # A short, standalone capitalized heading can mark the next section.
        if len(parts) == 1 and clean.isupper() and 2 <= len(clean.split()) <= 6:
            if re.fullmatch(r"[A-Z &/–-]+", clean):
                return "other", clean, ""
        return None

    @classmethod
    def extract(cls, store, name, wanted):
        path = store.data / name
        original = path.read_bytes()
        title, body, first, last = "", [], None, None
        for kind, number, text in store.reader.sections(name, original):
            for raw in text.splitlines():
                line = " ".join(raw.split())
                if not line:
                    continue
                header = cls.heading(line)
                if header:
                    group, label, inline = header
                    if title and group != wanted:
                        break
                    if group == wanted:
                        title = label
                        line = inline
                    else:
                        continue
                if title and line:
                    if first is None:
                        first = number
                    last = number
                    body.append(line)
            else:
                continue
            break

        if not body:
            return None
        location = f"{kind} {first}" if first == last else f"{kind}s {first}–{last}"
        # Rejoin wrapped lines without inventing or paraphrasing any words.
        answer = (" " if wanted == "professional summary" else "\n").join(body)
        return {"answer": answer, "file": name, "location": location,
                "evidence": title, "section": title}

    @classmethod
    def find(cls, store, documents, filename, wanted):
        if filename and filename not in documents:
            raise ValueError("Choose an available document.")
        found = None
        for name in ([filename] if filename else documents):
            try:
                result = cls.extract(store, name, wanted)
            except (OSError, RuntimeError, ValueError) as error:
                logger.warning("Section reading failed (%s).", type(error).__name__)
                if filename:
                    raise ValueError("Could not read the original. Check the file in data/.") from None
                continue
            if result:
                if found:
                    raise ValueError("Several files contain this section. Select one document.")
                found = result
        if not found:
            logger.info("No readable matching section.")
            return {"answer": f"I couldn't find a readable {wanted} section. "
                              "Check the heading or try a PDF with selectable text.",
                    "file": "", "location": "", "evidence": ""}
        logger.info("Extracted a section from %s.", found["location"])
        return found


class Retriever:
    """Calculate BM25 on demand so idle visitors keep no separate index."""
    stop = set("the a an are is was do does did in to of on for i my how what which when where who why can you tell me about please from and at it there much many".split())

    def words(self, text):
        return [word for word in re.findall(r"\w+", text.casefold()) if word not in self.stop]

    def search(self, chunks, question):
        terms = set(self.words(question))
        if not terms:
            return []
        counts = [Counter(self.words(c["text"])) for c in chunks]
        n = len(counts)
        average = sum(sum(row.values()) for row in counts) / n or 1
        weights = {}
        for word in terms:
            frequency = sum(word in row for row in counts)
            weights[word] = log((n + 1) / (frequency + 0.5))
        ranked = []
        for chunk, row in zip(chunks, counts):
            if len(terms.intersection(row)) * 2 < len(terms):
                continue
            length_factor = 1.5 * (0.25 + 0.75 * sum(row.values()) / average)
            score = sum(weights[w] * row[w] * 2.5 / (row[w] + length_factor) for w in terms)
            ranked.append((score, chunk))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        return [chunk for _, chunk in ranked[:3]]


class DocuMind:
    def __init__(self, store=None, provider=None):
        self.store = store if store is not None else DocumentStore()
        self.documents = self.store.load_all()
        self.provider = (provider or os.getenv("DOCUMIND_PROVIDER", "local")).strip().lower()
        self.generator = None
        if self.provider != "local":
            from cloud import CloudGenerator
            self.generator = CloudGenerator(self.provider)
        logger.info("Ready with %d documents.", len(self.documents))

    def add_file(self, filename, data):
        name = secure_filename(filename)
        if not name.lower().endswith((".pdf", ".txt")) or len(name) > 180:
            raise ValueError("Use a short filename ending in .pdf or .txt.")
        path = self.store.data / name
        if path.exists() and path.read_bytes() != data:
            raise ValueError("That filename already exists. Rename the new file first.")
        # Validate the document before saving the original.
        document = self.store.build(name, data)
        if not path.exists():
            path.write_bytes(data)
        self.documents[name] = document
        return name

    def ask(self, question, filename=""):
        question = question.strip()
        if not 1 <= len(question) <= 300:
            raise ValueError("Enter a question of 1 to 300 characters.")
        section = SectionReader.requested(question)
        if section:
            return SectionReader.find(self.store, self.documents, filename, section)

        if filename and filename not in self.documents:
            raise ValueError("Choose an available document.")
        chunks = self.documents[filename] if filename else [
            part for document in self.documents.values() for part in document
        ]
        if not chunks:
            raise ValueError("Add a readable document first.")
        for hit in Retriever().search(chunks, question):
            if self.generator is None:
                return {"answer": hit["text"], "file": hit["file"],
                        "location": f"{hit['kind']} {hit['number']}", "evidence": hit["text"]}
            reply = self.generator.generate(question, hit["text"])
            phrase = " ".join(reply.split()).strip(" .,!?:;\"'")
            if phrase.lower() in ("", "unknown", "unanswerable", "not found"):
                continue

            # Return only a phrase we can locate in the source. 12 must not match 120.
            pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
            match = re.search(pattern, hit["text"], re.IGNORECASE)
            if match:
                location = f"{hit['kind']} {hit['number']}"
                logger.info("Answer matched %s.", location)
                return {"answer": match.group(), "file": hit["file"],
                        "location": location, "evidence": hit["text"]}

        logger.warning("No passage passed the relevance and quote checks.")
        return {"answer": NO_ANSWER, "file": "", "location": "", "evidence": ""}
