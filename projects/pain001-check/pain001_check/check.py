import re
from decimal import Decimal, localcontext
from typing import List, NamedTuple, Optional, Tuple
from xml.etree.ElementTree import Element

from .parse import escape, local_name


class Report(NamedTuple):
    findings: List[Tuple[str, str]]
    payments: int
    batches: int


def child(element: Optional[Element], name: str) -> Optional[Element]:
    if element is not None:
        for item in element:
            if local_name(item.tag) == name:
                return item
    return None


def descendants(element: Element, name: str) -> List[Element]:
    return [item for item in element.iter() if item is not element and local_name(item.tag) == name]


def analyze(init: Element) -> Report:
    findings = []  # type: List[Tuple[str, str]]
    batches = [item for item in init if local_name(item.tag) == "PmtInf"]
    payments = descendants(init, "CdtTrfTxInf")

    def reference(element: Optional[Element], where: str, field: str) -> None:
        if element is None:
            return
        value = element.text or ""
        shown = escape(value)
        if re.fullmatch(r"[A-Za-z0-9/?:().,'+ \-]*\Z", value) is None:
            findings.append(("reference-chars", f"{where} {field} {shown} has a character outside the EPC Latin set"))
        if value.startswith("/") or value.endswith("/"):
            findings.append(("reference-chars", f"{where} {field} {shown} starts or ends with /"))
        if "//" in value:
            findings.append(("reference-chars", f"{where} {field} {shown} contains //"))

    def number(element: Optional[Element], where: str, field: str, whole: bool = False) -> Optional[Decimal]:
        if element is None:
            findings.append(("missing-field", f"{where} {field} is missing"))
            return None
        value = element.text or ""
        pattern = r"[0-9]{1,15}\Z" if whole else r"[0-9]+(?:\.[0-9]+)?\Z"
        if (not whole and len(value) > 40) or re.fullmatch(pattern, value) is None:
            kind = "whole number" if whole else "plain decimal number"
            findings.append(("bad-number", f"{where} {field} {escape(value)} is not a {kind}"))
            return None
        result = Decimal(value)
        if not whole and "." in value and len(value.split(".", 1)[1].rstrip("0")) > 2:
            findings.append(("amount-format", f"{where} {field} {escape(value)} has more than two decimal places"))
        return result

    header = child(init, "GrpHdr")
    group_count = None  # type: Optional[Decimal]
    group_sum = None  # type: Optional[Decimal]
    if header is None:
        findings.append(("missing-field", "GrpHdr is missing"))
    else:
        reference(child(header, "MsgId"), "GrpHdr", "MsgId")
        group_count = number(child(header, "NbOfTxs"), "GrpHdr", "NbOfTxs", True)
        group_sum = number(child(header, "CtrlSum"), "GrpHdr", "CtrlSum")

    with localcontext() as context:
        context.prec = 200
        totals = []  # type: List[Decimal]
        all_valid = True
        batch_payment_ids = set()  # type: set
        for index, batch in enumerate(batches, 1):
            where = f"PmtInf {index}"
            reference(child(batch, "PmtInfId"), where, "PmtInfId")
            count = number(child(batch, "NbOfTxs"), where, "NbOfTxs", True)
            declared = number(child(batch, "CtrlSum"), where, "CtrlSum")
            batch_payments = descendants(batch, "CdtTrfTxInf")
            batch_payment_ids.update(id(payment) for payment in batch_payments)
            amounts = []  # type: List[Decimal]
            valid = True
            for position, payment in enumerate(batch_payments, 1):
                location = f"{where} payment {position}"
                payment_id = child(payment, "PmtId")
                reference(child(payment_id, "InstrId"), location, "InstrId")
                reference(child(payment_id, "EndToEndId"), location, "EndToEndId")
                amount = child(child(payment, "Amt"), "InstdAmt")
                value = number(amount, location, "InstdAmt")
                if value is None:
                    valid = False
                else:
                    amounts.append(value)
                    text = escape(amount.text or "")
                    if value < Decimal("0.01") or value > Decimal("999999999.99"):
                        findings.append(("amount-format", f"{location} InstdAmt {text} is outside 0.01 to 999999999.99"))
                    currency = next((v for k, v in amount.attrib.items() if local_name(k) == "Ccy"), None)
                    if currency != "EUR":
                        shown = escape(currency) if currency is not None else "none"
                        findings.append(("amount-format", f"{location} InstdAmt currency {shown} is not EUR"))
            total = sum(amounts, Decimal(0))
            totals.append(total)
            all_valid = all_valid and valid
            if count is not None and count != len(batch_payments):
                findings.append(("count-mismatch", f"{where} NbOfTxs declares {format(count, 'f')} but it has {len(batch_payments)} payments"))
            if declared is not None and valid and declared != total:
                findings.append(("sum-mismatch", f"{where} CtrlSum declares {format(declared, 'f')} but its payments add up to {format(total, 'f')}"))
        if group_count is not None and group_count != len(payments):
            findings.append(("count-mismatch", f"GrpHdr NbOfTxs declares {format(group_count, 'f')} but the file has {len(payments)} payments"))
        total = sum(totals, Decimal(0))
        if group_sum is not None and all_valid and all(id(p) in batch_payment_ids for p in payments) and group_sum != total:
            findings.append(("sum-mismatch", f"GrpHdr CtrlSum declares {format(group_sum, 'f')} but the payments add up to {format(total, 'f')}"))
    return Report(findings, len(payments), len(batches))
