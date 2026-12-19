<div align="center">

# DocuMind

**Ask questions about PDFs and text files. Check each answer against the original passage.**

[**Live demo**][demo] &nbsp; · &nbsp; [Try an example](#try-an-example) &nbsp; · &nbsp; [Run locally](#run-locally) &nbsp; · &nbsp; [How it works](#how-it-works)

![Python](https://img.shields.io/badge/Python-3.12-2563EB) ![Flask](https://img.shields.io/badge/Flask-Web_app-0F766E) ![Search](https://img.shields.io/badge/Hybrid_search-FAISS_%2B_BM25-4338CA) ![Model](https://img.shields.io/badge/FLAN--T5-Local_inference-334155)

</div>

[demo]: https://documind-g94v.onrender.com/

DocuMind is a **retrieval-augmented generation (RAG)** assistant built with Python and Flask. It finds relevant passages, proposes a short answer, and checks whether the answer appears in the source. Each supported answer includes the filename and either a PDF page number or a text paragraph number.

Search one file when you know the source, or select **All documents** to find an answer across the collection. The default setup runs the models on the application server and requires **no API key**.

## Live demo

[**Open DocuMind on Render**][demo] and try the [sample questions](#try-an-example) without installing anything.

## Try an example

With the sample files loaded, select **Internship Handbook**, and ask **How long is the internship?** Click **Ask DocuMind**.

> **12 weeks**  
> Internship_Handbook.pdf · Page 1
>
> “The internship lasts 12 weeks. Orientation takes place in Hyderabad.”

Now ask **What is the internship start date?** The handbook gives the duration but leaves out the start date. DocuMind should report that it could not verify an answer.

The included sample generator creates one eight-page PDF and six text files. These questions double as quick checks after installation.

| Select | Question | Expected answer | Source |
|---|---|---|---|
| Internship Handbook | Where is the training lab? | Room 204 | Page 4 |
| All documents | What is the laptop repair code? | TECH-42 | Handbook, page 8 |
| Expense Policy | What is the expense form code? | EXP-16 | Paragraph 2 |
| Workshop List | Where is the SQL workshop held? | Hall 9 | Paragraph 2 |

## Use your own documents

1. Click **Add files** and choose a text-based PDF or a UTF-8 TXT file.
2. Select the new document card to limit the search to that file. Choose **All documents** to search the entire session.
3. Ask one factual question at a time. For example, try **When is the weekly progress report due?**
4. Open the cited page or paragraph to check the result.

> [!IMPORTANT]
> This version uses a shared document library. Anyone with access to the same running app may see uploaded filenames and query their contents. Use fictional or public documents for demos. Keep private files on a local instance.

## How it works

Searching by meaning helps when a question uses different wording from the document. Keyword search helps when the exact spelling matters, such as a room number or a support code. DocuMind combines the two before it generates an answer.

```mermaid
flowchart TD
    A["Question and selected documents"] --> B["FAISS semantic search"]
    A --> C["BM25 keyword search"]
    B --> D["Merge and rerank passages"]
    C --> D
    D --> E{"Relevant passage found?"}
    E -->|Yes| F["Generate a short answer"]
    F --> G{"Phrase appears in the passage?"}
    G -->|Yes| H["Show answer, citation and evidence"]
    G -->|No| I{"Another relevant passage?"}
    I -->|Yes| F
    I -->|No| J["Report no verified answer"]
    E -->|No| J
```

### Document indexing

- **PyMuPDF** reads PDF pages. TXT files are split at blank lines. The reader retains the filename and location of each passage.
- The reader splits long passages into chunks of up to **160 tokens** with **30 tokens of overlap**. This gives the model some context on both sides of a boundary.
- **MiniLM** converts each chunk into a normalized vector. Each file has its own FAISS index and JSON metadata. The application checks the document and chunk settings before reusing a saved index.

### Finding and checking a fact

1. **FAISS** retrieves up to six passages by meaning. **BM25** finds up to six keyword matches, which helps with exact terms such as `TECH-42`.
2. A cross-encoder reads the question alongside each unique candidate and ranks the passages. The assistant considers up to three, skipping scores below the default cutoff of `0.75`.
3. **FLAN-T5** proposes a short answer from one passage at a time. The app accepts the answer only when it can locate the phrase in the passage and then attaches the stored citation.

A matching phrase can still answer the wrong question. The displayed evidence lets the reader check the context. The cutoff controls which passages the model reads. It does not measure answer accuracy.

## Technology stack

| Component | Implementation |
|---|---|
| Web application | Python 3.12, Flask, HTML, CSS, JavaScript |
| Document processing | PyMuPDF and Python text processing |
| Embeddings | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Hybrid retrieval | FAISS and BM25Plus |
| Reranking | [MS MARCO MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) |
| Answer generation | [FLAN-T5 Small](https://huggingface.co/google/flan-t5-small), PyTorch and Hugging Face Transformers |
| Optional providers | Gemini or Groq |
| Hosting | Gunicorn and Render |

## Run locally

Use Python 3.12 and an internet connection for the first model download. Clone the repository or extract the ZIP and open a terminal in the folder containing `app.py`.

```bash
git clone https://github.com/M-Awez/DocuMind-RAG-Based-Document-Q-A-Assistant.git
cd DocuMind-RAG-Based-Document-Q-A-Assistant
```

The commands below create a virtual environment, install the libraries, generate the sample documents and start Flask. Skip the `examples.py` command if you want an empty library.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe examples.py
.\.venv\Scripts\python.exe app.py
```

### macOS or Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python examples.py
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) when Flask prints the address. The app indexes files in `data/` at startup and reuses saved indexes when possible. Press **Ctrl+C** to stop the server.

### Optional cloud generation

Local generation is the default. To use an external provider, set the following environment variables before starting the app.

| Provider | DOCUMIND_PROVIDER | Required secret |
|---|---|---|
| FLAN-T5 | `local` | None |
| Gemini | `gemini` | `GEMINI_API_KEY` |
| Groq | `groq` | `GROQ_API_KEY` |

Keep secrets in a local `.env` file or the hosting dashboard. Cloud generation can send the question and up to three retrieved passages to the selected provider.

## Deploy on Render

Connect the [GitHub repository](https://github.com/M-Awez/DocuMind-RAG-Based-Document-Q-A-Assistant) to a Python **Web Service** in the [Render dashboard](https://dashboard.render.com/). Set the following commands directly in the dashboard.

| Setting | Value |
|---|---|
| Root directory | Leave blank when `app.py` is at the repository root |
| Python | 3.12 |
| Build command | `python -m pip install -r requirements.txt && python examples.py` |
| Start command | `gunicorn --workers 1 --timeout 300 --bind 0.0.0.0:$PORT 'app:create_app()'` |
| Health check path | `/` |

The start command calls the Flask application factory. Set it explicitly because the checked-in Procfile points to `app:app`, while the application is created by `create_app()` when imported by Gunicorn.

The first startup downloads the models. Allow enough memory for PyTorch, the embedding model, the reranker and the answer generator. After startup, ask the handbook question above and verify both the answer and the page number.

## Project structure

| File | Responsibility |
|---|---|
| [app.py](app.py) | Flask routes, file uploads, document selection and questions |
| [developer.py](developer.py) | Text extraction, chunking, embeddings and index storage |
| [rag.py](rag.py) | Hybrid retrieval, reranking, generation and answer checks |
| [cloud.py](cloud.py) | Optional Gemini and Groq clients |
| [examples.py](examples.py) | Seven fictional documents for the demo |
| [log_code.py](log_code.py) | Console logging and rotating log files |
| [index.html](templates/index.html) and [style.css](static/style.css) | Document selection, question form and answer display |
| [requirements.txt](requirements.txt) | Python packages for local use and hosting |

## Limits and troubleshooting

| Issue | What to do |
|---|---|
| A scanned PDF has no searchable text | Run optical character recognition (OCR) before uploading. |
| The answer cannot be verified | Select the relevant file and ask one factual question at a time. |
| A long answer is incomplete | The model checks one passage at a time. Ask about a specific fact, then read the cited page for the full section. |
| A citation differs from the printed page | PDF citations count physical pages from 1, including a cover. TXT citations count paragraphs separated by blank lines. |
| An upload is rejected | Keep the entire request below 25 MB. Rename a file if its name already belongs to a different document. |
| Uploaded files disappear | Uploads and indexes use the server filesystem. A redeployment can remove them unless persistent storage is configured. |

Keep `.env`, `data/`, `db/`, `logs/` and virtual environments out of version control. Index metadata contains text from the original documents.

---

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/mohammed-awez-/)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/M-Awez)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-00C853?style=for-the-badge&logo=render&logoColor=white)](https://cyberbullying-detection-6l5a.onrender.com/)

- 💼 [LinkedIn Profile](https://www.linkedin.com/in/mohammed-awez-/)
- 🐙 [GitHub Profile](https://github.com/M-Awez)
- 🚀 [Live Project](https://cyberbullying-detection-6l5a.onrender.com/)

**Built by Mohammed Awez** · [GitHub repository](https://github.com/M-Awez/DocuMind-RAG-Based-Document-Q-A-Assistant) · [Live demo][demo] · [Back to top](#documind)
