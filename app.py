"""Run the DocuMind website with python app.py."""
import os
import secrets
from flask import Flask, render_template, request, session, g
from werkzeug.local import LocalProxy
from visitor import VisitorLibraries

from log_code import setup_logging

logger = setup_logging("app")


def create_app(bot=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
    )
    visitors = VisitorLibraries() if bot is None else None
    if visitors:
        bot = LocalProxy(lambda: g.library)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.before_request
    def choose_library():
        if visitors and request.endpoint == "home":
            g.library = visitors.get(session)

    @app.after_request
    def private_response(response):
        if request.endpoint == "home":
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
        return response

    def show(selected="", question="", result=None, notice="", error=""):
        total = sum(len(chunks) for chunks in bot.documents.values())
        pages = sum(len({c["number"] for c in chunks if c["kind"] == "page"})
                    for chunks in bot.documents.values())
        text_files = sum(name.lower().endswith(".txt") for name in bot.documents)
        return render_template(
            "index.html", documents=sorted(bot.documents), selected=selected,
            question=question, result=result, notice=notice, error=error,
            pages=pages, text_files=text_files, passages=total, provider=bot.provider
        )

    @app.errorhandler(413)
    def too_large(error):
        return show(error="The upload is too large. Keep the request below 5 MB."), 413

    @app.route("/", methods=["GET", "POST"])
    def home():
        if request.method == "GET":
            return show()
        if request.form.get("action") == "clear" and visitors:
            visitors.clear(session)
            g.library = visitors.base
            return show(notice="Your uploads were cleared.")
        if request.form.get("action") == "upload":
            if visitors:
                try:
                    g.library = visitors.get(session, uploading=True)
                except RuntimeError:
                    return show(error="All demo sessions are busy. Try again later."), 503
            added, errors = [], []
            for file in request.files.getlist("documents"):
                if not file.filename:
                    continue
                if visitors and len(bot.documents) >= len(visitors.base.documents) + 5:
                    errors.append("You can have five uploads at a time. Clear uploads to start over.")
                    break
                try:
                    added.append(bot.add_file(file.filename, file.read()))
                except (ValueError, RuntimeError, OSError) as error:
                    logger.warning("Skipped upload (%s).", type(error).__name__)
                    errors.append("Could not add " + file.filename + ".")
            if not added and not errors:
                errors.append("Choose a PDF or TXT file.")
            if errors:
                errors.append("Check the file type, readable text and filename conflicts, or try a shorter document.")
            selected = added[0] if len(added) == 1 else ""
            notice = f"Ready to search {added[0]}." if len(added) == 1 else ""
            if len(added) > 1:
                notice = f"Added {len(added)} files to the library."
            return show(selected=selected, notice=notice, error=" ".join(errors))

        selected = request.form.get("document", "")
        question = request.form.get("question", "").strip()
        try:
            result = bot.ask(question, selected)
            return show(selected, question, result)
        except ValueError as error:
            logger.warning("Invalid question or selection.")
            return show(selected, question, error=str(error)), 400
        except Exception as error:
            logger.error("Answer failed (%s).", type(error).__name__)
            return show(selected, question, error="Could not answer. Check the log and model settings."), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=False)
