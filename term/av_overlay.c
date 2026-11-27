/* Pedigree: terminal text over the picture.
 *
 * The interface is Aftershock's (av_overlay.h): the half-block family asks
 * for it while laying out cells, other backends get it emitted after the
 * frame.  Pedigree does not hand over any text yet, so this is the empty
 * overlay: the engine's own fonts and HUD are drawn in the picture.  The
 * text menus and HUD come next.
 *
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
#include "av_overlay.h"

void av_overlay_apply_cells(int cols, int rows, uint32_t *top, uint32_t *bot,
                            uint32_t *ch, size_t stride)
{
    (void)cols; (void)rows; (void)top; (void)bot; (void)ch; (void)stride;
}

void av_overlay_emit(int cols, int rows, int origin_col, int origin_row)
{
    (void)cols; (void)rows; (void)origin_col; (void)origin_row;
}

void av_overlay_capture(void)
{
}

int av_overlay_reserved_rows(void)
{
    return 0;
}
