"""Draw fictional GST invoices as PNGs. Usage: python make_invoices.py <temp_dir>"""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent
CHROME = str(next((Path.home() / "Library/Caches/ms-playwright").glob("chromium_headless_shell-*/*/chrome-headless-shell")))
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin(first14):
    total = 0
    for i, ch in enumerate(first14):
        p = ALPHABET.index(ch) * (1 + i % 2)
        total += p // 36 + p % 36
    return first14 + ALPHABET[-total % 36]


assert gstin("27AAPFU0939F1Z") == "27AAPFU0939F1ZV"  # widely published example

BUYER = ("Demo Retail Pvt Ltd", "Andheri East, Mumbai, Maharashtra", gstin("27AAAAA0000A1Z"))
SHARMA = ("Sharma Traders", "Dadar West, Mumbai, Maharashtra", gstin("27BBBBB0000B1Z"))
PAPER = [("A4 paper (ream)", 20, 250), ("Printer toner", 2, 3500), ("Box files", 50, 40)]

# file, vendor, number, date, items, tax type, printed total (None = correct), colour, font
INVOICES = [
    ("1_clean", SHARMA, "ST/26-27/0148", "04 Dec 2026", PAPER, "CGST", None, "#1f4e79", "Arial"),
    ("2_wrong_total", ("Nilgiri Office Supplies", "Jayanagar, Bengaluru, Karnataka", gstin("29CCCCC0000C1Z")),
     "NOS-2093", "09 Dec 2026", [("Office chair", 3, 4500), ("Desk lamp", 5, 800)], "IGST", 26050, "#2e6b3f", "Georgia"),
    ("3_bad_photo", ("Patel Packaging", "Navrangpura, Ahmedabad, Gujarat", gstin("24DDDDD0000D1Z")),
     "PP/781", "11 Dec 2026", [("Carton box", 200, 18), ("Packing tape", 24, 45), ("Bubble wrap roll", 4, 650)],
     "IGST", None, "#222222", "Courier New"),
    ("4_duplicate", SHARMA, "ST/26-27/0148", "18 Dec 2026", PAPER, "CGST", None, "#1f4e79", "Arial"),
    ("5_wrong_tax_type", ("Capital Electricals", "Karol Bagh, New Delhi, Delhi", gstin("07EEEEE0000E1Z")),
     "CE-0562", "15 Dec 2026", [("LED panel light", 10, 1200), ("Extension board", 8, 500)], "CGST", None, "#8a3b12", "Verdana"),
]


def money(x):
    return f"&#8377;{x:,.2f}"


def html(vendor, number, date, items, tax, printed, colour, font, qr="", bank=""):
    taxable = sum(q * r for _, q, r in items)
    taxes = [("IGST 18%", taxable * .18)] if tax == "IGST" else [("CGST 9%", taxable * .09), ("SGST 9%", taxable * .09)]
    total = printed or taxable + sum(v for _, v in taxes)
    rows = "".join(f"<tr><td>{n}</td><td>{q}</td><td>{money(r)}</td><td>{money(q*r)}</td></tr>" for n, q, r in items)
    sums = "".join(f"<div><span>{k}</span><span>{money(v)}</span></div>" for k, v in [("Taxable amount", taxable), *taxes])
    return f"""<meta charset=utf-8><style>
    body{{margin:0;padding:50px;width:800px;height:900px;box-sizing:border-box;font:17px '{font}';color:#222;background:#fff}}
    h1{{color:{colour};margin:0 0 6px;font-size:32px}} .top,.sums div{{display:flex;justify-content:space-between}}
    .top{{border-bottom:3px solid {colour};padding-bottom:18px;line-height:1.5}} .right{{text-align:right}}
    .bill{{margin:24px 0;line-height:1.5}} table{{width:100%;border-collapse:collapse}}
    th{{background:{colour};color:#fff}} th,td{{padding:11px;text-align:right;border-bottom:1px solid #ccc}}
    th:first-child,td:first-child{{text-align:left}} .sums{{width:360px;margin:22px 0 0 auto;line-height:2}}
    .total{{font-weight:bold;font-size:21px;border-top:2px solid {colour}}} .foot{{margin-top:60px;color:#777;font-size:14px}}
    </style><div class=top><div><h1>{vendor[0]}</h1>{vendor[1]}<br>GSTIN: {vendor[2]}</div>
    <div class=right><b>TAX INVOICE</b><br>No: {number}<br>Date: {date}</div></div>
    <div class=bill><b>Bill to</b><br>{BUYER[0]}<br>{BUYER[1]}<br>GSTIN: {BUYER[2]}<br>Place of supply: Maharashtra (27)</div>
    <table><tr><th>Item</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>{rows}</table>
    {qr}<div class=sums>{sums}<div class=total><span>Total</span><span>{money(total)}</span></div></div>{bank}
    <div class=foot>SAMPLE - fictional invoice for software testing. Not a real transaction.</div>"""


def bad_photo(path):
    """Tilt, shadow and blur, like a rushed phone photo."""
    page = Image.open(path).convert("RGBA").rotate(-5, expand=True, resample=Image.BICUBIC)
    photo = Image.new("RGBA", (page.width + 60, page.height + 60), "#6b5138")
    photo.alpha_composite(page, (30, 30))
    shade = Image.new("L", photo.size, 0)
    ImageDraw.Draw(shade).polygon([(photo.width * .55, 0), (photo.width, 0), (photo.width, photo.height), (photo.width * .3, photo.height)], fill=120)
    photo.paste("#1a1410", (0, 0), shade.filter(ImageFilter.GaussianBlur(70)))
    photo.convert("RGB").filter(ImageFilter.GaussianBlur(1.5)).save(path)


def draw(name, markup, tmp):
    page, png = tmp / f"{name}.html", OUT / f"{name}.png"
    page.write_text(markup)
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--window-size=800,900",
                    f"--user-data-dir={tmp / 'chrome'}", f"--screenshot={png}", page.as_uri()],
                   check=True, capture_output=True, timeout=60)
    return png


if __name__ == "__main__":
    for name, *invoice in INVOICES:
        png = draw(name, html(*invoice), Path(sys.argv[1]).resolve())
        if name == "3_bad_photo":
            bad_photo(png)
