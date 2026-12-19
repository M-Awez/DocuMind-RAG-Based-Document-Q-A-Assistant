# DocuMind · Lightweight Render demo

Search PDF and UTF-8 TXT files, read matching passages and check the page or paragraph. Try **What is the monthly stipend?** with the sample handbook. For a résumé with a matching heading, try **Extract the professional summary**.

This version uses BM25 keyword ranking in Python. It leaves out PyTorch, local language models, neural reranking and FAISS to reduce memory use. Keyword overlap can produce unrelated results or miss paraphrases. Check the source before relying on a passage.

## Deploy on Render

1. Put the extracted files in a GitHub repository, keeping static and templates intact. Keep app.py, visitor.py and requirements.txt at the root.
2. Create a Python web service or use your existing one. Set the root directory to the folder containing app.py. Leave it blank for the repository root. Python 3.12 is recommended.
3. Build with `python -m pip install -r requirements.txt`.
4. Start with `gunicorn --bind 0.0.0.0:$PORT --workers 1 --timeout 300 'app:create_app()'`.
5. Use `/health` as the health check path. Set DOCUMIND_PROVIDER to local. No key is required. Deploy and check the sample question.

Use one synchronous worker because temporary sessions live in that process. For local testing install the requirements and run `python app.py`, then visit http://127.0.0.1:5000.

## Limits and privacy

Use non-sensitive test files. Each browser session can add five files, with a 5 MiB request limit, 60 pages per PDF and 100 passages per file. Scans require OCR. Large or complex PDFs can still exhaust memory. The demo supports six active upload sessions. Sessions expire after 30 minutes of inactivity and are cleaned up on the next home request. Clear uploads when finished. Restarting loses access to uploads.

## Optional cloud answers

For a private demo you can set DOCUMIND_PROVIDER to groq or gemini and add GROQ_API_KEY or GEMINI_API_KEY in Render's environment settings. Check model availability in cloud.py first. The provider receives the question and up to three passages. The app displays a generated quote only if it occurs in the source. API usage can incur charges. Keep keys out of GitHub. Add authentication and usage limits before enabling paid APIs on a public service.
