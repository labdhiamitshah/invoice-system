# Invoice System

Reads GST invoices from photos and PDFs, checks them, and answers one question: **is this safe to pay?**

**Live site:** https://invoice-system-xi-nine.vercel.app (password on request)

![An invoice stopped because the vendor's bank account changed](docs/changed-bank-account.png)

Everything on this invoice adds up: the sums, the GSTINs, even the QR code. Only the bank account has changed, so it is stopped.

## Why

A fake invoice can be perfectly correct. In a common scam, someone takes a real vendor's invoice and changes only the bank
account. Reading an invoice and checking its sums would not catch that.

## What it does

- **Reads every page with PaddleOCR**, including PDFs, and shows where each value was found.
- **Checks the details with rules, not AI:** sums, GSTIN check digits, tax type and duplicates.
- **Remembers bank accounts.** A person confirms a vendor's first account. If it changes later, approval is locked until someone
  says they called the vendor.
- **Compares the page with its signed QR code**, to catch amounts altered after the invoice was registered.
- **Approves clean invoices** and sends the rest to a person, with the reason, one-click fixes and a full history.

The QR code does not contain bank details, so an invoice with only its account changed still passes that check. That is why both
fraud checks exist.

## How it works

```
photo or PDF
  → turn the page upright, find and read the text       ocr.py      PaddleOCR on ONNX Runtime
  → work out what each piece of text is                 fields.py   llm.py helps with unknown layouts
  → read the signed QR code                             qr.py
  → check everything                                    checks.py
  → approve, or send to a person                        app.py, db.py, web/
```

**Built with** Python, FastAPI, PaddleOCR, Postgres (Supabase), Next.js and TypeScript. The website and API run on Vercel.

## Decisions worth explaining

- **The LLM points, it doesn't type.** For an unknown layout, a free model says *which piece* of OCR text holds each field. It can
  choose the wrong piece, but it can't make up a value. A person always reviews the result.
- **Confidence scores aren't trusted alone.** OCR misread one GSTIN with 99.5% confidence. The check digit caught it.
- **Mistakes are suggested, never silently fixed.** OCR sometimes reads ₹800 as 7800. If dropping the first digit makes the sum
  work, the app offers ₹800 and a person decides.
- **Text is found on a small copy of the page but read in full detail.** For a 12-megapixel photo, that cut memory from 11 GB to
  1.8 GB. ONNX Runtime then brought the API down to about 1.2 GB, which fits a 2 GB server.

## Results

Measured on the 16 pictures in `samples/`, using only the rules, without the LLM:

| | |
|---|---|
| Text read exactly right | 269 of 290 (93%), or 85% without turning pages upright |
| Fields right | 315 of 340 (93%) |
| Bad invoices approved by mistake | 0 |

**These invoices are made up and most share one layout.** Six are deliberately poor photos. Expect different numbers on real invoices.

## Limits

- One page per invoice.
- The QR code's **signature is not verified** on the live site, because that needs the government's public key. Matching values show
  that the page and QR code agree, not that the invoice is genuine. Set `EINVOICE_PUBLIC_KEY_FILE` to turn verification on.
- Nothing proves a date or invoice number that OCR misread with high confidence.
- Not tested on real handwriting.
- One shared password, so the history says "a person", not who.

## Run it yourself

You need Python 3.12 and Node 20.9 or newer. The first upload downloads the OCR models.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env.local          # then set APP_PASSWORD, at least 10 characters
.venv/bin/python dev.py             # the API, with its own Postgres in .data/
```

In a second terminal:

```bash
cd web
npm install
npm run dev                         # then open http://localhost:3000
```

| Setting in `.env.local` | Needed? |
|---|---|
| `APP_PASSWORD` | Yes. It opens the website. |
| `DATABASE_URL` | Only to use another Postgres, such as Supabase |
| `OPENROUTER_API_KEY` | Only for help with unknown layouts. The invoice's text is then sent to OpenRouter and the model's provider. |

Without a key, or when the free limit runs out, those invoices simply go to a person.

## Try the samples

Everything in `samples/` is fictional. Upload 7 to 10 in order to see the fraud checks.

| File | What happens |
|---|---|
| `1_clean.png` | Approved |
| `2_wrong_total.png` | Held: the printed total is wrong |
| `3_bad_photo.png` | Held: a GSTIN was misread, with a fix offered |
| `4_duplicate.png` | Held: same vendor and number as the first |
| `5_wrong_tax_type.png` | Held: CGST + SGST on a sale between states |
| `6_new_layout.png` | Uses the LLM, then goes to a person |
| `7_first_bank_account.png` | Held once, to confirm a new vendor's account |
| `8_same_bank_account.png` | Approved, if you approved 7 |
| `9_changed_bank_account.png` | **Stopped:** the bank account changed |
| `10_altered_amount.png` | **Stopped:** the QR code has a smaller total |

The sample QR codes are signed with a throwaway key (`samples/test_public_key.pem`), so they are not real e-invoices.

## Test and measure

```bash
.venv/bin/python -m pytest -q       # 59 tests, no OCR models or API key needed
.venv/bin/python ocr.py             # read every sample
.venv/bin/python ocr.py --raw       # the same, without turning pages upright
.venv/bin/python score.py           # is the text right?
.venv/bin/python evaluate.py        # are the fields and decisions right?
.venv/bin/python llm.py             # today's free AI requests, without using one
```

## Deploy

`vercel.json` runs the website and API as two services in one Vercel project. The API uses the `Dockerfile`, which has the OCR models
packed in. Add the three settings above to the project first, and set `regions` to the one nearest your database.
