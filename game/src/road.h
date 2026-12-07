#ifndef ENDLESS_ROAD_H
#define ENDLESS_ROAD_H
#include <gb/gb.h>
#include "route.h"

enum Landmark { TOWER, SCHOOL, LABORATORY, HOMES };
#define LANDMARK_FRAMES 31u
#define LANDMARK_STEP 7u
#define LANDMARK_DISTANCE ((LANDMARK_FRAMES-1u)*LANDMARK_STEP)
#define NO_LANDMARK 255u
#define TURN_LEAD 220

uint8_t road_turn_length(void) BANKED;
void road_init(uint8_t district, int8_t direction) BANKED;
void road_present(void) BANKED;
void road_draw(uint8_t district, int8_t direction, int16_t turn_ahead,
               uint8_t in_turn, uint8_t phase, const Event *hazard, int16_t ahead,
               uint8_t landmark, uint8_t landmark_age) BANKED;
void road_hud(const char *score, const char *notice, uint8_t alert) BANKED;

#endif
