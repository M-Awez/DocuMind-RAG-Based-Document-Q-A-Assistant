# DocuMind

Ask a question about one document or search across your files. DocuMind returns a short answer, the source filename, a page or paragraph number and the passage it used. The sample library has one fictional internship handbook and six short text documents.

## Run in Google Colab

1. Open [Colab](https://colab.research.google.com/) and choose **File → Upload notebook**. Choose **DocuMind_Flask_Colab.ipynb**.
2. In a fresh runtime, select **Runtime → Run all**. Leave the default settings for the first run. No ZIP upload or API key is needed.
3. Cell 14 prints a sample answer. Cell 15 runs the checks. Cell 16 starts the Flask website in the notebook.
4. Click **Add files** on the website and choose a PDF or TXT file. Select a document card, type your question and click **Ask DocuMind**. To work directly in Python, enable uploads in cell 13 and edit the question in cell 14.
5. To start with an empty library, set USE_SAMPLES to False in cell 12 before running in a fresh session. To restart the website after recreating the bot, rerun cell 16.

## Run on your computer

Extract the ZIP and open a terminal inside the DocuMind folder. Python 3.12 on a 64-bit computer is recommended. Use internet access on the first run for packages and models. A CPU is enough for the demo.

**Windows**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe developer.py
.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python developer.py
python app.py
```

Open [DocuMind on your computer](http://127.0.0.1:5000/). Wait until the terminal shows the address. Press Ctrl+C to stop. On later runs you can start app.py directly. It checks saved indexes before serving the page.

## First questions

| Select | Ask | Expected evidence |
|---|---|---|
| All documents | How long is the internship? | 12 weeks, handbook page 1 |
| Internship Handbook | What is the laptop repair code? | TECH-42, page 8 |
| Expense Policy | What is the expense form code? | EXP-16, paragraph 2 |
| Workshop List | Where is the SQL workshop held? | Hall 9, paragraph 2 |
| Internship Handbook | What is the internship start date? | No verified answer |

## Read the code in this order

1. **log_code.py** creates a screen logger and a rotating log in logs/documind.log. INFO records progress. WARNING reports skipped items. ERROR indicates a failure.
2. **developer.py** reads files from data/. DocumentReader splits each page or paragraph into passages of up to 160 tokens with an overlap of 30. DocumentStore uses MiniLM to turn them into numeric vectors. Each file gets a folder under db/ containing index.faiss and chunks.json. Changes to the original file or chunk settings trigger a rebuild.
3. **rag.py** uses FAISS to find similar meanings and BM25 to match exact words. A cross-encoder sorts the candidates. The generator reads one candidate at a time, trying up to three. The program checks that the answer occurs in a relevant passage before attaching the citation.
4. **app.py** connects the DocuMind object to Flask. **templates/index.html** displays one selection card per document. **static/style.css** contains the layout and colours.
5. **examples.py** recreates missing sample files. **evaluate.py** compares the first page retrieved by FAISS alone with the first page after hybrid search and reranking.
6. **cloud.py** is optional. Local mode uses FLAN-T5 inside your Python runtime. To use a cloud model on your computer, copy .env.example to .env, select gemini or groq and fill in that provider's key. Restart the app. In Colab use Secrets and cell 12. The provider receives the question and up to three matching passages. API charges can apply.

The project follows a separate database per file and uses a Flask document selector. The stored vectors use DocuMind's MiniLM embeddings and FAISS. Do not copy a Chroma database into db/.

## Test the project

With the virtual environment active, run the commands below. On Windows you can replace python with .venv\Scripts\python.exe in both commands.

```bash
python evaluate.py
python -m unittest discover -s tests -v
```

These checks use fictional documents. They test page citations, unavailable facts, file selection, uploads, cache refresh, chunk overlap and logging. They do not measure performance on new documents.

## Working with your own documents

- Use English text PDFs or UTF-8 TXT files. For an image-only PDF, run OCR first. A citation counts physical PDF pages starting at 1. A text paragraph means a block separated by a blank line.
- Keep each web upload below 25 MB total. The app normalizes uploaded filenames. Use different filenames for documents with different content. You can also copy files into data/ and restart the app.
- For short factual questions, check the displayed passage. The model can select an unrelated phrase or miss an answer that spans pages. A relevance cutoff of 0.75 is used for the demo.
- This is a local, single-user learning project. Keep it private. Data and indexes contain document text. To remove a file, stop the app, remove its data/ copy and matching db/ folder, then restart. Clear shared notebook outputs and keep .env private. Never load untrusted database files.
- If a model download fails, retry with internet access. If Colab cannot display the embedded website, cell 14 still supports direct questions.
