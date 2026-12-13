#ifndef ENDLESS_ROAD_H
#define ENDLESS_ROAD_H
#include <gb/gb.h>
#include "route.h"

#define WELCOME_LOT 0u
#define LANDMARK_DURATION 144u
#define NO_LANDMARK 255u
#define TURN_LEAD 220

// Active building palette on the visible page, zero for a clear skyline.
extern uint8_t frontage_tone;

uint8_t road_turn_length(void) BANKED;
uint8_t road_turn_exit_phase(void) BANKED;
void road_preload(void) BANKED;
void road_init(uint8_t district, int8_t direction) BANKED;
void road_reveal(void) BANKED;
void road_present(void) BANKED;
extern uint16_t camera_tick;
uint8_t road_lip_shown(const Event *rift, int16_t snapped, uint8_t frames) BANKED;
void road_freeze_rift(const Event *rift, int16_t ahead, uint8_t left, uint8_t *edge) BANKED;
uint8_t road_fall_ready(void) BANKED;
void road_draw(uint8_t district, int8_t direction, int16_t turn_ahead,
               uint8_t arc_step, uint8_t phase, const Event *hazard, int16_t ahead,
               uint8_t landmark, uint8_t landmark_age) BANKED;
// Unbroken pickups in the current line, for the score display only.
extern uint8_t tape_progress;
// A null notice keeps the last caption. An empty string clears it.
void road_hud(const char *score, const char *notice, uint8_t alert) BANKED;

#endif
