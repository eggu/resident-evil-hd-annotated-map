"""Language packs: extra map languages as a separate file next to the ASI (user decision 2026-12-07).

A pack replaces the English text images. The mod shows it instead of English when the INI says Language=<code> and
scripts/RE1HD.AnnotatedMap.<code>.lang exists; the backslash key then switches between English and the pack.

Compatibility rule: every English text image has a key, FNV-1a 32 of its tag, context and English text (src/text_keys.h).
A pack entry is looked up by that key, never by position, so a pack made for an older version keeps working after rows
are added or moved; a text whose English changed (or is new) has a new key and shows in English until the pack is rebuilt.

File format 1 (little endian):
  header: 'RE1HDLNG', u16 format, u16 entry count, 8-byte language code (ASCII, NUL padded), u32 reserved 0
  entry:  u32 key, u16 w, u16 h, u8 flags (1 geometry, 2 line bands), u8 line count, u16 reserved 0,
          [geometry: f32 x, y, ax, ay (room names: anchor and raster offset, canvas units)],
          [line bands: per line i16 y0, y1, x0, x1], w*h*4 bytes B,G,R,A
  Entries are sorted by key with no duplicates; the mod rejects the whole file otherwise.

Commands:
  template  write the English strings to translate (JSON)
  build     render a pack from a translation JSON with a font of the translator's choice (needs Pillow with raqm for
            scripts with combining marks, such as Thai)
  export    write the Korean pack (RE1HD.AnnotatedMap.ko.lang) from the Korean rows of the text headers
  keys      regenerate src/text_keys.h (run after any tool that changes the text headers)
  info      list a pack's header and entry count"""
from __future__ import annotations

import argparse
import json
import math
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAGIC = b'RE1HDLNG'
FORMAT = 1
MAX_ENTRIES = 4096
MAX_SIDE = 1024
HEADER = struct.Struct('<8sHH8sI')
ENTRY = struct.Struct('<IHHBBH')
GEOMETRY = struct.Struct('<4f')
BAND = struct.Struct('<4h')
CODE = re.compile(r'^[a-z0-9_-]{1,8}$')
KEY_PAIR = re.compile(r'^((?:(?:Shift|Ctrl) \+ )?(?:\[ · \]|- · \+) |\[[0-9H~\\]\] )?(.*?)( \d+%)?$')
MARK = re.compile(r'^[★◆◇□]')


@dataclass(frozen=True)
class Slot:
    """One English text image: table L (labels.h), T (legend_text.h) or N (item_name_text.h) and its index there."""
    table: str
    index: int
    key: int
    style: str            # room, name<kind>, legend, legend-small, item<size kind>
    text: str             # English row text, lines joined by ' / '
    prefix: str           # kept as is: key hints and the % value
    phrase: str           # what the translator translates
    suffix: str
    korean: int | None    # index of the Korean image in the same table


def key_of(tag: str, style: str, context: str, text: str) -> int:
    """The frozen key formula (packs already made depend on it): line breaks are layout, not text, so they are left out."""
    return fnv1a('%s|%s|%s|%s' % (tag, style, context, text.replace(' / ', ' ')))


def fnv1a(text: str) -> int:
    h = 0x811c9dc5
    for b in text.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return h or 1  # 0 marks "no text" in text_keys.h


def split_phrase(text: str) -> tuple[str, str, str]:
    m = KEY_PAIR.match(text)
    return m[1] or '', m[2], m[3] or ''


def comment(line: str) -> str:
    return line[line.index('/* ') + 3:line.rindex(' */')]


def defines(text: str) -> dict[str, int]:
    return {k: int(v) for k, v in re.findall(r'#define (\w+) (\d+)', text)}


def read_headers() -> dict:
    src = ROOT / 'src'
    labels = (src / 'labels.h').read_text(encoding='utf-8')
    start = labels.index('static const Label labels[]={')
    rows = [l for l in labels[start:labels.index('\n};', start)].split('\n') if l.startswith('{')]
    legend = (src / 'legend_text.h').read_text(encoding='utf-8')
    names = (src / 'item_name_text.h').read_text(encoding='utf-8')
    return {'labels': labels, 'rows': rows, 'legend': legend, 'names': names,
            'lt': re.findall(r'^\{(\d+),(\d+),(ltpx\d+)\}, /\* (.*) \*/$', legend, re.M),
            'nt': re.findall(r'^\{(\d+),(\d+),(ntpx\d+),(\d+),(\d+)\}, /\* (.*) \*/$', names, re.M),
            'def': defines(labels) | defines(legend) | defines(names)}


def pixel_arrays(text: str, prefix: str) -> dict[str, bytes]:
    return {k: bytes(map(int, v.split(','))) for k, v in re.findall(r'static const unsigned char (%s\d+)\[\]=\{([^}]*)\};' % prefix, text)}


def row_fields(line: str) -> list[str]:
    return [f.strip() for f in line[1:line.index('}')].split(',')]


def label_slots(h: dict, blank: set[int]) -> list[Slot]:
    rows, d = h['rows'], h['def']
    first, per, count = d['LEGEND_FIRST'], d['LEGEND_PER_LANG'], d['LABEL_COUNT']
    out = []
    for i, line in enumerate(rows):
        f, text = row_fields(line), comment(line)
        if i < first:
            if f[0] not in '012345' or f[7] != '2' or i in blank:
                continue
            kind = int(f[0])
            text = MARK.sub('', text).strip()
            style = 'room' if kind == 0 else 'name%d' % kind
            context = ','.join(f[1:7])  # room, room2, area, floor, flag, chr: the same English can stand for different texts
            prev = row_fields(rows[i - 1]) if i else []
            korean = i - 1 if prev[:7] == f[:7] and prev[7] == '1' else None  # the generators write each Korean row just
            # before its English one; place fields alone are not unique ('(0)'..'(4) Stone & Metal Object' share them)
        elif first + per <= i < first + 2 * per or i == count - 1:
            text = text[len('legend '):]
            style = 'legend-small' if int(f[13]) < 22 else 'legend'
            context, korean = '', i - per if i < first + 2 * per else count - 2
        else:
            continue
        prefix, phrase, suffix = split_phrase(text)
        if kind_is_name(style):
            phrase = phrase.replace(' / ', ' ')
        out.append(Slot('L', i, key_of('L', style, context, text), style, text, prefix, phrase, suffix, korean))
    return out


def kind_is_name(style: str) -> bool:
    return style == 'room' or style.startswith('name') or style.startswith('item')


def legend_slots(h: dict) -> list[Slot]:
    per = h['def']['LT_PER_LANG']
    out = []
    for k, (_w, _h, _px, text) in enumerate(h['lt']):
        if k >= per:
            prefix, phrase, suffix = split_phrase(text)
            out.append(Slot('T', k, key_of('T', 'legend', '', text), 'legend', text, prefix, phrase, suffix, k - per))
    return out


def marked_lines() -> dict[int, str]:
    """English lines of the puzzle and file marks (render_item_names.SYNTH and DOCS): their comments lose the line break."""
    sys.path.insert(0, str(ROOT / 'tools'))
    from render_item_names import DOCS, SYNTH
    return {item: '\n'.join(' / '.join(en).split(' / ')) for item, _ko, en, *_ in SYNTH + DOCS}


def item_slots(h: dict) -> list[Slot]:
    korean = {int(item): k for k, (_w, _h, _px, item, lang, _t) in enumerate(h['nt']) if lang == '1'}
    marked = marked_lines()
    out = []
    for k, (_w, _h, _px, item, lang, text) in enumerate(h['nt']):
        if lang != '2':
            continue
        item = int(item)
        style = 'item4' if item < 1000 else 'item2' if item < 1020 else 'item5'
        out.append(Slot('N', k, key_of('N', style, str(item), text), style, text, '', marked.get(item, text), '', korean.get(item)))
    return out


def blank_labels(h: dict) -> set[int]:
    """Rows whose raster has no ink (placeholders): no text to translate."""
    arrays = re.findall(r'static const unsigned char (px\d+)\[\]=\{([^}]*)\};', h['labels'])
    empty = {name for name, values in arrays if not re.search(r'[1-9]', values)}
    return {i for i, line in enumerate(h['rows']) if row_fields(line)[0] in '012345' and row_fields(line)[14] in empty}


def slots(h: dict | None = None) -> list[Slot]:
    h = h or read_headers()
    out = label_slots(h, blank_labels(h)) + legend_slots(h) + item_slots(h)
    seen = {}
    for s in out:  # one key space for all tables: equal keys must mean the same style and text, and markers are one per place
        other = seen.setdefault(s.key, s)
        if other is not s and ((other.style, other.prefix + other.phrase + other.suffix) != (s.style, s.prefix + s.phrase + s.suffix)
                               or (s.table == 'L' and not s.style.startswith('legend'))):
            raise SystemExit('key %08x shared by %s%d and %s%d' % (s.key, other.table, other.index, s.table, s.index))
    return out


# ---- text_keys.h -------------------------------------------------------------------------------------------------------
def keys_header(h: dict | None = None) -> str:
    h = h or read_headers()
    d = h['def']
    tables = {'L': [0] * d['LABEL_COUNT'], 'T': [0] * d['LT_COUNT'], 'N': [0] * d['NT_COUNT']}
    for s in slots(h):
        tables[s.table][s.index] = s.key
    body = ['/* Generated by tools/langpack.py keys: do not edit. Language-pack key of every English text image (0: none);',
            ' * FNV-1a 32 of tag, context and English text, so pack entries follow their text, not their position. */']
    for name, table in (('label_key', 'L'), ('lt_key', 'T'), ('nt_key', 'N')):
        body.append('static const unsigned %s[%d]={%s};' % (name, len(tables[table]), ','.join('%du' % k for k in tables[table])))
    return '\n'.join(body) + '\n'


# ---- pack file -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Entry:
    key: int
    w: int
    h: int
    px: bytes
    geometry: tuple[float, float, float, float] | None = None
    bands: tuple[tuple[int, int, int, int], ...] = ()


def as_f32(values) -> tuple[float, float, float, float] | None:
    """Geometry as the mod reads it (32-bit floats), so a written and re-read pack compares equal."""
    return GEOMETRY.unpack(GEOMETRY.pack(*values)) if values else None


def write_pack(path: Path, code: str, entries: dict[int, Entry]) -> None:
    if not CODE.match(code) or code == 'en':
        raise SystemExit('language code must be 1-8 of a-z 0-9 _ - and not en (built in): %r' % code)
    if len(entries) > MAX_ENTRIES:
        raise SystemExit('too many entries: %d' % len(entries))
    out = [HEADER.pack(MAGIC, FORMAT, len(entries), code.encode('ascii'), 0)]
    for key in sorted(entries):
        e = entries[key]
        if not (0 < e.w <= MAX_SIDE and 0 < e.h <= MAX_SIDE) or len(e.px) != e.w * e.h * 4:
            raise SystemExit('entry %08x: bad size %dx%d' % (key, e.w, e.h))
        bands = e.bands if len(e.bands) > 1 else ()
        flags = (1 if e.geometry else 0) | (2 if bands else 0)
        out.append(ENTRY.pack(key, e.w, e.h, flags, len(bands), 0))
        if e.geometry:
            out.append(GEOMETRY.pack(*e.geometry))
        out += [BAND.pack(*b) for b in bands]
        out.append(e.px)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_bytes(b''.join(out))
    tmp.replace(path)


def read_pack(data: bytes) -> tuple[str, dict[int, Entry]]:
    magic, fmt, count, code, _ = HEADER.unpack_from(data)
    if magic != MAGIC or fmt != FORMAT:
        raise ValueError('not a format-%d language pack' % FORMAT)
    at, entries = HEADER.size, {}
    for _ in range(count):
        key, w, h, flags, nlines, _ = ENTRY.unpack_from(data, at)
        at += ENTRY.size
        geometry = None
        if flags & 1:
            geometry = GEOMETRY.unpack_from(data, at)
            at += GEOMETRY.size
        bands = tuple(BAND.unpack_from(data, at + BAND.size * i) for i in range(nlines))
        at += BAND.size * nlines
        entries[key] = Entry(key, w, h, data[at:at + w * h * 4], geometry, bands)
        at += w * h * 4
    if at != len(data):
        raise ValueError('trailing or missing bytes')
    return code.rstrip(b'\0').decode('ascii'), entries


# ---- export: the built-in Korean as a pack ----------------------------------------------------------------------------
def name_line_bands(prefix: str) -> dict[int, tuple]:
    text = (ROOT / 'src/name_lines.h').read_text(encoding='utf-8')
    block = re.search(r'%s\[\]=\{(.*?)\};' % prefix, text)[1]
    out = {}
    for image, n, lines in re.findall(r'\{(\d+),(\d+),\{((?:\{-?\d+,-?\d+,-?\d+,-?\d+\},?)+)\}\}', block):
        bands = tuple(tuple(map(int, b)) for b in re.findall(r'\{(-?\d+),(-?\d+),(-?\d+),(-?\d+)\}', lines))
        out[int(image)] = bands[:int(n)]
    return out


def export_korean() -> dict[int, Entry]:
    return export_builtin(korean=True)


def export_builtin(korean: bool) -> dict[int, Entry]:
    """The built-in Korean (or English) images of every English slot, keyed like a pack."""
    h = read_headers()
    label_px, lt_px, nt_px = pixel_arrays(h['labels'], 'px'), pixel_arrays(h['legend'], 'ltpx'), pixel_arrays(h['names'], 'ntpx')
    label_bands, name_bands = name_line_bands('label_lines'), name_line_bands('nametext_lines')
    entries = {}
    for s in slots(h):
        at = s.korean if korean else s.index
        if at is None:
            continue
        if s.table == 'L':
            f = row_fields(h['rows'][at])
            w, hh, px = int(f[12]), int(f[13]), label_px[f[14]]
            geometry = as_f32([float(f[i].rstrip('f')) for i in (8, 9, 17, 18)]) if s.style == 'room' else None
            bands = label_bands.get(at, ())
        elif s.table == 'T':
            w, hh, name = h['lt'][at][:3]
            w, hh, px, geometry, bands = int(w), int(hh), lt_px[name], None, ()
        else:
            w, hh, name = h['nt'][at][:3]
            w, hh, px, geometry, bands = int(w), int(hh), nt_px[name], None, name_bands.get(at, ())
        entries[s.key] = Entry(s.key, w, hh, px, geometry, bands)
    return entries


# ---- the ASI without Korean ---------------------------------------------------------------------------------------
def korean_rows(h: dict) -> dict[str, set[int]]:
    """Table indices of every Korean text image: the rows the Korean pack replaces and the build blanks."""
    d, rows = h['def'], h['rows']
    first, per, count = d['LEGEND_FIRST'], d['LEGEND_PER_LANG'], d['LABEL_COUNT']
    labels = {i for i, line in enumerate(rows[:first]) if row_fields(line)[0] in '012345' and row_fields(line)[7] == '1'}
    labels |= set(range(first, first + per)) | {count - 2}
    return {'L': labels, 'T': set(range(d['LT_PER_LANG'])), 'N': {k for k, r in enumerate(h['nt']) if r[4] == '1'}}


def blank_korean(h: dict | None = None) -> dict[str, str]:
    """labels.h, legend_text.h and item_name_text.h with each Korean image cut to one transparent pixel (since 1.1.0
    Korean ships as the ko pack). Indices and every other image stay, so the runtime tables are unchanged."""
    h = h or read_headers()
    ko = korean_rows(h)
    out = {}
    blank = set()
    start = h['labels'].index('static const Label labels[]={')
    head, table = h['labels'][:start], h['labels'][start:]
    lines, n = table.split('\n'), -1
    for j, line in enumerate(lines):
        if not line.startswith('{'):
            continue
        n += 1
        if n in ko['L']:
            f = row_fields(line)
            blank.add(f[14])
            lines[j] = re.sub(r'^(\{(?:[^,]*,){12})\d+,\d+,(px\d+)', r'\g<1>1,1,\2', line)
    kept = {row_fields(l)[14] for i, l in enumerate(h['rows']) if i not in ko['L']}
    assert not blank & kept, 'a Korean raster is shared with a kept row'
    head = re.sub(r'static const unsigned char (px\d+)\[\]=\{[^}]*\};',
                  lambda g: 'static const unsigned char %s[]={0,0,0,0};' % g[1] if g[1] in blank else g[0], head)
    out['labels.h'] = head + '\n'.join(lines)
    for name, key, prefix, rows, pattern in (
            ('legend_text.h', 'legend', 'ltpx', h['lt'], r'^\{(\d+),(\d+),(ltpx\d+)\}'),
            ('item_name_text.h', 'names', 'ntpx', h['nt'], r'^\{(\d+),(\d+),(ntpx\d+),')):
        table_ko = ko['T' if prefix == 'ltpx' else 'N']
        gone = {rows[k][2] for k in table_ko}
        text = re.sub(pattern, lambda g: '{1,1,%s' % g[3] + ('}' if prefix == 'ltpx' else ',') if g[3] in gone else g[0], h[key], flags=re.M)
        out[name] = re.sub(r'static const unsigned char (%s\d+)\[\]=\{[^}]*\};' % prefix,
                           lambda g: 'static const unsigned char %s[]={0,0,0,0};' % g[1] if g[1] in gone else g[0], text)
    return out


# ---- build: render a translation ---------------------------------------------------------------------------------
def load_renderers(font: Path, bold: Path, scale: float):
    sys.path.insert(0, str(ROOT / 'tools'))
    import render_labels
    import layout_room_names
    import apply_name_rules
    import gen_name_lines
    render_labels.FONT, render_labels.FONT_BOLD = font, bold
    render_labels._fonts.clear()
    for k in list(render_labels.SIZES):
        if k[1] == 'en':
            render_labels.SIZES[k] = round(render_labels.SIZES[k] * scale)
    layout_room_names.SIZE[2] = render_labels.SIZES[0, 'en']
    plain_wrap = layout_room_names.wrap
    layout_room_names.wrap = lambda text, width, px: text.split('\n') if '\n' in text else plain_wrap(text, width, px)
    return render_labels, layout_room_names, apply_name_rules, gen_name_lines


def lines_of(translation: str, wrap) -> list[str]:
    return translation.split('\n') if '\n' in translation else wrap(translation)


def image_entry(key: int, im, geometry=None, bands=()) -> Entry:
    return Entry(key, im.width, im.height, im.tobytes(), as_f32(geometry), tuple(bands))


def render_room_names(todo: list[Slot], h: dict, rl, lay) -> dict[int, Entry]:
    """Lay out every English room name again with the translations (untranslated ones keep their English text), so the
    translated names avoid each other; only translated names go into the pack."""
    text = h['labels']
    rows = [(i, m) for i, m in lay.read_rows(text) if m['lang'] == '2']
    by_line = {}
    start = text[:text.index('static const Label labels[]={')].count('\n')
    first_row = next(n for n, l in enumerate(text.split('\n')) if n > start and l.startswith('{'))
    for s in todo:
        by_line[first_row + s.index] = s
    fed = []
    for i, m in rows:
        d = m.groupdict()
        s = by_line.get(i)
        if s:
            d['text'] = s.translation
        fed.append((i, d))
    names, _shapes, _exclusive = lay.layout(fed, lay.room_geometry.load())
    out = {}
    for n in names:
        s = by_line.get(n['row'])
        if s:
            im, ax, ay = lay.raster(n)
            out[s.key] = image_entry(s.key, im, (n['anchor'][0], n['anchor'][1], ax, ay))
    left = [s for s in todo if s.key not in out]
    english = pixel_arrays(text, 'px') if left else {}
    for s in left:
        out[s.key] = fixed_room_name(s, h, english, rl, lay)
    return out


def fixed_room_name(s: Slot, h: dict, english: dict[str, bytes], rl, lay) -> Entry:
    """A row the layout never places (kerosene tanks, flag 900+, and lift rooms without a map shape): the translation goes
    where the English text sits relative to the anchor, and the English leader line, if any, is kept."""
    from PIL import Image
    f = row_fields(h['rows'][s.index])
    w, hh = int(f[12]), int(f[13])
    old = Image.frombytes('RGBA', (w, hh), english[f[14]])
    _fill, (tx, ty), leader = rl.old_style(old)
    ax, ay = float(f[17].rstrip('f')), float(f[18].rstrip('f'))
    lines = s.translation.split('\n')
    bw, bh = lay.box_size(lines, lay.SIZE[2])
    text, cx, cy = lay.raster({'lang_id': 2, 'box': (0, 0, bw, bh), 'leader': None, 'lines': lines, 'anchor': (bw / 2, bh / 2)})
    # both layers in anchor-relative raster px, then one canvas around them
    tl = (tx - ax - cx, ty - ay - cy)
    lb = leader.getbbox() or (ax, ay, ax, ay)
    left, top = min(tl[0], lb[0] - ax), min(tl[1], lb[1] - ay)
    right, bottom = max(tl[0] + text.width, lb[2] - ax), max(tl[1] + text.height, lb[3] - ay)
    left, top = math.floor(left), math.floor(top)
    im = Image.new('RGBA', (math.ceil(right) - left, math.ceil(bottom) - top))
    im.alpha_composite(leader, (round(-ax - left), round(-ay - top)))
    im.alpha_composite(text, (round(tl[0] - left), round(tl[1] - top)))
    return image_entry(s.key, im, (float(f[8].rstrip('f')), float(f[9].rstrip('f')), -left, -top))


@dataclass(frozen=True)
class Todo(Slot):
    translation: str = ''


def legend_fit(rl, t: Slot, white, h: dict):
    """A legend row at the English size, made smaller until it is no taller than the English row: the legend has a fixed row
    pitch, so a taller raster would overlap the next row."""
    target = english_height(t, h)
    size = rl.SIZES[t.style, 'en']
    while True:
        im = rl.legend_row(t.prefix + t.translation + t.suffix, size, white)
        if im.height <= target or size <= 8:
            return im
        size -= 1


def english_height(t: Slot, h: dict) -> int:
    if t.table == 'T':
        return int(h['lt'][t.index][1])
    return int(row_fields(h['rows'][t.index])[13])


def build(strings: dict[str, str], font: Path, bold: Path, scale: float) -> dict[int, Entry]:
    from PIL import Image
    h = read_headers()
    rl, lay, names, gl = load_renderers(font, bold, scale)
    todo = [Todo(**s.__dict__, translation=strings[s.phrase]) for s in slots(h) if strings.get(s.phrase)]
    entries = render_room_names([t for t in todo if t.style == 'room'], h, rl, lay)
    white = rl.WHITE[::-1]
    for t in todo:
        if t.style == 'room' or t.key in entries:
            continue
        if t.style.startswith('legend'):
            entries[t.key] = image_entry(t.key, legend_fit(rl, t, white, h))
            continue
        kind = int(t.style[-1])
        lines = lines_of(t.translation, names.wrap if t.style not in ('item2', 'item5') else lambda text: [text])  # puzzle and file marks: as written, like English
        if len(lines) > 3:
            raise SystemExit('%r: at most 3 lines' % t.translation)
        size = rl.SIZES[kind, 'en']
        w, hh = rl.block_size(lines, size)
        im = Image.new('RGBA', (w + 2, hh + 2))
        rl.draw_block(im, lines, (w + 2) / 2, (hh + 2) / 2, size, white)
        bands = gl.bands(im) if t.table == 'N' or kind in (1, 2, 4, 5) else ()
        if bands and len(bands) != len(lines):
            raise SystemExit('%r: %d lines drawn, %d found in the image (marks above or below touch the next line?); '
                             'try another font or --scale' % (t.translation, len(lines), len(bands)))
        entries[t.key] = image_entry(t.key, im, None, bands[:3] if len(bands) > 1 else ())
    return entries


def template(language: str) -> dict:
    strings = {}
    for s in slots():
        strings.setdefault(s.phrase, '')
    return {'_about': 'RE1 HD Annotated Map translation. Translate each value; leave a value empty to keep English. '
                      'Use \\n to choose line breaks yourself (room and item names); otherwise long names wrap at a space.',
            'language': language, 'strings': strings}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('template')
    t.add_argument('--language', default='th')
    t.add_argument('-o', '--out', type=Path, required=True)
    b = sub.add_parser('build')
    b.add_argument('strings', type=Path)
    b.add_argument('--font', type=Path, required=True)
    b.add_argument('--bold-font', type=Path, help='key hints in the legend (default: --font)')
    b.add_argument('--scale', type=float, default=1.0, help='font size relative to English (default 1.0)')
    b.add_argument('--allow-basic-layout', action='store_true', help='render without raqm (only for scripts with no combining marks)')
    b.add_argument('-o', '--out', type=Path, required=True)
    e = sub.add_parser('export')
    e.add_argument('-o', '--out', type=Path, required=True)
    e.add_argument('--code', default='ko', help='code to store (default ko: the official Korean pack)')
    sub.add_parser('keys')
    i = sub.add_parser('info')
    i.add_argument('pack', type=Path)
    a = ap.parse_args()
    if a.cmd == 'template':
        a.out.write_text(json.dumps(template(a.language), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print('%d strings -> %s' % (len(template(a.language)['strings']), a.out))
    elif a.cmd == 'build':
        from PIL import features
        if not features.check('raqm') and not a.allow_basic_layout:
            raise SystemExit('Pillow has no raqm: marks above and below letters (Thai and others) would be misplaced.\n'
                             'Install libraqm (macOS: brew install libraqm; Windows: a Pillow wheel with raqm, see Pillow docs), '
                             'or pass --allow-basic-layout for a script without combining marks.')
        doc = json.loads(a.strings.read_text(encoding='utf-8'))
        strings = {k: v for k, v in doc['strings'].items() if v}
        known = {s.phrase for s in slots()}
        entries = build(strings, a.font, a.bold_font or a.font, a.scale)
        write_pack(a.out, doc['language'], entries)
        print('%s: %d images from %d of %d strings' % (a.out, len(entries), len(strings.keys() & known), len(known)))
        unused = sorted(strings.keys() - known)
        if unused:
            print('not in this version (ignored): ' + '; '.join(unused[:20]) + (' ...' if len(unused) > 20 else ''))
    elif a.cmd == 'export':
        entries = export_korean()
        write_pack(a.out, a.code, entries)
        print('%s: %d images' % (a.out, len(entries)))
    elif a.cmd == 'keys':
        (ROOT / 'src/text_keys.h').write_text(keys_header(), encoding='utf-8')
        print('src/text_keys.h written')
    else:
        code, entries = read_pack(a.pack.read_bytes())
        print('%s: language %s, %d entries, %d with geometry' % (a.pack, code, len(entries), sum(1 for e in entries.values() if e.geometry)))


if __name__ == '__main__':
    main()
