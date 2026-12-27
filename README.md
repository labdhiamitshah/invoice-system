# Invoice System

Reads GST invoices with OCR, checks the details with code, and sends doubtful ones to a person.

**Status:** OCR, field finding, checks and the API work on this computer. The website comes next.

## Run it

Needs Python 3.12. The first run downloads the OCR models. No API key is needed.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python dev.py          # API at http://127.0.0.1:8000/docs, with its own Postgres in .data/
.venv/bin/python -m pytest -q    # tests, no OCR models needed
```

Set `DATABASE_URL` to use another Postgres. There is no login yet, so don't put the API online.

## Measure it

```bash
.venv/bin/python ocr.py          # straighten each sample, then read it
.venv/bin/python ocr.py --raw    # read without straightening, for comparison
.venv/bin/python score.py        # is the text right?
.venv/bin/python evaluate.py     # are the fields and decisions right?
```

## Files

| File | Job |
|---|---|
| `ocr.py` | Picture to lines of text, with positions and confidence |
| `fields.py` | Lines of text to one typed invoice |
| `checks.py` | Rules that decide: approve, or send to a person |
| `db.py` | Postgres tables and queries |
| `app.py` | Upload, list, correct, approve and reject |

## Known limits

- One-page invoices only.
- Fields are found by their labels and positions. Layouts unlike the samples mostly go to review with gaps.
- The accuracy figures come from fictional invoices with nearly the same layout.

## How it works

1. Turn each PDF page or photo into an image and clean it up
2. Find and read the text with PaddleOCR, keeping positions and confidence scores
3. Match the text to fields such as vendor, GSTIN, invoice number, date, tax and total
4. Check the sums, GSTIN, tax type and duplicates
5. Approve clean invoices and send the rest to human review

PDFs also go through OCR. Their built-in text is used only to measure OCR accuracy.

## Sample invoices

Everything in `samples/` is fictional.

| File | What it tests |
|---|---|
| `1_clean.png` | Everything is correct |
| `2_wrong_total.png` | The printed total doesn't match the sums |
| `3_bad_photo.png` | Tilted, blurry and in shadow |
| `4_duplicate.png` | Same vendor and invoice number as the first |
| `5_wrong_tax_type.png` | CGST + SGST on a sale between states |

`samples/hard/` has six rougher photos made from these: tilted, sideways, upside down and blurry.
`samples/truth.json` holds the correct answers.
