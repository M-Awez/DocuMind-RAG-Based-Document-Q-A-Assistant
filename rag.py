"""Search the selected documents, generate an answer and check its source."""
import os
import re

import numpy as np
import torch
from dotenv import load_dotenv
from rank_bm25 import BM25Plus
from sentence_transformers import CrossEncoder
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from werkzeug.utils import secure_filename

from developer import DocumentStore
from log_code import ROOT, setup_logging

logger = setup_logging("rag")
load_dotenv(ROOT / ".env")
NO_ANSWER = "I couldn't verify an answer in the selected documents."


class Retriever:
    def __init__(self, documents, encoder, reranker):
        self.encoder = encoder
        self.reranker = reranker
        self.chunks = []
        self.indexes = []
        for chunks, index in documents:
            # Each document has its own row numbers starting at zero.
            self.indexes.append((len(self.chunks), index))
            self.chunks.extend(chunks)
        self.bm25 = BM25Plus([self.words(c["text"]) for c in self.chunks], delta=0)

    def words(self, text):
        return re.findall(r"\w+", text.lower())

    def vector_ids(self, question, count=6):
        vector = self.encoder.encode([question], normalize_embeddings=True,
                                     show_progress_bar=False)
        hits = []
        for offset, index in self.indexes:
            scores, ids = index.search(vector.astype("float32"), min(count, index.ntotal))
            for score, row in zip(scores[0], ids[0]):
                hits.append((float(score), offset + int(row)))
        hits.sort(reverse=True)
        return [row for score, row in hits[:count]]

    def search(self, question, top_k=3):
        by_meaning = self.vector_ids(question)
        scores = self.bm25.get_scores(self.words(question))
        by_words = [int(i) for i in np.argsort(-scores)[:6] if scores[i] > 0]

        # Keep each passage once, then read each question and passage together.
        ids = list(dict.fromkeys(by_meaning + by_words))
        pairs = [(question, self.chunks[i]["text"]) for i in ids]
        values = self.reranker.predict(pairs, activation_fn=torch.nn.Sigmoid(),
                                       show_progress_bar=False)
        ranked = sorted(zip(ids, values), key=lambda pair: pair[1], reverse=True)
        logger.info("Reranked %d passages.", len(ids))
        return [dict(self.chunks[i], score=float(s)) for i, s in ranked[:top_k]]


class AnswerGenerator:
    def __init__(self):
        name = "google/flan-t5-small"
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(name).to(device).eval()

    def generate(self, question, passage):
        prompt = (
            "Answer the question using only words from the context. "
            "If the answer is missing, say unknown.\n"
            f"Context: {passage}\nQuestion: {question}\nAnswer:"
        )
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True,
                                max_length=512).to(self.model.device)
        with torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=64, do_sample=False)
        return self.tokenizer.decode(output[0], skip_special_tokens=True).strip()


class DocuMind:
    def __init__(self, store=None, provider=None, min_score=0.75):
        self.store = store if store is not None else DocumentStore()
        self.documents = self.store.load_all()
        self.retrievers = {}
        self.min_score = min_score
        self.provider = (provider or os.getenv("DOCUMIND_PROVIDER", "local")).strip().lower()
        self.reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")
        if self.provider == "local":
            self.generator = AnswerGenerator()
        else:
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
        self.retrievers.clear()
        return name

    def retriever(self, filename=""):
        if not self.documents:
            raise ValueError("Add a readable document first.")
        if filename and filename not in self.documents:
            raise ValueError("Choose an available document.")
        if filename not in self.retrievers:
            selected = [self.documents[filename]] if filename else self.documents.values()
            self.retrievers[filename] = Retriever(selected, self.store.encoder, self.reranker)
        return self.retrievers[filename]

    def ask(self, question, filename=""):
        question = question.strip()
        if not 1 <= len(question) <= 300:
            raise ValueError("Enter a question of 1 to 300 characters.")
        hits = self.retriever(filename).search(question)
        for hit in hits:
            if hit["score"] < self.min_score:
                continue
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
