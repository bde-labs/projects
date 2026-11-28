import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

_TIMESTAMP = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,6}))?(Z|[+-][0-9]{2}:[0-9]{2})\Z')
_DATE = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})\Z')


def parse_timestamp(text: str) -> Optional[datetime]:
    match = _TIMESTAMP.match(text)
    if not match:
        return None
    parts = match.groups()
    offset = parts[7]
    try:
        if offset == 'Z':
            zone = timezone.utc
        else:
            hours, minutes = int(offset[1:3]), int(offset[4:6])
            if hours > 23 or minutes > 59:
                return None
            delta = timedelta(hours=hours, minutes=minutes)
            zone = timezone(delta if offset[0] == '+' else -delta)
        value = datetime(*(int(part) for part in parts[:6]), microsecond=int((parts[6] or '').ljust(6, '0') or '0'), tzinfo=zone)
        return value.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def parse_period_end(text: str) -> Optional[datetime]:
    match = _DATE.match(text)
    if match:
        try:
            return datetime(*(int(part) for part in match.groups()), tzinfo=timezone.utc)
        except ValueError:
            return None
    return parse_timestamp(text)


def parse_value(text: str) -> Optional[Decimal]:
    try:
        value = Decimal(text)
        return value if value.is_finite() else None
    except InvalidOperation:
        return None
