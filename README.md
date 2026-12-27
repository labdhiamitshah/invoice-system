# Invoice System

Reads GST invoices with OCR, checks the details with code, and sends doubtful ones to a person.

**Status:** OCR works and its accuracy is measured. Finding fields, checks, backend and website come next.

## Run it

Needs Python 3.12. The first run downloads the OCR models. No API key is needed.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python ocr.py          # straighten each page, then read it
.venv/bin/python ocr.py --raw    # read without straightening, for comparison
.venv/bin/python score.py        # compare both with samples/truth.json
```

`results/` holds the text, confidence scores and pictures with boxes drawn.

## Planned flow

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
