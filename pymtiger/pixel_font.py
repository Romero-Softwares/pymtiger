"""Fonte proporcional da PyMTiger com matriz base 5×7 e acentos."""
from functools import lru_cache
import unicodedata

_ROWS = """
0e11111f111111 1e11111e11111e 0f10101010100f 1e11111111111e 1f10101e10101f
1f10101e101010 0f10101711110e 1111111f111111 0e04040404040e 0702020212120c
11121418141211 1010101010101f 111b1515111111 11191513111111 0e11111111110e
1e11111e101010 0e11111115120d 1e11111e141211 0f10100e01011e 1f040404040404
1111111111110e 11111111110a04 1111111515150a 11110a040a1111 11110a04040404
1f01020408101f
0e11131519110e 040c040404040e 0e11010204081f 1e01010e01011e 02060a121f0202
1f10101e01011e 0e10101e11110e 1f010204080808 0e11110e11110e 0e11110f01010e
"""
GLYPHS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", _ROWS.split()))
GLYPHS.update(zip("abcdefghijklmnopqrstuvwxyz", """
00000e010f110f 1010161911111e 00000f1010100f 01010d1311110f 00000e111f100e
0608081c080808 00000f11110f010e 10101619111111 04000c0404040e 020006020202020c
10101214181412 0c04040404040e 00001a15151515 00001619111111 00000e1111110e
00001e11111e1010 00000f11110f0101 00001619101010 00000f100e011e 08081c08080906
0000111111130d 00001111110a04 0000111115150a 0000110a040a11 00001111110f010e
00001f0204081f
""".split()))
GLYPHS.update({
    "°": "0c120c", "€": "07081e081e0807", "$": "040f140e051e04",
    "→": "0004021f020400", "←": "0004081f080400", "✓": "00000102140800",
    "=": "00001f001f0000", ";": "00040000000408", "'": "040408",
    "#": "0a0a1f0a1f0a0a", "&": "0c12140815120d", "*": "00150e1f0e1500",
    "[": "0e08080808080e", "]": "0e02020202020e", '"': "0a0a",
    "<": "01020408040201", ">": "10080402040810", "\\": "10080402020101",
    " ": "00", ".": "00000000000004", ",": "00000000000408", ":": "00040000040000",
    "!": "04040404040004", "?": "0e110102040004", "-": "0000000e000000",
    "_": "0000000000001f", "/": "01010204081010", "+": "0004041f040400",
    "(": "02040808080402", ")": "08040202020408", "…": "00000000000015",
    "│": "04040404040404", "%": "19190204081313", "·": "00000004000000",
    "@": "0e11171517100f", "‹": "00020408040200", "›": "00080402040800",
    "⟦": "0e0c0c0c0c0c0e", "⟧": "0e06060606060e",
})
MARKS = {"́": (2, 4), "̀": (8, 4), "̂": (4, 10), "̃": (9, 22), "̈": (10, 0)}


from .editing import boundaries

GLYPHS.update({
    "£":"0609081c08081f",
    "±":"00041f04001f00", "×":"00110a040a1100", "÷":"0004001f000400",
    "≤":"0204080402001f", "≥":"0804020408001f", "≠":"01021f041f0810",
    "↑":"040e1504040404",
    "↓":"04040404150e04", "•":"00040e0e040000",
    "ß":"0c121214121216", "æ":"00001a051f141b", "ø":"00000f1315191e",
    "Ω":"0e1111110a0a1b", "π":"00001f0a0a0a09", "μ":"00001111131d10",
    "Δ":"04040a0a11111f", "Σ":"1f10080408101f", "∞":"00000a150a0000",
})


for letter, model in zip("ΑΒΕΖΗΙΚΜΝΟΡΤΥΧορАВЕКМНОРСТУХаеорсух",
                         "ABEZHIKMNOPTYXopABEKMHOPCTYXaeopcyx", strict=True):
    GLYPHS[letter] = GLYPHS[model]

GLYPHS.update(zip("ΓΘΛΞΠΦΨαβγδεζηθικλνξσςτυφχψω", """
1f101010101010 0e11111f11110e 04040a0a111111 1f00000e00001f 1f111111111111
040e15150e0404 1515150e040404 00000d1212120d 0c12121c12121c10 000011110a040404
0e08040e11110e 00000e100c100e 1e020408100e01 0000161911111101 0e11111f11110e
00000404040402 000011121c1211 100804040a0a11 000011110a0a04 0e100c100e0106
00000f1212120c 00000e10100e0106 00001f04040402 0000111111110e 00001515150e0404
0000110a040a1111 00001515150e0404 0000111115150a
""".split(), strict=True))
GLYPHS.update(zip("БГДЖЗИЛПФЦЧШЩЪЫЬЭЮЯбвгджзиклмнптфцчшщъыьэюя", """
1f10101e11111e 1f101010101010 060a0a0a0a1f11 1515150e151515 1e01010e01011e
11111315191111 07090909111111 1f111111111111 040e15150e0404 1212121212121f01
1111110f010101 1515151515151f 1515151515151f01 1810080e09090e 1111111d15151d
1010101e11111e 0e11010701110e 1215151d151512 0f11110f050911
030c100e11110e 00001c121c121c 00001f10101010 00000e0a0a1f11 000015150e1515
00001e010e011e 00001113151911 000011121c1211 00000709111111 0000111b151111
000011111f1111 00001f11111111 00001f04040404 04040e15150e0404 0000121212121f01
000011110f0101 0000151515151f 0000151515151f01 000018080e090e 000011111d151d
000010101e111e 00001e0107011e 000012151d1512 00000f110f0911
""".split(), strict=True))
MARKS.update({"̆": (10, 4), "̌": (10, 4), "̊": (4, 10, 4), "̄": (14, 0)})


def clusters(value):
    text = unicodedata.normalize("NFC", str(value))
    stops = boundaries(text)
    return (text[a:b] for a, b in zip(stops, stops[1:]))


@lru_cache(256)
def spans(char):
    base, *marks = unicodedata.normalize("NFD", char)
    rows = list(bytes.fromhex(GLYPHS.get(base, GLYPHS["?"])))
    if "̧" in marks:
        rows.append(8)
    accent = MARKS.get(marks[0], ()) if marks else ()
    result = []
    for y, bits in enumerate((*accent, *rows), -len(accent)):
        start = None
        for x in range(6):
            if bits & (32 >> (x+1)):
                if start is None:
                    start = x
            elif start is not None:
                result.append((start, y, x-start))
                start = None
    return result


def unit(size):
    return max(1, int(size / 9 + 0.5))


@lru_cache(256)
def metrics(char):
    runs = spans(char)
    if not runs:
        return 0, 3
    left = min(x for x, _, _ in runs)
    right = max(x + length for x, _, length in runs)
    return left, right - left + 1


def measure(value, size):
    text = unicodedata.normalize("NFC", str(value))
    return sum(metrics(char)[1] for char in clusters(text)) * unit(size)


def fit(value, width, size):
    text = unicodedata.normalize("NFC", str(value))
    limit = width // unit(size)
    used = cut = 0
    dots = metrics("…")[1]
    i = 0
    for char in clusters(text):
        i += len(char)
        used += metrics(char)[1]
        if used > limit:
            return text[:cut] + "…" if limit >= dots else ""
        if used + dots <= limit:
            cut = i
    return text


def draw(canvas, x, y, value, color, size, anchor):
    scale = unit(size)
    width = measure(value, size)
    x = round(x - {"middle": width / 2, "end": width}.get(anchor, 0))
    for char in clusters(value):
        left, advance = metrics(char)
        for a, b, length in spans(char):
            canvas.rect(x + (a-left)*scale, round(y) + (b-7)*scale, length*scale, scale, color)
        x += advance*scale
