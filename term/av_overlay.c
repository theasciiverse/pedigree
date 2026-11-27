/* Pedigree: terminal text over the picture.
 *
 * The interface is Aftershock's (av_overlay.h): the half-block family asks
 * for it while laying out cells, other backends get it emitted after the
 * frame.  What Pedigree shows is a status line in the bottom row while
 * flying: shields, energy, the gun and missiles, miners, lives, score and
 * the countdown, in real terminal characters, where the engine's own
 * corner text would be a few blurred pixels.  The engine reports it while
 * drawing its HUD (pedigree_hud.h); menus and briefings keep the bar empty.
 *
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include "av_overlay.h"
#include "av_term.h"
#include "pedigree_hud.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RGB(r, g, b) (((uint32_t)(r) << 16) | ((uint32_t)(g) << 8) | (b))
#define PAPER       RGB(16, 18, 16)
#define C_LABEL     RGB(110, 150, 110)
#define C_VALUE     RGB(170, 255, 150)
#define C_LOW       RGB(255, 90, 70)
#define C_GUN       RGB(255, 205, 90)
#define C_MINER     RGB(255, 160, 60)
#define C_DIM       RGB(80, 100, 80)
#define C_ALARM     RGB(255, 70, 50)

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct pedigree_hud reported, shown;
static int have_reported, in_flight;

void pedigree_hud_report(const struct pedigree_hud *hud)
{
    reported = *hud;            /* engine thread only */
    have_reported = 1;
}

void pedigree_hud_frame_done(void)
{
    pthread_mutex_lock(&lock);
    in_flight = have_reported;
    if (have_reported)
        shown = reported;
    have_reported = 0;
    pthread_mutex_unlock(&lock);
}

void av_overlay_capture(void)
{
}

int av_overlay_reserved_rows(void)
{
    return 1;
}

/* ---- the status line as a row of cells ---------------------------------- */

typedef struct {
    int cols;
    uint32_t ink[512], paper[512], ch[512];
} line;

static int put(line *l, int c, const char *s, uint32_t ink)
{
    for (; *s && c < l->cols; s++, c++) {
        l->ch[c] = (unsigned char)*s >= 0x20 && (unsigned char)*s < 0x7f
                   ? (unsigned char)*s : ' ';
        l->ink[c] = ink;
    }
    return c;
}

static int field(line *l, int c, const char *label, const char *value, uint32_t ink)
{
    c = put(l, c, label, C_LABEL);
    c = put(l, c, " ", C_LABEL);
    c = put(l, c, value, ink);
    return put(l, c, "  ", C_LABEL);
}

static void build(line *l, int cols)
{
    struct pedigree_hud h;
    int flying, c, i;
    char buf[64];

    if (cols > 512)
        cols = 512;
    l->cols = cols;
    for (i = 0; i < cols; i++) {
        l->ink[i] = C_DIM;
        l->paper[i] = PAPER;
        l->ch[i] = ' ';
    }
    pthread_mutex_lock(&lock);
    flying = in_flight;
    h = shown;
    pthread_mutex_unlock(&lock);
    if (!flying)
        return;

    c = 1;
    snprintf(buf, sizeof buf, "%d", h.shields);
    c = field(l, c, "SHIELDS", buf, h.shields < 30 ? C_LOW : C_VALUE);
    snprintf(buf, sizeof buf, "%d", h.energy);
    c = field(l, c, "ENERGY", buf, h.energy < 20 ? C_LOW : C_VALUE);
    c = field(l, c, "GUN", h.primary, C_GUN);
    c = field(l, c, "MISSILE", h.secondary, C_GUN);
    if (h.miners_aboard || h.miners_left) {
        snprintf(buf, sizeof buf, "%d aboard, %d left", h.miners_aboard, h.miners_left);
        c = field(l, c, "MINERS", buf, C_MINER);
    }
    if (h.invulnerable > 0) {
        snprintf(buf, sizeof buf, "%d", h.invulnerable);
        c = field(l, c, "INVULNERABLE", buf, C_VALUE);
    }
    if (h.countdown >= 0) {
        snprintf(buf, sizeof buf, "%d:%02d", h.countdown / 60, h.countdown % 60);
        c = field(l, c, "GET OUT", buf, C_ALARM);
    }

    /* Right side: lives and score, then the level when there is room. */
    snprintf(buf, sizeof buf, "SHIPS %d  SCORE %d ", h.lives, h.score);
    i = cols - (int)strlen(buf);
    if (i > c) {
        int lv = i - (int)strlen(h.level) - 2;

        if (lv > c && h.level[0])
            put(l, lv, h.level, C_DIM);
        c = put(l, i, "SHIPS ", C_LABEL);
        snprintf(buf, sizeof buf, "%d", h.lives);
        c = put(l, c, buf, h.lives ? C_VALUE : C_LOW);
        c = put(l, c, "  SCORE ", C_LABEL);
        snprintf(buf, sizeof buf, "%d", h.score);
        put(l, c, buf, C_VALUE);
    }
}

void av_overlay_apply_cells(int cols, int rows, uint32_t *top, uint32_t *bot,
                            uint32_t *ch, size_t stride)
{
    static line l;
    int c;

    if (rows < 2 || cols < 1)
        return;
    build(&l, cols);
    for (c = 0; c < l.cols; c++) {
        size_t at = ((size_t)(rows - 1) * cols + c) * stride;

        *(uint32_t *)((char *)top + at) = l.ink[c];
        *(uint32_t *)((char *)bot + at) = l.paper[c];
        *(uint32_t *)((char *)ch + at) = l.ch[c];
    }
}

void av_overlay_emit(int cols, int rows, int origin_col, int origin_row)
{
    static line l;
    char out[512 * 40 + 64];
    size_t o = 0;
    uint32_t fg = 0xffffffff;
    int c;

    if (rows < 2 || cols < 1)
        return;
    build(&l, cols);
    o += (size_t)snprintf(out + o, sizeof out - o, "\033[?2026h\033[%d;%dH\033[48;2;%u;%u;%um",
                          origin_row + rows - 1, origin_col,
                          (PAPER >> 16) & 255, (PAPER >> 8) & 255, PAPER & 255);
    for (c = 0; c < l.cols; c++) {
        if (l.ink[c] != fg) {
            fg = l.ink[c];
            o += (size_t)snprintf(out + o, sizeof out - o, "\033[38;2;%u;%u;%um",
                                  (fg >> 16) & 255, (fg >> 8) & 255, fg & 255);
        }
        out[o++] = (char)l.ch[c];
    }
    o += (size_t)snprintf(out + o, sizeof out - o, "\033[0m\033[?2026l");
    av_term_write_raw(out, o);
}
