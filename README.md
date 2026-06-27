# Readwise Tantivy Indexer

Windows desktop app prototype that exports all accessible Readwise highlights, tokenizes them with `tiktoken`, builds an inverted index/posting list sorted by `doc_id`, and writes the documents into a Tantivy index.

## Features

- wxPython UI with a search main window and a separate indexing child window.
- Readwise Export API integration.
- One Readwise highlight becomes one indexed document.
- `tiktoken` tokenization using `cl100k_base`.
- English stopword removal before generating `token_terms` and posting lists.
- Explicit inverted index and posting list output.
- Tantivy persistent index output.
- Progress bar and indexed document count.
- Search existing Tantivy index from the main window.

## Install

Python 3.10+ is recommended because the current `tantivy` package requires Python >= 3.10.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

The main window is for searching. To build or rebuild the index, click:

```text
Open Index Window
```

Then enter your Readwise API token from:

```text
https://readwise.io/access_token
```

After indexing completes, return to the main window, enter a query, and click `Search`.

## Output

By default the app writes to a local folder under your user directory:

```text
%USERPROFILE%\readwise_tantivy_index\
  documents.jsonl
  postings.json
  tantivy_index/
```

On Windows, avoid choosing an output directory that is actively synced by OneDrive while indexing. A local folder such as `C:\readwise_index` is safer for Tantivy writes. The app stages Tantivy writes in the system temp directory first and publishes the completed index afterward, but synced folders can still interfere when replacing the final index directory.

`documents.jsonl` contains one JSON document per indexed Readwise highlight.

`postings.json` maps `tiktoken` token IDs to sorted posting lists of integer `doc_id` values:

```json
{
  "12345": [1, 3, 7],
  "99999": [2, 4]
}
```

The Tantivy index stores:

- `doc_id`
- `external_id`
- `source`
- `title`
- `author`
- `url`
- `content`
- `token_terms`

`token_terms` stores tiktoken token IDs as text terms such as `t123 t456 t789`.

Before generating `token_terms` and `postings.json`, the app removes common English stopwords such as `the`, `and`, `is`, and `of`. The original text is still stored in `documents.jsonl` and in the Tantivy `content` field.

## UI Flow

1. Start the app with `python app.py`.
2. The main window opens with a search input and a `Search` button.
3. Click `Open Index Window` to open the indexing child window.
4. In the indexing child window, enter your Readwise API token and output directory.
5. Click `Start Indexing` and watch the progress bar / indexed document count.
6. When indexing is done, use the main window to search the Tantivy index.

The main window searches these fields:

- `title`
- `author`
- `content`

## Notes

- This version intentionally does not implement Notion export.
- The Readwise Export API uses `Authorization: Token <token>`.
- Readwise rate limits can return HTTP 429. The app honors `Retry-After` when present and retries.
- The app recreates `<output directory>/tantivy_index/` on each run.
- Tantivy indexing uses a single writer thread and a temporary staging directory to reduce Windows/OneDrive file-lock issues.
