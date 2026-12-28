"""Subset Noto Serif TC for offline use. Requires fonttools[woff]."""
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1]
font = TTFont(root / 'work/NotoSerifTC.ttf')
options = subset.Options()
options.flavor = 'woff2'
sub = subset.Subsetter(options)
chars = set('如是我聞四合經典書庫我的收藏讀誦紀錄新增經文經藏自訂匯入設定注音')
chars.update(chr(n) for n in range(0x3105, 0x312a))
for path in ('data/four.js', 'data/more.js', 'data/canon.js', 'app.js', 'index.html'):
    if (root/path).exists():
        chars.update((root/path).read_text(encoding='utf-8'))
sub.populate(text='ˊˇˋ˙' + ''.join(sorted(c for c in chars if ord(c) >= 0x3000)))
sub.subset(font)
font.flavor = 'woff2'
font.save(root / 'assets/sutra.woff2')
