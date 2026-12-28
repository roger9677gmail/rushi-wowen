"""Build offline glyphs not covered by the Noto Serif TC subset. Run font.py first."""
from pathlib import Path
import re

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
WORK = ROOT / 'work'
chars = set()
for path in ['data/four.js', 'data/more.js', 'data/canon.js', 'app.js', 'index.html']:
    chars.update(ord(c) for c in re.findall(r'[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]',
                                            (ROOT/path).read_text(encoding='utf-8')))
chars.difference_update(TTFont(ASSETS/'sutra.woff2').getBestCmap())


def build(source, output, family):
    font = TTFont(WORK/source)
    included = chars.intersection(font.getBestCmap())
    assert included
    subsetter = subset.Subsetter()
    subsetter.populate(unicodes=included)
    subsetter.subset(font)
    for name in font['name'].names:
        if name.nameID in (1, 3, 4, 6, 16):
            value = family.replace(' ', '') if name.nameID == 6 else family
            name.string = value.encode(name.getEncoding())
    if 'CFF ' in font:
        cff = font['CFF '].cff
        cff.fontNames[0] = family.replace(' ', '')
        cff.topDictIndex[0].FamilyName = family
        cff.topDictIndex[0].FullName = family
    font.flavor = 'woff2'
    font.save(ASSETS/output)
    actual = TTFont(ASSETS/output)
    assert included <= set(actual.getBestCmap())
    chars.difference_update(included)
    print(output, ','.join(f'U+{i:04X}' for i in sorted(included)))


build('NotoSerifCJKtc-Regular.otf', 'extra.woff2', 'Sutra Supplement')
build('HanaMinB.ttf', 'rare.woff2', 'Sutra Extension')
assert not chars, ''.join(chr(c) for c in chars)
