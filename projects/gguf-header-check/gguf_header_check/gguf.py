from typing import List, NamedTuple, Optional, Tuple


class Report(NamedTuple):
    findings: List[Tuple[str, str]]
    info: List[Tuple[str, str]]
    tensors: int
    metadata: int


class Stop(Exception):
    pass


class Parser:
    def __init__(self, data: bytes, size: int) -> None:
        self.data = data
        self.size = size
        self.pos = 0
        self.findings: List[Tuple[str, str]] = []
        self.info: List[Tuple[str, str]] = []
        self.metadata = 0
        self.tensors = 0

    def fail(self, rule: str, detail: str) -> None:
        self.findings.append((rule, detail))
        raise Stop()

    def ensure(self, count: int, detail: str) -> None:
        if self.pos + count > self.size:
            self.fail('table-exceeds-file', detail)
        if self.pos + count > len(self.data):
            self.fail('header-too-large', 'tables extend past the first 67108864 bytes read')

    def number(self, width: int, field: str) -> int:
        p = self.pos
        self.ensure(width, f'{field} at offset {p} needs {width} bytes but only {self.size - p} remain')
        self.pos += width
        return int.from_bytes(self.data[p:self.pos], 'little')

    def string(self, kind: str) -> Tuple[bytes, int]:
        p = self.pos
        length = self.number(8, kind + ' length')
        self.ensure(length, f'{kind} length {length} at offset {p} needs {length} bytes but only {self.size - p} remain')
        result = self.data[self.pos:self.pos + min(length, 200)]
        self.pos += length
        return result, length

    def value(self, typ: int, key: str, depth: int = 0, in_array: bool = False) -> Optional[int]:
        widths = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
        if typ > 12:
            self.fail('unknown-value-type', f'key {key} has unknown value type {typ}')
        if typ in widths:
            value = self.number(widths[typ], 'bool value' if typ == 7 and not in_array else 'value')
            if typ == 7 and not in_array and value > 1:
                self.findings.append(('bad-bool', f'key {key} bool value is {value}, not 0 or 1'))
            return value
        if typ == 8:
            self.string('string value')
            return None
        if depth >= 4:
            self.fail('unknown-value-type', f'key {key} nests arrays deeper than 4')
        item = self.number(4, 'array type')
        if item > 12:
            self.fail('unknown-value-type', f'key {key} has unknown value type {item}')
        p = self.pos
        count = self.number(8, 'array length')
        width = widths.get(item, 8 if item == 8 else 12)
        needed = count * width
        self.ensure(needed, f'array length {count} at offset {p} needs {needed} bytes but only {self.size - p} remain')
        if item in widths:
            self.pos += needed
        else:
            for _ in range(count):
                self.value(item, key, depth + 1, True)
        return None


def display(raw: bytes) -> str:
    text = raw.decode('utf-8', errors='replace').encode('unicode_escape').decode('ascii')
    return text[:40] + ('...' if len(text) > 40 else '')


def analyze(data: bytes, file_size: int) -> Report:
    p = Parser(data, file_size)
    entries: List[Tuple[str, List[int], int, int]] = []
    alignment: Optional[int] = 32
    alignment_seen = False
    try:
        if data[:min(4, file_size)] != b'GGUF':
            p.fail('bad-magic', 'first four bytes are not GGUF')
        p.pos = 4
        version = p.number(4, 'version')
        if version in (0x02000000, 0x03000000):
            p.fail('possibly-big-endian', f'version reads as {version >> 24} in big-endian order')
        if version not in (2, 3):
            p.fail('unsupported-version', f'version {version} is not 2 or 3')
        tc = p.number(8, 'tensor_count')
        mc = p.number(8, 'metadata_kv_count')
        for count, width, field, offset in ((tc, 24, 'tensor_count', 8), (mc, 13, 'metadata_kv_count', 16)):
            if count * width > file_size - 24:
                p.fail('table-exceeds-file', f'{field} {count} at offset {offset} needs {count * width} bytes but only {file_size - 24} remain')
        for _ in range(mc):
            raw, length = p.string('key')
            key = display(raw)
            if length > 65535:
                p.findings.append(('key-too-long', f'key {key} is {length} bytes, above 65535'))
            typ = p.number(4, 'value type')
            value = p.value(typ, key)
            if raw == b'general.alignment' and length == len(raw) and not alignment_seen:
                alignment_seen = True
                alignment = value if typ == 4 else None
            p.metadata += 1
        for _ in range(tc):
            raw, length = p.string('tensor name')
            name = display(raw)
            if length > 64:
                p.findings.append(('name-too-long', f'tensor {name} name is {length} bytes, above 64'))
            nd = p.number(4, 'n_dimensions')
            if not 1 <= nd <= 4:
                p.fail('bad-dimensions', f'tensor {name} has n_dimensions {nd}, not 1 to 4')
            dims = [p.number(8, 'dimension') for _ in range(nd)]
            typ = p.number(4, 'tensor type')
            offset = p.number(8, 'tensor offset')
            entries.append((name, dims, typ, offset))
            p.tensors += 1
        widths = {0: 4, 1: 2, 24: 1, 25: 2, 26: 4, 27: 8, 28: 8, 30: 2}
        sizes: List[Optional[int]] = []
        maximum = 2**64 - 1
        for name, dims, typ, offset in entries:
            count = 1
            for dim in dims:
                count *= dim
            if count > 2**63 - 1:
                p.findings.append(('size-overflow', f'tensor {name} element count {count} is above {2**63 - 1}'))
            size = count * widths[typ] if typ in widths else None
            sizes.append(size)
            if size is not None and size > maximum:
                p.findings.append(('size-overflow', f'tensor {name} byte size {size} is above {maximum}'))
        fixed = [size for size in sizes if size is not None]
        if all(size <= maximum for size in fixed) and sum(fixed) > maximum:
            p.findings.append(('size-overflow', f'total tensor byte size {sum(fixed)} is above {maximum}'))
        if alignment is None:
            p.findings.append(('bad-alignment', 'general.alignment is not a UINT32'))
        elif alignment == 0 or alignment % 8:
            p.findings.append(('bad-alignment', f'general.alignment is {alignment}, not a nonzero multiple of 8'))
            alignment = None
        if alignment is not None:
            start = ((p.pos + alignment - 1) // alignment) * alignment
            for (name, dims, typ, offset), size in zip(entries, sizes):
                if offset % alignment:
                    p.findings.append(('offset-misaligned', f'tensor {name} offset {offset} is not a multiple of {alignment}'))
                if size is not None and start + offset + size > file_size:
                    p.findings.append(('offset-out-of-bounds', f'tensor {name} ends at {start + offset + size} but the file has {file_size} bytes'))
        ranges = sorted((entry[3], i, size) for i, (entry, size) in enumerate(zip(entries, sizes)) if size is not None and 0 < size <= maximum)
        for first, second in zip(ranges, ranges[1:]):
            if second[0] < first[0] + first[2]:
                p.findings.append(('tensor-overlap', f'tensors {entries[first[1]][0]} and {entries[second[1]][0]} overlap'))
        for name, dims, typ, offset in entries:
            if typ not in widths:
                p.info.append(('size-not-checked', f'tensor {name} type {typ} is not a fixed-width type'))
    except Stop:
        pass
    return Report(p.findings, p.info, p.tensors, p.metadata)
