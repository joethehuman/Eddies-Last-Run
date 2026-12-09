#pragma bank 2
#include "route.h"

// At the starting pace the first hazard is announced after about one second.
#define FIRST_HAZARD_AT 224u
#define TAPE_LAST_DEFAULT 22u
// Last jump_arc frame in game.c that is high enough to clear a rift.
#define JUMP_LAST_CLEAR_FRAME 33u
Event route[ROUTE_CAPACITY];
uint8_t route_head, route_count;
uint16_t route_seed;
static uint8_t tail, street_beats, prior_kind;
static uint8_t hazard_bag[4], hazards_left;
static uint16_t next_at;

// Period-65535 Galois LFSR. The run supplies a new starting seed.
static uint8_t random_byte(void) {
    // Advance a full byte between draws for spacing, lane and shape.
    for (uint8_t i=0; i<8u; ++i) {
        uint8_t low = route_seed & 1u;
        route_seed >>= 1;
        if (low) route_seed ^= 0xb400u;
    }
    return (uint8_t)(route_seed ^ (route_seed>>8));
}

// Draw each hazard once per group of four, in a new order each time.
static uint8_t next_hazard(void) {
    if (!hazards_left) {
        hazard_bag[0]=TEAR;
        hazard_bag[1]=ROOT;
        hazard_bag[2]=SWOOP;
        hazard_bag[3]=CREEPER;
        hazards_left=4u;
        // Reserve the last slot for the previous hazard so the first draw
        // can skip it without biasing the other three.
        for (uint8_t i=0; i<4u; ++i) {
            if (hazard_bag[i]==prior_kind) {
                hazard_bag[i]=hazard_bag[3];
                hazard_bag[3]=prior_kind;
                break;
            }
        }
    }
    uint8_t choices=hazards_left;
    if (choices==4u && hazard_bag[3]==prior_kind) --choices;
    uint8_t slot=random_byte()%choices;
    prior_kind=hazard_bag[slot];
    hazard_bag[slot]=hazard_bag[--hazards_left];
    return prior_kind;
}

static uint16_t pace_at(uint16_t distance, uint8_t current_level) {
    if (current_level >= PACE_UPGRADES) return PACE_MAX;
    uint16_t upgrades = distance/PACE_INTERVAL;
    if (upgrades > PACE_UPGRADES) upgrades = PACE_UPGRADES;
    return PACE_START+upgrades*PACE_STEP;
}

static uint8_t rift_trail_end(uint16_t at, uint8_t length, uint8_t level) {
    uint8_t half = length*RIFT_HALF_LENGTH;
    uint16_t lip_pace = pace_at(at-half,level);
    uint16_t approach_pace = pace_at(at-MAX_TAPE_LEAD,level);
    uint8_t lead = (lip_pace*RIFT_TAPE_LEAD_FRAMES+255u)>>8;
    // A jump right after the pickup still has to clear the far lip.
    // Use the slower approach speed when this trail crosses a pace step.
    uint8_t safe_lead = ((approach_pace*JUMP_LAST_CLEAR_FRAME)>>8)-2u*half;
    return half+(lead < safe_lead ? lead : safe_lead);
}

static void queue(uint16_t at, uint8_t kind, uint8_t lane, int8_t direction,
                  uint8_t lanes, uint8_t rift_length, uint8_t level) {
    Event *ev = &route[tail];
    ev->at = at;
    ev->kind = kind;
    ev->tape_lane = lane;
    ev->direction = direction;
    ev->lanes = lanes;
    ev->rift_length = rift_length;
    ev->last_tape_ahead = TAPE_LAST_DEFAULT;
    if (lane < NO_TAPE && (lanes & (1u<<lane))) {
        if (kind==TEAR) ev->last_tape_ahead=rift_trail_end(at,rift_length,level);
        else if (lanes!=ALL_LANES && (kind==ROOT || kind==CREEPER)) {
            // Leave time to clear two lane boundaries or use the matching action.
            uint16_t approach=pace_at(at,level);
            ev->last_tape_ahead=(approach*24u+255u)>>8;
        }
    }
    ev->flags = 0;
    if (++tail == ROUTE_CAPACITY) tail = 0;
    ++route_count;
}

uint8_t tape_distance(const Event *event, uint8_t index) NONBANKED {
    uint8_t last = event->last_tape_ahead;
    if (index==2u) return last;
    if (last<TAPE_LAST_DEFAULT) last=TAPE_LAST_DEFAULT;
    return last+(2u-index)*TAPE_SPACING;
}

Event *route_event(uint8_t index) NONBANKED {
    uint8_t slot = route_head + index;
    if (slot >= ROUTE_CAPACITY) slot -= ROUTE_CAPACITY;
    return &route[slot];
}

void route_reset(uint16_t seed) BANKED {
    route_seed = seed ? seed : 0x92d1u;
    route_head = route_count = tail = 0;
    next_at = FIRST_HAZARD_AT;
    street_beats = 4u + (random_byte()&1u);
    hazards_left = prior_kind = 0;
}

void route_update(uint16_t distance, uint8_t level) BANKED {
    // Differences stay well within 32768 units, including across clock wrap.
    while (route_count && (int16_t)(route[route_head].at-distance) < -32) {
        if (++route_head == ROUTE_CAPACITY) route_head = 0;
        --route_count;
    }
    while (route_count < ROUTE_CAPACITY && (int16_t)(next_at-distance) < 570) {
        uint8_t roll = random_byte();
        if (!street_beats) {
            queue(next_at,TURN,NO_TAPE,roll&1u ? 1 : -1,ALL_LANES,1,level);
            // Leave space to see the next landmark before the hazards resume.
            next_at += 380u + ((roll>>1)&31u);
            street_beats = 4u + ((roll>>6)&3u);
            continue;
        }
        uint8_t kind = next_hazard();
        uint8_t lane = roll%3u;
        if (!(roll&4u)) lane=NO_TAPE;
        uint8_t lanes = ALL_LANES;
        uint8_t rift_length = 1u;
        if (kind==TEAR && (roll&3u)) {
            static const uint8_t widths[] = {
                LEFT_LANE,CENTER_LANE,RIGHT_LANE,
                LEFT_LANE|CENTER_LANE,CENTER_LANE|RIGHT_LANE,
            };
            uint8_t shape = random_byte();
            lanes = widths[shape%5u];
            // At the slow opening pace a three-length rift leaves too
            // little margin to clear the far lip on the third-tape cue.
            uint8_t lengths = pace_at(next_at,level)<PACE_START+3u*PACE_STEP ? 2u : 3u;
            rift_length = 1u+(shape>>3)%lengths;
        } else if ((kind==CREEPER || kind==ROOT) && (roll&3u)) {
            lanes = CENTER_LANE | (roll&0x20u ? LEFT_LANE : RIGHT_LANE);
        }
        if (lanes!=ALL_LANES && (roll&0x80u)) {
            // Put some trails in the obstructed path, including both of the
            // two blocked lanes on a wider hazard.
            uint8_t preferred = roll%3u;
            for (uint8_t track=0; track<3u; ++track) {
                lane = (preferred+track)%3u;
                if (lanes & (1u<<lane)) break;
            }
        }
        queue(next_at,kind,lane,0,lanes,rift_length,level);
        --street_beats;
        if (!street_beats) next_at += 256u + (roll&35u);
        else next_at += (level<3u ? 174u : 152u) + (random_byte()&39u);
    }
}
