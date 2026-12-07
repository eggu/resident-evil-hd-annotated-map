/* Language pack reader (format: tools/langpack.py). Portable C, no Windows calls, so tests/test_langpack.c runs it natively.
 * A pack is untrusted input inside the game process: lp_parse checks every size and offset and rejects the whole file on
 * any error, and the caller then keeps English. Entries point into the caller's buffer, which must outlive them. */
#include <string.h>

#define LP_FORMAT 1
#define LP_MAX_ENTRIES 4096
#define LP_MAX_SIDE 1024
#define LP_HEADER 24
#define LP_ENTRY 12
typedef struct {
    unsigned key, w, h, nlines, has_geometry;
    float x, y, ax, ay;           /* room names: anchor and raster offset (canvas units), as in labels.h */
    short line[3][4];             /* y0, y1, x0, x1 of each line, as in name_lines.h */
    const unsigned char *px;      /* w*h*4 bytes B,G,R,A */
} LpEntry;
enum { LP_OK = 0, LP_SHORT = -1, LP_MAGIC = -2, LP_NEWER = -3, LP_COUNT = -4, LP_BAD_ENTRY = -5, LP_ORDER = -6, LP_TRAILING = -7, LP_CODE = -8 };

static unsigned lp_u16(const unsigned char *p) { return p[0] | p[1] << 8; }
static unsigned lp_u32(const unsigned char *p) { return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24; }
static float lp_f32(const unsigned char *p) { unsigned u = lp_u32(p); float f; memcpy(&f, &u, 4); return f; }
static int lp_finite(float f) { return f > -8192.f && f < 8192.f; } /* also false for NaN */

/* Parse n bytes. On success returns the entry count (entries sorted by key) and the NUL-terminated code; else LP_*. */
static int lp_parse(const unsigned char *b, size_t n, LpEntry *out, unsigned cap, char code[9]) {
    if (n < LP_HEADER) return LP_SHORT;
    if (memcmp(b, "RE1HDLNG", 8)) return LP_MAGIC;
    if (lp_u16(b + 8) != LP_FORMAT) return LP_NEWER; /* a later format: this version cannot read it */
    unsigned count = lp_u16(b + 10);
    if (count == 0 || count > LP_MAX_ENTRIES || count > cap) return LP_COUNT;
    for (int i = 0; i < 8; i++) {
        unsigned char c = b[12 + i];
        if (!c) { if (!i) return LP_CODE; break; }
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return LP_CODE;
    }
    memcpy(code, b + 12, 8); code[8] = 0;
    size_t at = LP_HEADER;
    for (unsigned k = 0; k < count; k++) {
        LpEntry *e = &out[k];
        if (n - at < LP_ENTRY) return LP_SHORT;
        const unsigned char *p = b + at;
        unsigned flags = p[8], nlines = p[9];
        e->key = lp_u32(p); e->w = lp_u16(p + 4); e->h = lp_u16(p + 6);
        if (!e->key || !e->w || !e->h || e->w > LP_MAX_SIDE || e->h > LP_MAX_SIDE || flags & ~3u || lp_u16(p + 10)) return LP_BAD_ENTRY;
        if ((flags & 2) ? nlines < 2 || nlines > 3 : nlines != 0) return LP_BAD_ENTRY;
        if (k && e->key <= out[k - 1].key) return LP_ORDER;
        at += LP_ENTRY;
        e->has_geometry = flags & 1;
        if (e->has_geometry) {
            if (n - at < 16) return LP_SHORT;
            e->x = lp_f32(b + at); e->y = lp_f32(b + at + 4); e->ax = lp_f32(b + at + 8); e->ay = lp_f32(b + at + 12);
            if (!lp_finite(e->x) || !lp_finite(e->y) || !lp_finite(e->ax) || !lp_finite(e->ay)) return LP_BAD_ENTRY;
            at += 16;
        }
        e->nlines = nlines;
        if (n - at < (size_t)nlines * 8) return LP_SHORT;
        for (unsigned l = 0; l < nlines; l++) {
            for (int c = 0; c < 4; c++) e->line[l][c] = (short)lp_u16(b + at + l * 8 + c * 2);
            if (e->line[l][0] < 0 || e->line[l][0] > e->line[l][1] || e->line[l][1] >= (short)e->h ||
                e->line[l][2] < 0 || e->line[l][2] > e->line[l][3] || e->line[l][3] >= (short)e->w) return LP_BAD_ENTRY;
        }
        at += (size_t)nlines * 8;
        size_t bytes = (size_t)e->w * e->h * 4;
        if (n - at < bytes) return LP_SHORT;
        e->px = b + at;
        at += bytes;
    }
    return at == n ? (int)count : LP_TRAILING;
}

static const LpEntry *lp_find(const LpEntry *e, unsigned n, unsigned key) {
    unsigned lo = 0, hi = n;
    while (key && lo < hi) {
        unsigned mid = lo + (hi - lo) / 2;
        if (e[mid].key == key) return &e[mid];
        if (e[mid].key < key) lo = mid + 1; else hi = mid;
    }
    return 0;
}
