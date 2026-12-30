// Address spaces: 16 pages of 4 KB each for instructions and for data, as the mapper of the EM1024 kernel shows them
// (ureg.c sureg), with the growing stack (sig.c grow).  With --em256 all of the 64 KB is valid, as on the EM256.
#include "m8krun.h"

#include <cstring>

void image_map(Image& im, bool em256) {
    unsigned db = im.db >> 4, pd = im.dsize >> 4, ps = im.ssize >> 4;
    for (unsigned i = 0; i < 16; i++) {
        Page d;
        if (em256) {
            d.p = &im.data[i << 12];
            d.w = true;
        } else if (i < db) {
            d.p = &im.data[i << 12];
        } else if (i < db + pd || i >= 16 - ps) {
            d.p = &im.data[i << 12];
            d.w = true;
            d.warn = ps && i == 16 - ps && db + pd + ps < 15;
        }
        im.D[i] = d;
        if (!im.sep) {
            d.warn = false;
            im.I[i] = d;
        } else {
            Page t;
            unsigned rp = im.rootpages;
            if (i < rp) {
                t.p = &im.text[i << 12];
            } else if (im.curov && i < rp + im.ovpages[im.curov]) {
                unsigned before = 0;
                for (unsigned k = 1; k < im.curov; k++) before += im.ovpages[k];
                t.p = &im.text[(rp + before + i - rp) << 12];
            }
            im.I[i] = t;
        }
    }
}

// sig.c grow(): page `pg` was touched in the warning page (or a signal frame is going there)
bool grow(unsigned pg) {
    Image& im = P->img;
    if (opt.em256 || im.ssize == 0) return false;
    unsigned db = im.db;
    unsigned pd = (db + im.dsize) >> 4;
    unsigned sp = P->cpu.r(15) >> 12;
    if (sp >= pd && sp < pg) pg = sp;
    if (pg < pd) return false;
    unsigned n = (17 - pg) << 4;
    if (n > 240 - db - im.dsize) n = 240 - db - im.dsize;
    if (n <= im.ssize) return false;
    im.ssize = n;
    image_map(im, false);
    return true;
}

void check_warn() {
    if (P->warnpage >= 0) {
        unsigned pg = unsigned(P->warnpage);
        P->warnpage = -1;
        grow(pg);
    }
}

static bool range_ok(uint16_t addr, unsigned n, bool write) {
    if (n == 0) return true;
    if (unsigned(addr) + n > 0x10000) return false;
    for (unsigned pg = addr >> 12; pg <= (addr + n - 1) >> 12; pg++) {
        const Page& d = P->img.D[pg];
        if (!d.p || (write && !d.w)) return false;
    }
    for (unsigned pg = addr >> 12; pg <= (addr + n - 1) >> 12; pg++)
        if (P->img.D[pg].warn) P->warnpage = int(pg);
    return true;
}

bool gread(uint16_t addr, void* buf, unsigned n) {
    if (!range_ok(addr, n, false)) return false;
    memcpy(buf, P->img.data.data() + addr, n);
    return true;
}

bool gwrite(uint16_t addr, const void* buf, unsigned n) {
    if (!range_ok(addr, n, true)) return false;
    memcpy(P->img.data.data() + addr, buf, n);
    return true;
}

bool gword(uint16_t addr, uint16_t& w) {
    uint8_t b[2];
    if (!gread(addr & 0xFFFE, b, 2)) return false;
    w = uint16_t(b[0] << 8 | b[1]);
    return true;
}

bool sword(uint16_t addr, uint16_t w) {
    uint8_t b[2] = {uint8_t(w >> 8), uint8_t(w)};
    return gwrite(addr & 0xFFFE, b, 2);
}

bool gfetch(uint16_t addr, uint16_t& w) {
    const Page& pg = P->img.I[addr >> 12];
    if (!pg.p) return false;
    unsigned o = addr & 0x0FFE;
    w = uint16_t(pg.p[o] << 8 | pg.p[o + 1]);
    return true;
}
