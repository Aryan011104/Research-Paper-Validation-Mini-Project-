# Research Paper Validation and Format Checking

A small Flask API that checks whether Crossref's publication record identifies
IEEE as the publisher for a DOI. It checks publication metadata only; it does
not certify research, approve findings, or authenticate a PDF.

The backend also includes a local PDF format checker for a general IEEE
conference proceedings template profile. It does not submit manuscript contents
to a remote service, look up publications, or predict acceptance.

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

## API

Both endpoints accept a JSON body containing a DOI:

```json
{"doi": "10.1109/CVPR.2016.91"}
```

`POST /api/category` looks up the title and abstract in Crossref and returns
`status`, `category`, and `message`. A category is estimated only when the
metadata contains a clear research-topic phrase; otherwise the category is
`"Category undetermined"`. A failed Crossref lookup has a failure status and a
null category. Conflicting topic signals also include a `candidates` array.

`POST /api/check` keeps its publication-verification response, including
`status`, `message`, `title`, `publisher`, and `source_url`. The page submits
the DOI to both endpoints concurrently and displays each result independently.

`POST /api/format-check` accepts `multipart/form-data` with a required `file`
PDF and an optional `profile` (`ieee_conference_proceedings_us_letter`). Its
default profile is a general IEEE conference proceedings template for US Letter
submission drafts, not a specific conference. Reports include the official IEEE
conference template source, page size and conservative body-column checks.
Font-size thresholds, margins, section requirements, and reference formatting
are left unchecked unless verified by venue-specific instructions. A page-size
failure produces `format_issues_found`; unreadable or ambiguous required checks
produce `manual_review_needed`, never a silent pass.

The upload limit defaults to 15 MiB and can be changed with the
`MAX_UPLOAD_BYTES` environment variable. The PDF is read and analyzed in
memory; no upload or extracted manuscript text is saved.

```powershell
curl.exe -F "file=@C:\path\to\paper.pdf" -F "profile=ieee_conference_proceedings_us_letter" http://127.0.0.1:5000/api/format-check
```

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
