"""Share samples, but only expose the current browser's temporary files."""
import secrets
from collections import OrderedDict
from copy import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from developer import DocumentStore
from examples import make_examples
from rag import DocuMind


class VisitorLibraries:
    """Small demo for one synchronous Gunicorn worker."""

    def __init__(self):
        self.samples = TemporaryDirectory(prefix="dm-samples-")
        make_examples(Path(self.samples.name) / "data")
        self.base = DocuMind(DocumentStore(self.samples.name))
        self.visitors = OrderedDict()

    def clear(self, session):
        current = self.visitors.pop(session.pop("library", None), None)
        if current:
            current[1].cleanup()

    def get(self, session, uploading=False):
        now = monotonic()
        while self.visitors:
            oldest = next(iter(self.visitors.values()))[0]
            if now - oldest < 1800:
                break
            self.visitors.popitem(last=False)[1][1].cleanup()

        key = session.get("library")
        if key in self.visitors:
            _, folder, bot = self.visitors.pop(key)
        elif uploading:
            if len(self.visitors) >= 6:
                raise RuntimeError("All demo sessions are busy. Please try again later.")
            folder = TemporaryDirectory(prefix="dm-upload-")
            # Keep a local copy of the sample files so section lookup also works.
            make_examples(Path(folder.name) / "data")
            bot = copy(self.base)
            bot.store = DocumentStore(folder.name)
            bot.documents = self.base.documents.copy()
            key = secrets.token_urlsafe(32)
            session["library"] = key
        else:
            return self.base
        self.visitors[key] = (now, folder, bot)
        return bot
