"""Read the signed QR code that the government's e-invoice system puts on many GST invoices.

The code is a signed token (JWT) with the invoice's main values, so it shows what was originally registered.
"""
import json
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import jwt
import zxingcpp
from pydantic import BaseModel, ValidationError

from fields import parse_date


class SignedQR(BaseModel):
    vendor_gstin: str
    buyer_gstin: str
    number: str
    invoice_date: date
    total: Decimal
    signature: Literal["valid", "invalid", "unchecked"]


def check_signature(token):
    # shortcut: one key. The government changes keys now and then, so accept several once we have the real ones.
    path = os.environ.get("EINVOICE_PUBLIC_KEY_FILE")
    if not path:
        return "unchecked"
    try:
        jwt.decode(token, Path(path).read_text(), algorithms=["RS256"], options={"verify_aud": False})
    except jwt.InvalidTokenError:
        return "invalid"
    return "valid"


def parse(token):
    """The values inside, or None if this is some other QR code, such as a UPI payment one."""
    try:
        data = jwt.decode(token, options={"verify_signature": False})["data"]
        data = json.loads(data) if isinstance(data, str) else data
        return SignedQR(
            vendor_gstin=data["SellerGstin"],
            buyer_gstin=data["BuyerGstin"],
            number=data["DocNo"],
            invoice_date=parse_date(data["DocDt"]),
            total=str(data["TotInvVal"]),
            signature=check_signature(token),
        )
    except (jwt.InvalidTokenError, ValidationError, ValueError, LookupError, TypeError, AttributeError):
        return None


def find_qr(image):
    codes = zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.QRCode)
    return next((qr for code in codes if (qr := parse(code.text))), None)
