/* Pedigree: what the status line shows, handed from the engine (gauges.cpp,
 * while it draws the HUD) to the terminal overlay (av_overlay.c).
 *
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#ifndef PEDIGREE_HUD_H
#define PEDIGREE_HUD_H

#ifdef __cplusplus
extern "C" {
#endif

struct pedigree_hud {
    int shields, energy;
    char primary[24];           /* the gun, as the engine names it */
    char secondary[24];         /* the missile and how many */
    int lives, score;
    int miners_aboard, miners_left;
    int countdown;              /* seconds to the blast, or -1 */
    int invulnerable;           /* seconds left, or 0 */
    char level[48];
};

/* Engine thread, while drawing the HUD of a frame in flight. */
void pedigree_hud_report(const struct pedigree_hud *hud);

/* Engine thread, while drawing the HUD messages of a frame (hud.cpp):
 * the lines on show now, oldest first; n is 0 when there are none. */
#define PEDIGREE_HUD_MESSAGES 3
void pedigree_hud_messages(const char *const *lines, int n);

/* Engine thread, after each finished frame: what was reported during it
 * becomes what the status line shows (nothing reported: not in flight). */
void pedigree_hud_frame_done(void);

#ifdef __cplusplus
}
#endif

#endif
