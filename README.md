# Invoice System

Reads GST invoices with OCR, checks the details with code, and sends doubtful ones to a person.

**Status:** everything works on this computer. It is not online yet.

## Run it

Needs Python 3.12 and Node 20.9 or newer. The first run downloads the OCR models. OCR runs on this computer.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env.local       # then set APP_PASSWORD, which opens the website
.venv/bin/python dev.py          # API at http://127.0.0.1:8000/docs, with its own Postgres in .data/
.venv/bin/python -m pytest -q    # tests, no OCR models needed
```

In a second terminal, start the website, then open http://localhost:3000:

```bash
cd web
npm install
npm run dev
```

Set `DATABASE_URL` in `.env.local` to use another Postgres, such as Supabase.

### Optional: AI help for new layouts

When our own rules can't find every field, a free OpenRouter model can say which piece of text is which. It only
points at text that OCR read, so it can't invent a value, and a person always reviews the result. The invoice's text
is sent to OpenRouter and the model's provider. Without a key, or when the free limit runs out, the invoice simply goes to review.

```bash
# first put your key in .env.local
.venv/bin/python llm.py          # shows today's free requests, without using one
.venv/bin/python llm.py tests/ocr/6_new_layout.json   # try it, using one request
```

## Put it online

`vercel.json` runs the website and the API as two services in one Vercel project. The API runs from the `Dockerfile`, which has
the OCR models packed in. Set `DATABASE_URL`, `APP_PASSWORD` and `OPENROUTER_API_KEY` in the Vercel project first. Vercel refuses
uploads over 4.5 MB, so the website shrinks large photos before sending them.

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
| `llm.py` | Finds the fields with AI when `fields.py` can't |
| `qr.py` | Reads the government's signed QR code |
| `checks.py` | Rules that decide: approve, or send to a person |
| `db.py` | Postgres tables and queries |
| `auth.py` | The shared-password login |
| `app.py` | Upload, list, correct, approve and reject |
| `web/` | The website: list, review and upload screens |

## Known limits

- One-page invoices only.
- The API needs about 1.2 GB of memory, nearly all of it for OCR.
- Fields are found by their labels and positions. Layouts unlike the samples need the AI helper, or go to review with gaps.
- The accuracy figures come from fictional invoices with nearly the same layout.

## Is it safe to pay?

A fake invoice can have perfect sums, so two checks look for fraud:

- **Bank account memory.** A person confirms each vendor's first account. If a later invoice shows another one, it is stopped,
  and approving it requires saying the vendor was called.
- **Signed QR code.** The GSTINs, number, date and total in the government's QR code are compared with the printed ones.
  Bank details are not in the QR code, so a genuine invoice with only its account changed passes this check. That is why both exist.

The QR code's signature is only verified when `EINVOICE_PUBLIC_KEY_FILE` points to the government's public key. Without it,
matching values show the page and QR code agree, not that the invoice is genuine. The samples are signed with a throwaway key
(`samples/test_public_key.pem`).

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
| `6_new_layout.png` | A layout our own rules don't know |
| `7_first_bank_account.png` | A new vendor's bank account, to be confirmed once |
| `8_same_bank_account.png` | The same account again |
| `9_changed_bank_account.png` | **Fraud:** everything adds up, but the bank account changed |
| `10_altered_amount.png` | **Fraud:** everything adds up, but the signed QR code has a smaller total |

`samples/hard/` has six rougher photos made from these: tilted, sideways, upside down and blurry.
`samples/truth.json` holds the correct answers.
