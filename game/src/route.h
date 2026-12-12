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
#define PACE_START 296u
#define PACE_MAX 976u
#define PACE_STEP 20u
#define PACE_INTERVAL 570u
#define PACE_BREAK 24u
#define PACE_BREAK_AT (PACE_BREAK*PACE_INTERVAL)
#define EXPERT_INTERVAL 1560u
#define PACE_GAP(level) ((level)<PACE_BREAK ? PACE_INTERVAL : EXPERT_INTERVAL)
// Only shorten the hang at the apex. Keep the same takeoff and landing.
#define JUMP_TICKS(l) ((l)<13u ? 38u : (l)<20u ? 36u : (l)<27u ? 34u : (l)<32u ? 32u : 30u)
#define PACE_UPGRADES ((PACE_MAX-PACE_START)/PACE_STEP)
#define TAPE_SPACING 21u
#define RIFT_TAPE_LEAD_FRAMES 20u
#define MAX_TAPE_LEAD (3u*RIFT_HALF_LENGTH+(PACE_MAX*RIFT_TAPE_LEAD_FRAMES+255u)/256u+2u*TAPE_SPACING)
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
