#ifndef SOUND_CLOCK_H
#define SOUND_CLOCK_H

#include "sound.h"

extern const uint8_t * volatile next_row;
extern volatile uint8_t music_delay, tail_delay, row_ready, row_duration;
extern volatile uint8_t music_block;

void sound_strike(const uint8_t *p) OLDCALL NONBANKED;

#endif
