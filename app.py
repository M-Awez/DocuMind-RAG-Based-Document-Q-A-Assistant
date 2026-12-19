"""Run the DocuMind website with python app.py."""
from flask import Flask, render_template, request

from log_code import setup_logging
from rag import DocuMind

logger = setup_logging("app")


def create_app(bot=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
    if bot is None:
        bot = DocuMind()

    def show(selected="", question="", result=None, notice="", error=""):
        total = sum(len(chunks) for chunks, index in bot.documents.values())
        pages = sum(len({c["number"] for c in chunks if c["kind"] == "page"})
                    for chunks, index in bot.documents.values())
        text_files = sum(name.lower().endswith(".txt") for name in bot.documents)
        return render_template(
            "index.html", documents=sorted(bot.documents), selected=selected,
            question=question, result=result, notice=notice, error=error,
            pages=pages, text_files=text_files, passages=total, provider=bot.provider
        )

    @app.errorhandler(413)
    def too_large(error):
        return show(error="The upload is too large. Keep the request below 25 MB."), 413

    @app.route("/", methods=["GET", "POST"])
    def home():
        if request.method == "GET":
            return show()
        if request.form.get("action") == "upload":
            added, errors = [], []
            for file in request.files.getlist("documents"):
                if not file.filename:
                    continue
                try:
                    added.append(bot.add_file(file.filename, file.read()))
                except (ValueError, RuntimeError, OSError) as error:
                    logger.warning("Skipped upload (%s).", type(error).__name__)
                    errors.append("Could not add " + file.filename + ".")
            if not added and not errors:
                errors.append("Choose a PDF or TXT file.")
            if errors:
                errors.append("Check the file type, readable text and filename conflicts.")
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
