"""Recognize common Iraqi Arabic quantities for scoring and review.

Formatting is canonicalized only when it is unambiguous. Dates, clock
strings and leading zeroes are preserved. The original is always displayed.
"""

import re

from ai.language import norm


def _forms(groups):
    return {norm(word): value for value, group in groups.items() for word in group.split()}


UNITS = _forms(
    {
        0: "صفر",
        1: "واحد واحدة",
        2: "اثنين اثنان اثنتين اثنتان ثنين ثنتين اثنينه",
        3: "ثلاث ثلاثة",
        4: "أربع أربعة",
        5: "خمس خمسة",
        6: "ست ستة",
        7: "سبع سبعة",
        8: "ثمان ثمانية ثمنية",
        9: "تسع تسعة",
    }
)
TENS = _forms(
    {
        10: "عشر عشرة",
        20: "عشرين عشرون",
        30: "ثلاثين ثلاثون",
        40: "اربعين اربعون",
        50: "خمسين خمسون",
        60: "ستين ستون",
        70: "سبعين سبعون",
        80: "ثمانين ثمانون",
        90: "تسعين تسعون",
    }
)
TEENS = _forms(
    {
        11: "احدعش حدعش احدعشر",
        12: "اثنعش اثناعش اثناعشر",
        13: "ثلاثطعش",
        14: "اربعطعش",
        15: "خمسطعش",
        16: "ستطعش",
        17: "سبعطعش",
        18: "ثمنطعش ثمانطعش",
        19: "تسعطعش",
    }
)
HUNDREDS = _forms(
    {
        100: "مئة مائة مية",
        200: "ميتين مئتين مائتين مئتان",
        300: "ثلاثمئة ثلاثمائة ثلاثمية",
        400: "اربعمئة اربعمائة اربعمية",
        500: "خمسمئة خمسمائة خمسمية",
        600: "ستمئة ستمائة ستمية",
        700: "سبعمئة سبعمائة سبعمية",
        800: "ثمانمئة ثمانمائة ثمانمية",
        900: "تسعمئة تسعمائة تسعمية",
    }
)
SCALES = _forms({1000: "ألف آلاف", 2000: "ألفين ألفان", 1_000_000: "مليون ملايين", 2_000_000: "مليونين"})
SINGLE_SCALES = {norm(word) for word in ("ألف", "ألفين", "ألفان", "مليون", "مليونين")}
NUMERIC = re.compile(r"[+\-−]?\d+(?:[.,٫٬:/\-]\d+)*")
WORD = re.compile(r"[+\-−]?\d+(?:[.,٫٬:/\-]\d+)*|[^\W\d_]+|[^\w\s]", re.UNICODE)


def _digit_value(word):
    word = word.translate(str.maketrans("−٫", "-."))
    # U+066C explicitly marks digit grouping. Commas may mean decimals, so leave them.
    if re.fullmatch(r"[+\-]?\d{1,3}(?:٬\d{3})+(?:\.\d+)?", word):
        word = word.replace("٬", "")
    return word


def _tail(words, index):
    if index >= len(words):
        return None, index
    word = words[index]
    if word == "و" and index + 1 < len(words):
        return words[index + 1], index + 2
    if word.startswith("و") and len(word) > 1:
        return word[1:], index + 1
    return None, index


def _small(words, i, word=None):
    word = words[i] if word is None else word
    j = i + 1
    if word in ("احد", "اثنا", "اثني") and words[j : j + 1] in (["عشر"], ["عشرة"]):
        return (11 if word == "احد" else 12), j + 1
    if word in UNITS:
        n = UNITS[word]
        if n >= 3 and words[j : j + 1] in (["عشر"], ["عشرة"]):
            return n + 10, j + 1
        nxt, end = _tail(words, j)
        if n > 0 and TENS.get(nxt, 0) >= 20:
            return n + TENS[nxt], end
        return n, j
    if word in TENS or word in TEENS:
        return (TENS | TEENS)[word], j
    return None, i


def _under_thousand(words, i, word=None):
    word = words[i] if word is None else word
    if UNITS.get(word, 0) >= 3 and words[i + 1 : i + 2] in (["ميه"], ["مية"], ["مئة"], ["مائة"]):
        return UNITS[word] * 100, i + 2
    if word not in HUNDREDS:
        return _small(words, i, word)
    n = HUNDREDS[word]
    nxt, end = _tail(words, i + 1)
    if nxt is not None:
        tail, j = _small(words, end - 1, nxt)
        if tail is not None:
            return n + tail, j
    return n, i + 1


def _position(words, i):
    word = words[i]
    lexical = word[1:] if word.startswith("و") and word not in UNITS else word
    digit = _digit_value(word) if NUMERIC.fullmatch(word) else None
    value, j = _under_thousand(words, i, lexical)
    if digit and digit.isdecimal():
        value, j = int(digit), i + 1
    if value is not None and j < len(words) and SCALES.get(words[j]) in (1000, 1_000_000):
        return _scaled(words, value * SCALES[words[j]], j + 1)
    if lexical in SINGLE_SCALES:
        return _scaled(words, SCALES[lexical], i + 1)
    if digit is not None:
        return digit, i + 1
    return (str(value), j) if value is not None else (None, i + 1)


def _scaled(words, value, i):
    nxt, pos = _tail(words, i)
    if nxt is not None:
        tail, end = _under_thousand(words, pos - 1, nxt)
        if tail is not None and (end == len(words) or words[end] not in SCALES):
            return str(value + tail), end
    return str(value), i


def quantities(text):
    """Ordered canonical literals and common written-out cardinal numbers."""
    text = "".join(str(int(c)) if c.isdecimal() else c for c in norm(text))
    words = WORD.findall(text)
    out = []
    i = 0
    while i < len(words):
        value, i = _position(words, i)
        if value is not None:
            out.append(value)
    return out


def polarity_count(text):
    """Count bounded markers across register while avoiding common questions and idioms."""
    from ai.language import POLARITY

    text = re.sub(r"شكو ماكو|\bما (?:اسم|معنى|لون|رقم)(?:ك|چ|ج|ه|ها)?\b", "", norm(text))
    return len(POLARITY.findall(text))
