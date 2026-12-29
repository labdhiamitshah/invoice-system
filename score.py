"""Compare OCR results with samples/truth.json. Run ocr.py first, with and without --raw."""
import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRUTH = json.loads((HERE / "samples" / "truth.json").read_text())


def value(text):
    """Drop the printed label and currency sign: 'No: PP/781' -> 'PP/781', '₹40.00' -> '40.00'."""
    return re.sub(r"^((No|Date|GSTIN(/UIN)?|A/c No|IFSC):|[^\w\s])\s*", "", text).strip()


def expected(invoice):
    for field, answer in invoice.items():
        if field == "items":
            for item in answer:
                yield from item.items()
        elif answer:
            yield field, answer


def score(invoice, lines):
    """Return how many values were expected, and the ones OCR did not read exactly."""
    answers, found, missed = list(expected(invoice)), Counter(value(l["text"]) for l in lines), []
    for field, answer in answers:
        if found[answer]:
            found[answer] -= 1
        else:
            missed.append((field, answer))
    return len(answers), missed


assert value("₹40.00") == "40.00" and value("No: PP/781") == "PP/781" and value("7800.00") == "7800.00"
assert score({"total": "5.00", "igst": None}, [{"text": "€5.00"}]) == (1, [])
assert score({"a": "5.00", "b": "5.00"}, [{"text": "5.00"}]) == (2, [("b", "5.00")])

if __name__ == "__main__":
    for folder in ("raw", "straightened"):
        right = total = 0
        print(f"\n{folder.upper()}")
        results = sorted((HERE / "results" / folder).glob("*.json"))
        if not results:
            raise SystemExit(f"No results in results/{folder}. Run ocr.py first.")
        for path in results:
            lines = json.loads(path.read_text())
            count, missed = score(TRUTH[path.stem.split("__")[0]], lines)
            right, total = right + count - len(missed), total + count
            print(f"  {path.stem:<32}{count - len(missed)}/{count}")
            for field, answer in missed:
                near = max(lines, key=lambda l: SequenceMatcher(None, answer, value(l["text"])).ratio(), default=None)
                if near:
                    print(f"      {field}: {answer}   closest text: {near['text']} ({near['confidence']:.0%})")
        print(f"  Exactly right: {right}/{total} ({right / total:.0%})")
