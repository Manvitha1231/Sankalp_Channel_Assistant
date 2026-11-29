"""Conservative, source-grounded extraction; untrusted email never changes rules."""

import calendar
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pydantic import BaseModel, ConfigDict, Field

BATCH = re.compile(r"\b[A-Z][0-9][A-Z0-9]{6}\b", re.I)
INVOICE = re.compile(r"\bINV[/-][A-Z]\d{2}[/-]\d{4}[/-]\d{6}\b", re.I)
CLAIM = re.compile(r"\bCLM-\d{4}-\d{5}\b", re.I)
NUMBER = r"(?<![\w.])([+-]?\d[\d,]*(?:\.\d+)?)"


def pack_quantity(value):
    try:
        qty = Decimal(value.replace(",", ""))
        return int(qty) if qty == qty.to_integral_value() and 0 < qty <= 10_000_000 else None
    except InvalidOperation:
        return None


class ExtractedLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_text: str = Field(min_length=1, max_length=3000)
    batch_no: str = ""
    qty: int | None = Field(default=None, ge=1, le=10000000)
    unit: str = ""
    invoice_no: str = ""
    claimed_expiry: str = ""
    conversion: str = ""


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lines: list[ExtractedLine] = Field(default_factory=list, max_length=40)


def expiry_in_text(text: str) -> str:
    m = re.search(r"exp(?:iry|iring|ired)?\s*[:=]?\s*([\w/-]+(?:\s+\d{4})?)", text, re.I)
    value = m.group(1).strip() if m else ""
    if "|" in text:
        parts = text.split("|")
        if len(parts) >= 4:
            value = parts[2].strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%b-%y", "%b-%Y", "%b %Y", "%B %Y", "%m/%Y"):
        try:
            d = datetime.strptime(value, fmt)
            if not fmt.startswith("%d"):
                d = d.replace(day=calendar.monthrange(d.year, d.month)[1])
            return d.date().isoformat()
        except ValueError:
            pass
    return ""


def extract_literal(text: str) -> list[dict]:
    lines = []
    for sentence in text.replace("\\n", "\n").splitlines():
        found = list(BATCH.finditer(sentence))
        if not found:
            continue
        if len(found) > 1:
            for batch in found:
                lines.append(
                    {
                        "source_text": sentence.strip(),
                        "batch_no": batch[0].upper(),
                        "qty": None,
                        "unit": "ambiguous multi-item line",
                        "invoice_no": "",
                        "claimed_expiry": "",
                        "conversion": "",
                    }
                )
            continue
        batch = found[0]
        qty = None
        unit = ""
        conversion = ""
        boxes = re.search(
            NUMBER + r"\s+boxes\s*\(\s*([+-]?\d[\d,]*(?:\.\d+)?)\s+strips?\s+each\s*\)", sentence, re.I
        )
        units = re.search(NUMBER + r"\s*(strips?|packs?|bottles?|tubes?|capsules?)\b", sentence, re.I)
        explicit = re.search(r"\bqty\s*[:=]?\s*([+-]?\d[\d,]*(?:\.\d+)?)\b", sentence, re.I)
        if boxes:
            a, b = pack_quantity(boxes[1]), pack_quantity(boxes[2])
            qty = pack_quantity(str(a * b)) if a and b else None
            unit = "strips"
            conversion = f"{boxes[1]} boxes × {boxes[2]} strips"
        elif units:
            qty = pack_quantity(units[1])
            unit = units[2].lower()
        elif explicit:
            qty = pack_quantity(explicit[1])
            unit = "unspecified"
        elif "|" in sentence:
            parts = sentence.split("|")
            if len(parts) >= 4 and parts[3].strip().isdigit():
                qty = pack_quantity(parts[3].strip())
                unit = "unspecified"
        invoice = INVOICE.search(sentence)
        lines.append(
            {
                "source_text": sentence.strip(),
                "batch_no": batch[0].upper(),
                "qty": qty,
                "unit": unit,
                "invoice_no": invoice[0].upper() if invoice else "",
                "claimed_expiry": expiry_in_text(sentence),
                "conversion": conversion,
            }
        )
    return lines


def grounded_model_lines(parsed: Extraction, original: str) -> list[dict]:
    """Accept only quoted spans; re-derive all exact fields in code, not from model output."""
    accepted = []
    for proposed in parsed.lines:
        if proposed.source_text not in original:
            raise ValueError("Model supplied an unsupported source span.")
        literal = extract_literal(proposed.source_text)
        if not literal:
            raise ValueError("Model fields could not be grounded in the quoted source.")
        accepted.extend(literal)
    return accepted
