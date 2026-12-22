"""Conservative per-character normalization with explicit source mapping."""

import unicodedata
from dataclasses import dataclass, field

_IGNORABLE = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
_DASHES = frozenset("\u2010\u2011\u2012\u2013\u2014\u2212")
_LINE_BREAKS = frozenset("\r\n\x85\u2028\u2029")


@dataclass(frozen=True, slots=True)
class NormalizedText:
    text: str = field(repr=False)
    original_indices: tuple[int, ...] = field(repr=False)

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        if (
            type(start) is not int or type(end) is not int
            or not 0 <= start < end <= len(self.text)
        ):
            raise ValueError("Invalid normalized span")
        return self.original_indices[start], self.original_indices[end - 1] + 1


def normalize(text: str) -> NormalizedText:
    characters = []
    indices = []
    for index, char in enumerate(text):
        if char in _IGNORABLE:
            continue
        if char in _LINE_BREAKS:
            char = "\n"
        elif char.isspace():
            char = " "
        elif char in _DASHES:
            char = "-"
        elif char.isdecimal():
            char = str(unicodedata.decimal(char))
        elif "\uff01" <= char <= "\uff5e":
            char = chr(ord(char) - 0xFEE0)
        characters.append(char)
        indices.append(index)
    return NormalizedText("".join(characters), tuple(indices))
