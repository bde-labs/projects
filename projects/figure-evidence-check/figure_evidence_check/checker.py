"""Ordered checks for a figure answer and its cited page."""

from decimal import Decimal, InvalidOperation
import math
import re

NUMBER = r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
FORMATTED = re.compile(rf'(?:[+-]?\$?{NUMBER}|\(\$?{NUMBER}\))\Z')
TOKEN = re.compile(
    rf'\(\$?{NUMBER}\)|(?:(?<!\S)|(?<=[(\[:=]))[+-]\$?{NUMBER}(?!\w|[.,]\d)|(?<![\w.,+\-$])\$?{NUMBER}(?!\w|[.,]\d)'
)
SCALE = re.compile(r'\b(thousands|millions|billions)\b', re.IGNORECASE)


def decimal_number(text: str) -> Decimal:
    """Convert a valid formatted number to an exact decimal."""
    negative = text.startswith('(')
    cleaned = text.strip('()').replace('$', '').replace(',', '')
    result = Decimal(cleaned)
    return result.copy_negate() if negative else result


def tokens(text: str) -> list[Decimal]:
    return [decimal_number(match.group()) for match in TOKEN.finditer(text)]


def normalized(text: str) -> str:
    return ' '.join(text.split())


def check(answer: object, pages: dict[str, str]) -> str:
    if answer == 'not_found':
        return 'pass'
    if not isinstance(answer, dict):
        return 'fail:parse'
    if answer.get('status') == 'not_found' or answer.get('not_found') is True:
        return 'pass'
    if not {'value', 'scale', 'page', 'quote', 'units_quote', 'column_quote'} <= answer.keys():
        return 'fail:parse'
    value, scale, page = answer['value'], answer['scale'], answer['page']
    quote, units, column = answer['quote'], answer['units_quote'], answer['column_quote']
    if isinstance(value, bool):
        return 'fail:parse'
    try:
        if isinstance(value, int):
            number = Decimal(value)
        elif isinstance(value, float) and math.isfinite(value):
            number = Decimal(str(value))
        elif isinstance(value, str) and FORMATTED.fullmatch(value):
            number = decimal_number(value)
        else:
            return 'fail:parse'
    except (InvalidOperation, ValueError):
        return 'fail:parse'
    if (not isinstance(scale, str) or scale.lower() not in {'thousands', 'millions', 'billions'}
            or isinstance(page, bool) or not isinstance(page, (int, str))
            or (isinstance(page, str) and not page.strip())
            or not isinstance(quote, str) or not quote.strip()
            or (units is not None and not isinstance(units, str))
            or (column is not None and not isinstance(column, str))):
        return 'fail:parse'
    page_text = pages.get(str(page))
    if page_text is None:
        return 'fail:page_shown'
    page_normal = normalized(page_text)
    if normalized(quote) not in page_normal:
        return 'fail:quote_verbatim'
    numbers = tokens(quote)
    if number not in numbers:
        return 'fail:value_in_quote'
    if not SCALE.search(page_text):
        return 'ambiguous:units_unstated'
    if not units or not normalized(units) or normalized(units) not in page_normal:
        return 'fail:units_not_on_page'
    if {word.lower() for word in SCALE.findall(units)} != {scale.lower()}:
        return 'fail:units_mismatch'
    if len(numbers) > 1:
        if not column or not normalized(column):
            return 'ambiguous:column'
        if normalized(column) not in page_normal:
            return 'fail:column_not_on_page'
    return 'pass'
