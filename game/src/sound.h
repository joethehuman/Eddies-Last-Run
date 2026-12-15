#ifndef FOREST_HILLS_SOUND_H
#define FOREST_HILLS_SOUND_H

#include <gb/gb.h>

enum ChaseSound {
    SFX_JUMP,
    SFX_DUCK,
    SFX_LANE,
    SFX_TURN,
    SFX_STUMBLE,
    SFX_BATS,
    SFX_CAUGHT,
    SFX_TAPE,
    SFX_RIFT,
    SFX_LINE,
    SFX_RAISE,
    SFX_RECORD
};

enum BoltStage { BOLT_OFF, BOLT_LEADER, BOLT_FULL, BOLT_FADE };
extern uint8_t storm_light, bolt_stage, bolt_x, bolt_style;

void sound_init(void) BANKED;
void sound_start(void) BANKED;
void sound_story(uint8_t shot, uint16_t tick) BANKED;
void sound_clock(void) NONBANKED;
uint8_t sound_title_tick(void) BANKED;
void sound_results(uint8_t record) BANKED;
void sound_tick(uint8_t pressure, uint16_t pace) BANKED;
void sound_fx(uint8_t effect) BANKED;
void sound_quiet(void) BANKED;
void sound_stop(void) BANKED;

#endif
