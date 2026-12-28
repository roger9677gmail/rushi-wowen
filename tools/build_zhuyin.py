"""Build the complete offline reading layer using pypinyin 0.55.0 and reviewed readings."""
import json
import re
from pathlib import Path

from pypinyin import Style, pinyin

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
TOOLS = ROOT / 'tools'
HAN = re.compile(r'[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]')
SYLLABLE = re.compile(r'[ㄅ-ㄩ]{1,3}[ˊˇˋ˙]?')

# Defaults below are specific to the included texts, not a general Chinese glossary.
BASE = {
    '佛':'ㄈㄛˊ', '舍':'ㄕㄜˋ', '給':'ㄐㄧˇ', '著':'ㄓㄨㄛˊ', '還':'ㄏㄨㄢˊ',
    '藏':'ㄗㄤˋ', '什':'ㄕˊ', '子':'ㄗˇ', '為':'ㄨㄟˊ', '相':'ㄒㄧㄤˋ',
    '盡':'ㄐㄧㄣˋ', '迦':'ㄐㄧㄚ', '伽':'ㄑㄧㄝˊ', '度':'ㄉㄨˋ', '華':'ㄏㄨㄚ',
    '橫':'ㄏㄥˋ', '長':'ㄔㄤˊ', '供':'ㄍㄨㄥˋ', '養':'ㄧㄤˋ', '薄':'ㄅㄛˊ',
    '調':'ㄊㄧㄠˊ', '祇':'ㄑㄧˊ', '剎':'ㄔㄚˋ', '差':'ㄔㄚ',
    '了':'ㄌㄧㄠˇ', '塞':'ㄙㄜˋ', '荷':'ㄏㄜˋ', '乘':'ㄕㄥˋ', '沒':'ㄇㄛˋ',
    '劣':'ㄌㄧㄝˋ', '闇':'ㄢˋ', '卜':'ㄅㄨˇ', '唵':'ㄨㄥ',
    '盛':'ㄔㄥˊ', '殼':'ㄎㄜˊ', '暫':'ㄓㄢˋ', '繫':'ㄒㄧˋ',
    '頗':'ㄆㄛˇ', '露':'ㄌㄨˋ', '誑':'ㄎㄨㄤˊ', '誹':'ㄈㄟˇ', '邪':'ㄒㄧㄝˊ',
    '血':'ㄒㄧㄝˇ', '興':'ㄒㄧㄥ', '餘':'ㄩˊ', '殑':'ㄑㄧㄥˊ',
    '虻':'ㄇㄥˊ', '乾':'ㄑㄧㄢˊ', '勒':'ㄌㄜˋ', '微':'ㄨㄟˊ',
    '訖':'ㄑㄧˋ', '擔':'ㄉㄢ', '徧':'ㄅㄧㄢˋ', '膝':'ㄒㄧ', '帀':'ㄗㄚ',
    '好':'ㄏㄠˋ', '熟':'ㄕㄡˊ', '損':'ㄙㄨㄣˇ', '期':'ㄑㄧˊ', '逼':'ㄅㄧ',
}

# Apply context rules to individual characters so adjacent expressions can overlap.
RULES = [
    ('般若', 0, 'ㄅㄛ'), ('般若', 1, 'ㄖㄜˇ'), ('降伏', 0, 'ㄒㄧㄤˊ'),
    ('長[老者]', 0, 'ㄓㄤˇ'), ('增長', 1, 'ㄓㄤˇ'), ('白[佛言觀]', 0, 'ㄅㄛˊ'),
    ('種[善諸]', 0, 'ㄓㄨㄥˋ'), ('若干', 1, 'ㄍㄢ'), ('思量|稱量|可量', 1, 'ㄌㄧㄤˊ'),
    ('相[類率侵謀鬥]', 0, 'ㄒㄧㄤ'), ('乘空', 0, 'ㄔㄥˊ'),
    ('應[化時正、諸]', 0, 'ㄧㄥˋ'),
    ('[苦急命疫雨王眾厄鬼怪蝕逆之逼災]難', 1, 'ㄋㄢˋ'),
    ('[伎鼓天種]樂', 1, 'ㄩㄝˋ'), ('樂音', 0, 'ㄩㄝˋ'),
    ('樂[阿小聞求]|樂欲聞|樂欲樂', 0, 'ㄧㄠˋ'),
    ('七重|今重', 1, 'ㄔㄨㄥˊ'), ('行樹', 0, 'ㄏㄤˊ'),
    ('[梵惡妙薩音那]行', 1, 'ㄏㄥˋ'), ('行願', 0, 'ㄏㄥˋ'),
    ('行菩薩', 0, 'ㄒㄧㄥˊ'), ('[大叉神]將', 1, 'ㄐㄧㄤˋ'),
    ('中害', 0, 'ㄓㄨㄥˋ'), ('雨[天花華]', 0, 'ㄩˋ'),
    ('為(?:他|人[演解說]|汝|一切|彼病|諸眾|眾生|利|其人|發|作義|求|欲|拔|說法)', 0, 'ㄨㄟˋ'),
    ('不[？也]', 0, 'ㄈㄡˇ'),
]

# Test a few points where recitation differs from common modern word readings.
SAMPLES = {
    '般若': 'ㄅㄛ ㄖㄜˇ',
    '分第一': 'ㄈㄣ ㄉㄧˋ ㄧ',
    '一時': 'ㄧˋ ㄕˊ',
    '一者': 'ㄧ ㄓㄜˇ',
    '一切': 'ㄧˊ ㄑㄧㄝˋ',
    '白佛言': 'ㄅㄛˊ ㄈㄛˊ ㄧㄢˊ',
    '白色': 'ㄅㄞˊ ㄙㄜˋ',
    '給孤獨園': 'ㄐㄧˇ ㄍㄨ ㄉㄨˊ ㄩㄢˊ',
    '降伏': 'ㄒㄧㄤˊ ㄈㄨˊ',
    '思量不？': 'ㄙ ㄌㄧㄤˊ ㄈㄡˇ',
    '不也': 'ㄈㄡˇ ㄧㄝˇ',
    '不住': 'ㄅㄨˊ ㄓㄨˋ',
    '願樂欲聞': 'ㄩㄢˋ ㄧㄠˋ ㄩˋ ㄨㄣˊ',
    '唵': 'ㄨㄥ',
}


def read_json(filename):
    return json.loads((TOOLS / filename).read_text(encoding='utf8'))


def lines(book):
    yield book['title']
    yield book['author']
    for section in book['sections']:
        if section['title']:
            yield section['title']
        yield from section['paragraphs']


def reading(line, chars, phrases):
    sound = [chars.get(c) for c in line]
    for pattern, index, value in RULES:
        for match in re.finditer(pattern, line):
            sound[match.start() + index] = value
    for word, phones in phrases:
        if word not in line:
            continue
        for match in re.finditer(re.escape(word), line):
            sound[match.start():match.end()] = phones
    # Preserve ordinals, standalone numbers and reduplication. Apply tone changes
    # within a phrase only, never across a line or a punctuation mark.
    for i, ch in enumerate(line[:-1]):
        after = sound[i+1]
        if not after:
            continue
        if ch == '一' and line[i+1] not in '一者' and (not i or line[i-1] not in '第十一'):
            sound[i] = 'ㄧˊ' if after.endswith('ˋ') else 'ㄧˋ'
        if ch == '不' and sound[i] == 'ㄅㄨˋ' and after.endswith('ˋ'):
            sound[i] = 'ㄅㄨˊ'
    assert len(sound) == len(line)
    for ch, phone in zip(line, sound):
        if HAN.fullmatch(ch):
            assert phone and SYLLABLE.fullmatch(phone), (ch, phone)
        else:
            assert phone is None, (ch, phone)
    return ' '.join(filter(None, sound))


def main():
    raw = (DATA/'four.js').read_text(encoding='utf8')
    books = json.loads(raw.split('window.FOUR = ')[1].strip(';\r\n'))
    more = (DATA/'more.js').read_text(encoding='utf8')
    books.extend(json.loads(more.split('window.MORE = ')[1].strip(';\r\n')))
    raw += more
    chars = {ch: pinyin(ch, style=Style.BOPOMOFO)[0][0] for ch in set(HAN.findall(raw))}
    chars.update(BASE)
    for phrase, expected in SAMPLES.items():
        assert phrase in raw and reading(phrase, chars, []) == expected, phrase
    result = {}
    for book in books:
        phrases = {}
        if book['id'] == 'medicine':
            phrases = read_json('medicine-phrases.json')
        elif book['id'] in ['amitabha', 'lotus']:
            phrases = read_json('names-phrases.json')
        elif book['id'] in ['samantabhadra', 'ksitigarbha']:
            phrases = read_json('more-phrases.json')
        pairs = [(k,v.split()) for k,v in sorted(phrases.items(), key=lambda item:len(item[0]))]
        for word, phones in pairs:
            assert len(word) == len(phones) and word in raw, (word, phones)
        result[book['id']] = [reading(line, chars, pairs) for line in lines(book)]
        print(book['id'], sum(len(s.split()) for s in result[book['id']]), 'readings')
    encoded = json.dumps(result, ensure_ascii=False, indent=2)
    (DATA/'zhuyin.js').write_text(
        '// Rebuild with tools/build_zhuyin.py. See FOUR-SOURCES.md and MORE-SOURCES.md.\n'
        'window.ZHUYIN = ' + encoded + ';\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
