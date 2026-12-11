#pragma bank 4
#include "route.h"

// Vary the approach around the sprite build's three-second opening.
#define OPENING_MIN 205u
#define TAPE_LAST_DEFAULT 22u
// Conservative landing frame for a jump taken on the third cassette.
#define JUMP_LAST_CLEAR_FRAME 33u
Event route[ROUTE_CAPACITY];
uint8_t route_head, route_count;
uint16_t route_seed, route_welcome_at;
static uint8_t opening;
static uint8_t tail, street_beats, prior_kind, free_trail;
static uint8_t hazard_bag[4], hazards_left;
static uint16_t next_at;
static uint16_t lot_seed;
static uint8_t lots[LOT_DESIGNS], lots_left, last_lot, lot_variants;

// Keep scenery independent of the route RNG. Remove one randomly selected
// design per straight and refill only after all seven have been seen.
uint8_t route_next_landmark(void) BANKED {
    if (!lots_left) {
        for (uint8_t i=0;i<LOT_DESIGNS;++i) lots[i]=i+1u;
        lots_left=LOT_DESIGNS;
    }
    lot_seed ^= lot_seed << 7;
    lot_seed ^= lot_seed >> 9;
    lot_seed ^= lot_seed << 8;

    // Keep the two trailer colors apart, including across refills. If both
    // are still available with three draws left, use the other lot between them.
    uint8_t trailers=0;
    if (lots_left==3u) {
        for (uint8_t i=0;i<3u;++i)
            if (lots[i]==LOT_TRAILER || lots[i]==LOT_WARM_TRAILER) ++trailers;
    }
    uint8_t eligible[LOT_DESIGNS], choices=0;
    for (uint8_t i=0;i<lots_left;++i) {
        uint8_t lot=lots[i];
        uint8_t trailer=lot==LOT_TRAILER || lot==LOT_WARM_TRAILER;
        if (lot==last_lot || (trailers==2u && !trailer)) continue;
        if (trailer && (last_lot==LOT_TRAILER || last_lot==LOT_WARM_TRAILER)) continue;
        eligible[choices++]=i;
    }
    uint8_t slot=eligible[((uint16_t)(uint8_t)lot_seed*choices)>>8];
    uint8_t lot=lots[slot];
    lots[slot]=lots[--lots_left];
    last_lot=lot;
    if (lot==LOT_RANCH) {
        lot_variants^=1u;
        if (lot_variants&1u) return LOT_BARE_RANCH;
    } else if (lot==LOT_HOUSE) {
        lot_variants^=2u;
        if (lot_variants&2u) return LOT_LEFT_HOUSE;
    }
    return lot;
}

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
    if (kind==TAPES) ev->last_tape_ahead=0;
    else if (lane < NO_TAPE) {
        if (kind==TEAR) ev->last_tape_ahead=rift_trail_end(at,rift_length,level);
        else {
            uint8_t frames=kind==CREEPER ? 20u : 16u;
            ev->last_tape_ahead=(pace_at(at,level)*frames+255u)>>8;
        }
    }
    ev->flags = 0;
    if (++tail == ROUTE_CAPACITY) tail = 0;
    ++route_count;
}

uint8_t tape_distance(const Event *event, uint8_t index) NONBANKED {
    uint8_t last = event->last_tape_ahead;
    if (index==2u) return last;
    if (event->kind!=TAPES && last<TAPE_LAST_DEFAULT) last=TAPE_LAST_DEFAULT;
    return last+(2u-index)*TAPE_SPACING;
}

Event *route_event(uint8_t index) NONBANKED {
    uint8_t slot = route_head + index;
    if (slot >= ROUTE_CAPACITY) slot -= ROUTE_CAPACITY;
    return &route[slot];
}

void route_reset(uint16_t seed) BANKED {
    route_seed = seed ? seed : 0x92d1u;
    lot_seed=route_seed;
    lot_variants=(uint8_t)lot_seed;
    lots_left=last_lot=0;
    route_head = route_count = tail = 0;
    next_at = OPENING_MIN + (random_byte() & 31u);
    // Start on a road-stripe repeat after the first obstacle has left the LCD.
    route_welcome_at=((next_at+24u+35u)/36u)*36u;
    opening=1u;
    street_beats = 2u + (random_byte()&1u);
    free_trail=0;
    hazards_left = prior_kind = 0;
}

void route_update(uint16_t distance, uint8_t level) BANKED {
    // Differences stay well within 32768 units, including across clock wrap.
    while (route_count && (int16_t)(route[route_head].at-distance) < -32) {
        if (++route_head == ROUTE_CAPACITY) route_head = 0;
        --route_count;
    }
    while (route_count < ROUTE_CAPACITY && (int16_t)(next_at-distance) < ROUTE_LOOKAHEAD) {
        uint8_t roll = random_byte();
        if (!street_beats) {
            queue(next_at,TURN,NO_TAPE,roll&1u ? 1 : -1,ALL_LANES,1,level);
            street_beats=2u+random_byte()%3u;
            free_trail=(roll & 6u)==0;
            // Finish the 33-unit bank and leave both lane changes before the first tape.
            next_at+=(free_trail ? 144u : 199u)+(random_byte()&15u);
            continue;
        }
        if (free_trail) {
            queue(next_at,TAPES,roll%3u,0,0,1,level);
            free_trail=0;
            next_at+=192u+(random_byte()&15u);
            continue;
        }
        uint8_t kind=next_hazard();
        uint8_t lanes=ALL_LANES, length=1u;
        if (kind==TEAR || kind==CREEPER) {
            if ((roll&3u)!=0) lanes=(roll&4u) ? LEFT_LANE|CENTER_LANE : CENTER_LANE|RIGHT_LANE;
            if (kind==TEAR) {
                uint8_t depths=pace_at(next_at,level)<PACE_START+3u*PACE_STEP ? 2u : 3u;
                length=1u+random_byte()%depths;
            }
        }
        uint8_t lane=NO_TAPE;
        if ((roll>>5)<5u) {
            uint8_t choice=random_byte();
            if (lanes==ALL_LANES) lane=choice%3u;
            else lane=(lanes==(LEFT_LANE|CENTER_LANE) ? 0u : 1u)+(choice&1u);
        }
        if (lane<NO_TAPE && route_count) {
            const Event *previous=&route[tail ? tail-1u : ROUTE_CAPACITY-1u];
            // Protect collection after a jump and a two-lane move. Reserve the
            // faster pace in case delaying this trail crosses a speed increase.
            uint16_t speed=pace_at(next_at+64u,level);
            uint8_t settle=(previous->kind==TEAR || previous->kind==CREEPER) ? 22u : 15u;
            uint8_t lead=(speed*(kind==ROOT || kind==SWOOP ? 16u : 20u)+255u)>>8;
            if (kind==TEAR) lead+=length*RIFT_HALF_LENGTH;
            if (lead<TAPE_LAST_DEFAULT) lead=TAPE_LAST_DEFAULT;
            uint16_t earliest=previous->at+((speed*settle+255u)>>8)+lead+2u*TAPE_SPACING;
            if ((int16_t)(earliest-next_at)>0) next_at=earliest;
        }
        queue(next_at,kind,lane,0,lanes,length,level);
        --street_beats;
        uint8_t gap=street_beats ? (level<3u ? 132u : 122u) : JUNCTION_GAP;
        next_at+=gap+(random_byte()&GAP_JITTER);
        if (opening) {
            // Give the town sign its full pass before the second hazard enters view.
            next_at=route_welcome_at+WELCOME_TRAVEL+184u;
            opening=0;
        }
    }
}
