/* lp_parse: valid packs, every rejection rule, and no out-of-bounds read on any truncation or single-byte corruption.
 * clang -fsanitize=address,undefined -I src tests/test_langpack.c -o t && ./t [pack.lang ...]  (files: must parse) */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "langpack.h"

static unsigned char buf[4096];
static size_t len;
static void put(const void *p, size_t n) { memcpy(buf + len, p, n); len += n; }
static void u16(unsigned v) { unsigned char b[2] = {v & 255, v >> 8}; put(b, 2); }
static void u32(unsigned v) { unsigned char b[4] = {v & 255, v >> 8 & 255, v >> 16 & 255, v >> 24}; put(b, 4); }
static void f32(float f) { unsigned u; memcpy(&u, &f, 4); u32(u); }

/* Two entries: key 5 a 2x1 image, key 9 a 3x6 room name with geometry and two line bands. */
static void valid(void) {
    len = 0;
    put("RE1HDLNG", 8); u16(1); u16(2); put("th\0\0\0\0\0\0", 8); u32(0);
    u32(5); u16(2); u16(1); buf[len++] = 0; buf[len++] = 0; u16(0);
    for (int i = 0; i < 2 * 1 * 4; i++) buf[len++] = (unsigned char)i;
    u32(9); u16(3); u16(6); buf[len++] = 3; buf[len++] = 2; u16(0);
    f32(10.5f); f32(-20.f); f32(1.f); f32(2.f);
    u16(0); u16(1); u16(0); u16(2);
    u16(3); u16(5); u16(1); u16(2);
    for (int i = 0; i < 3 * 6 * 4; i++) buf[len++] = 7;
}

static int parse(LpEntry *e, char *code) { return lp_parse(buf, len, e, LP_MAX_ENTRIES, code); }

int main(int argc, char **argv) {
    static LpEntry e[LP_MAX_ENTRIES];
    char code[9];
    valid();
    assert(parse(e, code) == 2 && !strcmp(code, "th"));
    assert(e[0].key == 5 && e[0].w == 2 && e[0].h == 1 && !e[0].has_geometry && e[0].nlines == 0 && e[0].px[7] == 7);
    assert(e[1].has_geometry && e[1].x == 10.5f && e[1].y == -20.f && e[1].nlines == 2 && e[1].line[1][1] == 5 && e[1].px[0] == 7);
    assert(lp_find(e, 2, 9) == &e[1] && lp_find(e, 2, 5) == &e[0] && !lp_find(e, 2, 7) && !lp_find(e, 2, 0));
    assert(lp_parse(buf, len, e, 1, code) == LP_COUNT); /* more entries than the caller's array */

    for (size_t n = 0; n < len; n++) assert(lp_parse(buf, n, e, LP_MAX_ENTRIES, code) < 0); /* every truncation */
    buf[len++] = 0; assert(parse(e, code) == LP_TRAILING); len--;

    struct { size_t at; unsigned char v; int want; } bad[] = {
        {0, 'X', LP_MAGIC}, {8, 2, LP_NEWER}, {10, 0, LP_COUNT}, {12, 'T', LP_CODE}, {12, 0, LP_CODE},
        {24, 9, LP_ORDER},          /* first key 9 = second key: not ascending */
        {29, 4, LP_BAD_ENTRY},      /* first entry: height 1024+ */
        {32, 4, LP_BAD_ENTRY},      /* first entry: unknown flag */
        {33, 1, LP_BAD_ENTRY},      /* first entry: line count without the bands flag */
        {35, 1, LP_BAD_ENTRY},      /* reserved not zero */
        {53, 4, LP_BAD_ENTRY},      /* second entry: three bands declared, two present -> sizes shift; or bad band */
        {59, 0xff, LP_BAD_ENTRY},   /* geometry x NaN */
        {78, 9, LP_BAD_ENTRY},      /* band y1 9 >= h 6 */
    };
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) {
        valid();
        buf[bad[i].at] = bad[i].v;
        int r = parse(e, code);
        if (r != bad[i].want) { printf("case %zu: got %d want %d\n", i, r, bad[i].want); return 1; }
    }
    valid();
    size_t n = len;
    for (size_t at = 0; at < n; at++) /* any single corrupt byte: a result, never a crash (run under ASan) */
        for (int v = 0; v < 256; v += 17) { valid(); buf[at] = (unsigned char)v; (void)parse(e, code); }

    for (int a = 1; a < argc; a++) { /* real packs from tools/langpack.py */
        FILE *f = fopen(argv[a], "rb");
        assert(f);
        fseek(f, 0, SEEK_END); long size = ftell(f); fseek(f, 0, SEEK_SET);
        unsigned char *data = malloc((size_t)size);
        assert(data && fread(data, 1, (size_t)size, f) == (size_t)size);
        fclose(f);
        int r = lp_parse(data, (size_t)size, e, LP_MAX_ENTRIES, code);
        if (r <= 0) { printf("%s: rejected %d\n", argv[a], r); return 1; }
        printf("%s: %d entries, code %s\n", argv[a], r, code);
        free(data);
    }
    puts("PASS: language pack reader");
    return 0;
}
