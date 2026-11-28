import re
from typing import Dict, List, NamedTuple, Optional
from hmda_lar_check.rows import lei_check_ok, real_date, uli_valid


class Finding(NamedTuple):
    row: int
    kind: str
    detail: str


ORDER = ('S300', 'field-count', 'S304', 'V600', 'S301', 'LEI-CHECKDIGIT', 'V608', 'V609', 'S306', 'V610', 'V619')
LEI = re.compile(r'\A[A-Za-z0-9]{20}\Z')
IDENTIFIER = re.compile(r'\A[A-Za-z0-9]{1,45}\Z')


def check_rows(rows: List[List[str]]) -> List[Finding]:
    findings = []  # type: List[Finding]
    seen = {}  # type: Dict[str, int]
    trans = rows[0] if rows and len(rows[0]) == 15 else None
    year = None  # type: Optional[str]
    if trans is not None and re.match(r'\A[0-9]{4}\Z', trans[2]):
        year = trans[2]
    for index, row in enumerate(rows):
        number = index + 1
        def add(kind: str, detail: str) -> None:
            findings.append(Finding(number, kind, detail))
        if not row or row[0] != ('1' if index == 0 else '2'):
            add('S300', 'record identifier must be 1 on the first row and 2 on later rows')
        expected = 15 if index == 0 else 110
        if len(row) != expected:
            add('field-count', 'expected {} fields, found {}'.format(expected, len(row)))
            continue
        if index == 0:
            count = row[12]
            if not re.match(r'\A(?:0|[1-9][0-9]*)\Z', count):
                add('S304', 'entry count (field 13) is not a whole number')
            elif count != str(len(rows) - 1):
                add('S304', 'entry count is {} but the file has {} LAR rows'.format(count, len(rows) - 1))
            if not LEI.match(row[14]):
                add('V600', 'LEI (field 15) is not 20 alphanumeric characters')
            elif not lei_check_ok(row[14]):
                add('LEI-CHECKDIGIT', 'LEI (field 15) fails the ISO 17442 check digit')
            if year is None:
                add('V619', 'calendar year (field 3) is not four digits; year checks skipped')
            continue
        lei, identifier, application, action, action_date = row[1], row[2], row[3], row[10], row[11]
        if not LEI.match(lei):
            add('V600', 'LEI (field 2) is not 20 alphanumeric characters')
        elif (trans is None or lei != trans[14]) and not lei_check_ok(lei):
            add('LEI-CHECKDIGIT', 'LEI (field 2) fails the ISO 17442 check digit')
        if trans is not None and lei != trans[14]:
            add('S301', 'LEI (field 2) differs from the transmittal sheet LEI')
        if not IDENTIFIER.match(identifier):
            add('V608', 'identifier (field 3) is not 1 to 45 alphanumeric characters')
        elif len(identifier) >= 23:
            if not uli_valid(identifier):
                add('V608', 'ULI (field 3) fails the check digit')
            if action == '1':
                key = identifier.upper()
                if key in seen:
                    add('S306', 'ULI (field 3) repeats row {}; both have Action Taken 1'.format(seen[key]))
                else:
                    seen[key] = number
        elif identifier.upper() in ('NA', 'EXEMPT', '1111'):
            add('V609', 'NULI (field 3) is NA, Exempt or 1111')
        app_valid = real_date(application)
        if not app_valid and application != 'NA':
            add('V610', 'Application Date (field 4) is not a real YYYYMMDD date or NA')
        elif application == 'NA' and action != '6':
            add('V610', 'Application Date is NA but Action Taken (field 11) is not 6')
        elif app_valid and action == '6':
            add('V610', 'Action Taken (field 11) is 6 but Application Date is not NA')
        if not real_date(action_date):
            add('V619', 'Action Taken Date (field 12) is not a real YYYYMMDD date')
        else:
            if year is not None and action_date[:4] != year:
                add('V619', 'Action Taken Date is not in calendar year {}'.format(year))
            if action in ('1', '2', '3', '4', '5', '7', '8') and app_valid and action_date < application:
                add('V619', 'Action Taken Date is before Application Date')
    return sorted(findings, key=lambda finding: (finding.row, ORDER.index(finding.kind), finding.detail))
