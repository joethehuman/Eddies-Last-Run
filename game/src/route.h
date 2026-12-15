#ifndef ENDLESS_ROUTE_H
#define ENDLESS_ROUTE_H
#include <gb/gb.h>
#include <stdint.h>

enum Encounter { TAPES = 1, TEAR, ROOT, TURN, SWOOP, CREEPER, SPLIT };
// These IDs match the indexed elevations in tools/landmarks.py.
enum Landmark {
    LOT_SCHOOL=1, LOT_LAB, LOT_WARM_TRAILER, LOT_TOWER, LOT_RANCH,
    LOT_TRAILER, LOT_HOUSE, LOT_BARE_RANCH, LOT_LEFT_HOUSE
};
#define LOT_DESIGNS 7u
enum LaneMask { LEFT_LANE = 1, CENTER_LANE = 2, RIGHT_LANE = 4, ALL_LANES = 7 };
#define WELCOME_TRAVEL 120u
#define RIFT_HALF_LENGTH 4u
// A split is measured from its exit. Even the longest airborne travel
// for a given pace band must leave Eddie short of that exit.
#define SPLIT_LENGTH 132
// Levels are zero-based. Share both changes of slope with the route planner.
#define PACE_START 296u
#define PACE_STEP 20u
#define PACE_INTERVAL 570u
#define PACE_BREAK 24u
#define PACE_BREAK_AT (PACE_BREAK*PACE_INTERVAL)
#define EXPERT_INTERVAL 1560u
#define EXPERT_LEVEL 34u
#define EXPERT_AT (PACE_BREAK_AT+(EXPERT_LEVEL-PACE_BREAK)*EXPERT_INTERVAL)
#define EXPERT_PACE (PACE_START+EXPERT_LEVEL*PACE_STEP)
#define FINAL_INTERVAL 1637u
#define FINAL_STEP 8u
#define PACE_UPGRADES 49u
#define PACE_MAX (EXPERT_PACE+(PACE_UPGRADES-EXPERT_LEVEL)*FINAL_STEP)
#define PACE_GAP(l) ((l)<PACE_BREAK ? PACE_INTERVAL : (l)<EXPERT_LEVEL ? EXPERT_INTERVAL : FINAL_INTERVAL)
#define PACE_FOR_LEVEL(l) ((l)<=EXPERT_LEVEL ? PACE_START+(l)*PACE_STEP : EXPERT_PACE+((l)-EXPERT_LEVEL)*FINAL_STEP)
// Only shorten the hang at the apex. Keep the same takeoff and landing.
#define JUMP_TICKS(l) ((l)<13u ? 38u : (l)<20u ? 36u : (l)<27u ? 34u : (l)<32u ? 32u : 30u)
#define DUCK_TICKS(l) ((l)>=EXPERT_LEVEL ? 23u : 29u-(l)/5u)
#define TAPE_SPACING 21u
#define RIFT_TAPE_LEAD_FRAMES 20u
#define VINE_TAPE_LEAD_FRAMES 23u
#define RIFT_TAPE_LEAD (3u*RIFT_HALF_LENGTH+(PACE_MAX*RIFT_TAPE_LEAD_FRAMES+255u)/256u+2u*TAPE_SPACING)
#define VINE_TAPE_LEAD ((PACE_MAX*VINE_TAPE_LEAD_FRAMES+255u)/256u+2u*TAPE_SPACING)
#define MAX_TAPE_LEAD (RIFT_TAPE_LEAD>VINE_TAPE_LEAD ? RIFT_TAPE_LEAD : VINE_TAPE_LEAD)
#define ROUTE_CAPACITY 12u
#define ROUTE_LOOKAHEAD 570
#define JUNCTION_GAP 156u
#define GAP_JITTER 15u
#define EVENT_DONE 8u
#define LINE_MISSED 16u
#define NO_TAPE 3u
#define NO_TURN 32767

typedef struct {
    // Center of a hazard, last pickup of a free line or far lip of a split.
    uint16_t at;
    uint8_t kind, tape_lane, flags, lanes, rift_length;
    int8_t direction;
    uint8_t last_tape_ahead;
} Event;

extern Event route[ROUTE_CAPACITY];
extern uint8_t route_head, route_count;
extern uint16_t route_seed, route_welcome_at;
uint8_t route_next_landmark(void) BANKED;
void route_reset(uint16_t seed) BANKED;
void route_update(uint16_t distance, uint8_t level) BANKED;
Event *route_event(uint8_t index) NONBANKED;
uint8_t tape_distance(const Event *event, uint8_t index) NONBANKED;

#endif
