#ifndef ENDLESS_ART_H
#define ENDLESS_ART_H
#include <gb/gb.h>
#include "route.h"

enum ArtPose { ART_RUN, ART_LEFT, ART_RIGHT, ART_JUMP, ART_SLIDE, ART_HIT };

void art_init(void) BANKED;
void art_restore_runner_tiles(void) BANKED;
void art_eddie(int16_t x, uint8_t ground, uint8_t height, uint8_t pose, uint8_t frame) BANKED;
void art_start_fall(int16_t x, const Event *rift, int16_t ahead) BANKED;
void art_fall(int16_t x, uint8_t age) BANKED;
extern volatile uint8_t fall_pending;
void art_present_fall(void) BANKED;
void art_roadside_begin(void) BANKED;
void art_swoop(int16_t x, int16_t y, uint8_t size, uint8_t flap) BANKED;
void art_cassette(int16_t x, int16_t y, uint8_t size) BANKED;
void art_roadside_end(void) BANKED;
void art_bats(int16_t x, uint8_t pursuit, uint8_t flap) BANKED;

#endif
