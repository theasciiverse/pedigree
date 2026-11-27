/*
 * Pedigree: the terminal layer, as the engine sees it.
 *
 * The software renderer draws into an 8-bit canvas as it always has;
 * term/gr.cpp turns each finished frame into RGB through the palette and
 * hands it to the shared Asciiverse picture code (term/av_*.c, from
 * Aftershock), which draws it in the terminal on its own thread.  Keys
 * read from the terminal are pushed into SDL's event queue as ordinary
 * key events, so the engine's own key handling, menus and bindings are
 * unchanged.  SDL2 is still used for sound, timing and those events; its
 * video driver is the dummy one, so no window ever opens.
 *
 * This file is part of Pedigree, built on DXX-Rebirth.  See COPYING.txt.
 */
#pragma once

/* Shown on the main menu and in the log. */
#define PEDIGREE_VERSION "0.1.0-dev"

namespace pedigree {

/* Called first thing in main: takes our own options out of argv (the
 * engine refuses arguments it does not know) and returns the new argc. */
int term_take_args(int argc, char **argv);

/* Called at the top of every event_poll(): reads the terminal and pushes
 * what it finds into SDL's queue. */
void term_pump();

/* A fatal error: restores the terminal, then prints the message. */
void term_fatal(const char *message);

}
