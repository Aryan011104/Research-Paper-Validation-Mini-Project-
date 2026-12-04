# Research Paper Validation

A small Flask API that checks whether Crossref's publication record identifies
IEEE as the publisher for a DOI and estimates a paper's research topic. The
IEEE checker evaluates publication metadata only; neither endpoint certifies
research, approves findings, or authenticates a PDF.

## Setup on Windows and VS Code

1. Open this folder in VS Code and open **Terminal > New Terminal**.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

   In VS Code, choose `.venv\Scripts\python.exe` with **Python: Select
   Interpreter**.

## Start the server

```powershell
python app.py
```

The frontend is available at `http://127.0.0.1:5000`, and the API listens on
the same Flask server. It requires an internet connection for Crossref lookups
and does not require an API key or database.
For form submissions, separate multiple authors with semicolons or put each
author on a separate line. JSON requests can provide `authors` as an array.

## Test

```powershell
python -m pytest -q
```

Example request:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/check `
  -ContentType 'application/json' `
  -Body '{"doi":"10.1109/5.726791"}'
```

Estimate a research topic with a title, optional abstract, or DOI:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/category `
  -ContentType 'application/json' `
  -Body '{"title":"Real-Time Object Detection"}'
```

The category endpoint uses a local keyword-and-phrase classifier; DOI requests
use Crossref to retrieve paper metadata. Its result is an estimate, not a
publisher-based evaluation.
