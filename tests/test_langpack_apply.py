"""The real apply_pack() of re1_mapnames.c, compiled on the host against the real text headers and fed the exported Korean
pack: every English text takes its Korean pair's size, room geometry and line count; every other row stays as built in."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import langpack as lp  # noqa: E402

src = (ROOT / 'src/re1_mapnames.c').read_text(encoding='utf-8')


def cut(start: str, end: str) -> str:
    a = src.index(start)
    return src[a:src.index(end, a)]


label_type = re.search(r'^typedef struct \{ int kind.*?\} Label;', src, re.M)[0]
defines = '\n'.join(re.findall(r'^#define (?:PANEL_IMAGE|ICON_FIRST|TEXT_FIRST|NAME_FIRST|IMAGES)\b.*$', src, re.M))
prog = r'''#include <stdio.h>
#include <stdlib.h>
typedef unsigned U32; typedef unsigned char BYTE; typedef long LONG;
''' + label_type + r'''
#include "labels.h"
#include "legend_text.h"
#include "item_name_text.h"
#include "name_lines.h"
#include "langpack.h"
#include "text_keys.h"
''' + defines + '\nstatic U32 pack_count;\n' + cut('static LpEntry pack_entries[', 'static U32 image_w(') + \
    cut('/* Build the pack tables', '/* INI Language=') + r'''
int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "rb"); fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    unsigned char *b = malloc(n); fread(b, 1, n, f); fclose(f);
    char code[9]; int r = lp_parse(b, n, pack_entries, LP_MAX_ENTRIES, code);
    if (r <= 0) return 2;
    pack_count = r;
    printf("covered %u\n", apply_pack());
    for (U32 i = 0; i < LABEL_COUNT; i++) {
        const Label *l = &pack_labels[i];
        printf("L %u %u %u %.3f %.3f %.3f %.3f %u %d\n", i, l->w, l->h, l->x, l->y, l->ax, l->ay, pack_lines[i].lines, pack_img[i] != 0);
    }
    for (U32 k = 0; k < LT_COUNT; k++) { const LpEntry *e = pack_img[TEXT_FIRST + k]; printf("T %u %u %u 0 0 0 0 0 %d\n", k, e ? e->w : 0, e ? e->h : 0, e != 0); }
    for (U32 k = 0; k < NT_COUNT; k++) { const LpEntry *e = pack_img[NAME_FIRST + k]; printf("N %u %u %u 0 0 0 0 %u %d\n", k, e ? e->w : 0, e ? e->h : 0, pack_lines[NAME_FIRST + k].lines, e != 0); }
    return 0;
}
'''
h = lp.read_headers()
slots = lp.slots(h)
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / 'apply.c').write_text(prog, encoding='utf-8')
    lp.write_pack(d / 'kr.lang', 'kr', lp.export_korean())
    subprocess.run(['clang', '-w', '-O0', '-I', str(ROOT / 'src'), str(d / 'apply.c'), '-o', str(d / 'apply')], check=True)
    out = subprocess.run([str(d / 'apply'), str(d / 'kr.lang')], check=True, capture_output=True, text=True).stdout.split('\n')
rows = {(p[0], int(p[1])): p[2:] for p in (line.split() for line in out[1:]) if p}
assert int(out[0].split()[1]) == len(slots), out[0]
label_bands, name_bands = lp.name_line_bands('label_lines'), lp.name_line_bands('nametext_lines')
english = {(x.table, x.index): x for x in slots}
for (table, i), (w, hh, x, y, ax, ay, lines, hit) in rows.items():
    s = english.get((table, i))
    if table == 'L':
        f = lp.row_fields(h['rows'][s.korean if s else i])
        assert (int(w), int(hh)) == (int(f[12]), int(f[13])), (table, i)
        if s and s.style == 'room':  # the Korean anchor and raster offset
            for got, want in zip((x, y, ax, ay), (f[8], f[9], f[17], f[18])):
                assert abs(float(got) - float(want.rstrip('f'))) < 1e-3, (i, got, want)
        if s and s.style.startswith('name'):
            assert int(lines) == (len(label_bands[s.korean]) if s.korean in label_bands else 0), (i, lines)
        assert hit == ('1' if s else '0')
    else:
        assert hit == ('1' if s else '0') and (not s or (int(w), int(hh)) == tuple(map(int, (h['lt'] if table == 'T' else h['nt'])[s.korean][:2])))
        if s and table == 'N':
            assert int(lines) == (len(name_bands[s.korean]) if s.korean in name_bands else 0)
print('PASS: apply_pack gives every English text its pack image, room geometry and line bands; other rows untouched (%d texts)' % len(slots))
