"""Language packs (tools/langpack.py): keys are current, the Korean export equals the built-in Korean images, a rendered
translation covers exactly its strings, and keys follow text, not position (packs survive later versions)."""
from pathlib import Path
import json
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import langpack as lp  # noqa: E402

h = lp.read_headers()
slots = lp.slots(h)

# 1. src/text_keys.h is what the headers give now (rerun `langpack.py keys` after regenerating any text header).
assert (ROOT / 'src/text_keys.h').read_text(encoding='utf-8') == lp.keys_header(h), 'src/text_keys.h is stale: run tools/langpack.py keys'
assert len({(s.table, s.index) for s in slots}) == len(slots) == 453
assert all(s.korean is not None for s in slots)

# 2. Keys come from tag, style, place and English text only, with line breaks dropped: a re-wrapped name or a moved row
# keeps its key (old packs keep working); changed English gets a new key (shown in English until the pack is rebuilt).
# The formula is frozen: these literal values are what packs in the wild were made with.
assert lp.key_of('L', 'room', '1,2,3,4,5,6', 'Main / Hall') == lp.key_of('L', 'room', '1,2,3,4,5,6', 'Main Hall') == lp.fnv1a('L|room|1,2,3,4,5,6|Main Hall')
assert lp.key_of('T', 'legend', '', '[~] Hide') != lp.key_of('T', 'legend', '', '[~] Hide!')
s = next(x for x in slots if x.style == 'room')
assert s.key == lp.key_of('L', 'room', ','.join(lp.row_fields(h['rows'][s.index])[1:7]), s.text)
first = h['def']['LEGEND_FIRST']
moved = dict(h, rows=h['rows'][:first][::-1] + h['rows'][first:])  # every marker row in another position
assert {x.key for x in lp.label_slots(moved, set())} >= {x.key for x in slots if x.table == 'L'}
# 3. The Korean export: one entry per key, each the Korean raster (and room geometry, line bands) of its English slot.
korean = lp.export_korean()
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / 'kr.lang'
    lp.write_pack(path, 'kr', korean)
    code, back = lp.read_pack(path.read_bytes())
assert code == 'kr' and back == korean and len(back) == len({x.key for x in slots})
label_px = lp.pixel_arrays(h['labels'], 'px')
for x in slots:
    e = back[x.key]
    if x.table == 'L':
        f = lp.row_fields(h['rows'][x.korean])
        assert (e.w, e.h, e.px) == (int(f[12]), int(f[13]), label_px[f[14]]), x
        assert (e.geometry is not None) == (x.style == 'room')

# 4. A rendered translation (Pretendard, Latin text, so no raqm needed): only translated slots, prefixes and % kept.
strings = {'Medical Storage Room': 'Med Store', 'Icon opacity': 'Icons', 'Green Herb': 'Herb\nGreen', 'Rooms': 'Places'}
font = ROOT / 'fonts/Pretendard-Medium.otf'
built = lp.build(strings, font, ROOT / 'fonts/Pretendard-Bold.otf', 1.0)
want = {x.key for x in slots if x.phrase in strings}
assert set(built) == want, (len(built), len(want))
herb = next(x for x in slots if x.table == 'N' and x.phrase == 'Green Herb')
assert len(built[herb.key].bands) == 2  # explicit \n -> two line bands for the aligned drawing
room = next(x for x in slots if x.phrase == 'Medical Storage Room')
assert built[room.key].geometry is not None
opacity = [x for x in slots if x.phrase == 'Icon opacity']
assert len(opacity) == 20 and len({built[x.key].w for x in opacity}) > 1  # 'Shift + [ · ]' / 'Ctrl + ...' and '10%'..'100%' differ

# 4b. English as its own translation reproduces the built-in English: every size class, legend prefix, room layout and
# line band goes through the same path a translation does. Exceptions, both harmless: rows whose comment is '◆ Name'
# (the built-in raster keeps the space after the mark; a pack name is trimmed) and lift rooms that have no map shape.
english = {}
for x in slots:
    english.setdefault(x.phrase, x.phrase if x.style == 'room' or x.style.startswith('legend') or x.table == 'N' else x.text.replace(' / ', '\n'))
rebuilt = lp.build(english, font, ROOT / 'fonts/Pretendard-Bold.otf', 1.0)
builtin = lp.export_builtin(korean=False)
spaced = {x.key for x in slots if x.table == 'L' and re.match(r'^[★◆◇□] ', lp.comment(h['rows'][x.index]))}
unplaced = set(builtin) - set(rebuilt)
assert all(x.style == 'room' for x in slots if x.key in unplaced) and len(unplaced) == 8
differ = {k for k in rebuilt if rebuilt[k] != builtin[k]}
assert differ <= spaced, sorted(x.text for x in slots if x.key in differ - spaced)

# 5. Template: every phrase once, and the JSON round trip of the format the translator edits.
t = lp.template('th')
assert set(t['strings']) == {x.phrase for x in slots} and t['language'] == 'th'
json.loads(json.dumps(t, ensure_ascii=False))
assert not any(re.search(r'[가-힣]', p) for p in t['strings'])
print('PASS: language pack keys, Korean export, rendered translation, template (%d strings)' % len(t['strings']))
