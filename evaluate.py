"""Score our own rules (no AI) and the approve/review decision on every sample. Run ocr.py first."""
import json
from pathlib import Path

from checks import check
from fields import Invoice, extract, parse_amount, parse_date, parse_quantity

HERE = Path(__file__).resolve().parent
AMOUNTS = ("taxable", "cgst", "sgst", "igst", "total")


def truth():
    answers = json.loads((HERE / "samples" / "truth.json").read_text())
    for answer in answers.values():
        answer["invoice_date"] = parse_date(answer["invoice_date"])
        for part in (answer, *answer["items"]):
            for field in part.keys() & {*AMOUNTS, "quantity", "rate", "amount"}:
                part[field] = part[field] and (parse_quantity if field == "quantity" else parse_amount)(part[field])
    return {name: Invoice(**answer) for name, answer in answers.items()}


def flat(invoice):
    values = invoice.model_dump(exclude={"items", "supply_state"})
    for i, item in enumerate(invoice.items):
        values |= {f"items.{i}.{field}": value for field, value in item}
    return values


if __name__ == "__main__":
    answers, right, total, unsafe, delayed = truth(), 0, 0, [], []
    files = sorted((HERE / "results" / "straightened").glob("*.json"))
    if not files:
        raise SystemExit("No results yet. Run ocr.py first.")
    for path in files:
        base = path.stem.split("__")[0]
        want = flat(answers[base])
        invoice, sources = extract(json.loads(path.read_text()))
        got = flat(invoice)
        wrong = [f for f in want.keys() | got.keys() if want.get(f) != got.get(f)]
        approved = all(c.passed for c in check(invoice, sources, duplicate_of=1 if base == "4_duplicate" else None))
        right, total = right + len(want) - len(want.keys() & set(wrong)), total + len(want)
        if approved and (wrong or base != "1_clean"):
            unsafe.append(path.stem)
        if not approved and base == "1_clean":
            delayed.append(path.stem)
        print(f"{path.stem:<32}{'approved' if approved else 'review':<10}wrong fields: {', '.join(sorted(wrong)) or 'none'}")
    print(f"\nFields right: {right}/{total} ({right / total:.0%})")
    print(f"Approved but should not be: {len(unsafe)} {unsafe}")
    print(f"Good invoices sent to review: {len(delayed)} {delayed}")
