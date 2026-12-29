"""Draw four fictional invoices from one vendor to test the fraud checks. Usage: python make_fraud_invoices.py <temp_dir>

Their QR codes copy the government's format but are signed with a throwaway key, so they are not real e-invoices.
"""
import base64
import json
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

import jwt
import numpy as np
import zxingcpp
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image

from make_invoices import BUYER, draw, gstin, html

DECCAN = ("Deccan Office Mart", "Indiranagar, Bengaluru, Karnataka", gstin("29GGGGG0000G1Z"))
USUAL, CHANGED = ("50200012344821", "DEMO0001234"), ("30911122239077", "FAKE0005678")
CABINET = "Filing cabinet"
# file, number, date, printed items, account, total registered in the QR code
INVOICES = [
    ("7_first_bank_account", "DM/26-27/101", "14 Dec 2026", [(CABINET, 2, 8000)], USUAL, 18880),
    ("8_same_bank_account", "DM/26-27/102", "17 Dec 2026", [("Whiteboard", 4, 2500)], USUAL, 11800),
    ("9_changed_bank_account", "DM/26-27/103", "21 Dec 2026", [("Office desk", 3, 6000)], CHANGED, 21240),
    ("10_altered_amount", "DM/26-27/104", "23 Dec 2026", [(CABINET, 5, 8000)], USUAL, 18880),  # was 2 cabinets
]


def qr_image(key, number, date, total):
    data = {"SellerGstin": DECCAN[2], "BuyerGstin": BUYER[2], "DocNo": number, "DocTyp": "INV",
            "DocDt": f"{datetime.strptime(date, '%d %b %Y'):%d/%m/%Y}", "TotInvVal": total, "ItemCnt": 1,
            "MainHsnCode": "9403", "Irn": "0" * 64, "IrnDt": "2026-12-01 10:00:00"}
    token = jwt.encode({"data": json.dumps(data), "iss": "TEST"}, key, "RS256")
    code = zxingcpp.write_barcode_to_image(zxingcpp.create_barcode(token, zxingcpp.BarcodeFormat.QRCode, ec_level="L"), scale=3)
    png = BytesIO()
    Image.fromarray(np.array(code)).save(png, "PNG")
    return f'<img style="float:left;width:300px;margin-top:20px" src="data:image/png;base64,{base64.b64encode(png.getvalue()).decode()}">'


if __name__ == "__main__":
    key = rsa.generate_private_key(65537, 2048)
    public = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    (Path(__file__).resolve().parent / "test_public_key.pem").write_bytes(public)
    for name, number, date, items, (account, ifsc), total in INVOICES:
        bank = f'<div style="margin:24px 0 0 340px;line-height:1.6"><b>Bank details</b><br>A/c No: {account}<br>IFSC: {ifsc}</div>'
        draw(name, html(DECCAN, number, date, items, "IGST", None, "#5b2a86", "Arial", qr_image(key, number, date, total), bank), Path(sys.argv[1]).resolve())
