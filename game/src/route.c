#pragma bank 4
#include "route.h"

// Vary the approach around the sprite build's three-second opening.
#define OPENING_MIN 205u
#define TAPE_LAST_DEFAULT 22u
Event route[ROUTE_CAPACITY];
uint8_t route_head, route_count;
uint16_t route_seed, route_welcome_at;
static uint8_t opening, pace_capped;
static uint8_t tail, prior_kind;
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

// Each row is a street ending at a junction. These are instructions for
// placing lines and shaping the road. An independent bag supplies the
// actual jumps and ducks. The last line can point into the bend.
enum Beat {
    END, OFFER, CHANGE, ANSWER, FAST, INSIDE, REST, SWITCH, REPLY,
    NARROW, CROSS, ISLAND, SHOULDER
};
static const uint8_t streets[][6] = {
    { NARROW, OFFER, INSIDE },           // 0  learn to stay on the lit edge
    { OFFER, NARROW, REST },             // 1  step out, return to center
    { NARROW, FAST, CHANGE, INSIDE },    // 2
    { REST, NARROW, ANSWER },            // 3  cross after the free line
    { OFFER, ANSWER, INSIDE },           // 4  change height then bank
    { CHANGE, OFFER },                   // 5
    { OFFER, CHANGE, NARROW, FAST },     // 6
    { ISLAND, CHANGE, INSIDE },          // 7  two dry edges
    { OFFER, SHOULDER, ANSWER },         // 8  one lane gone
    { REST, OFFER, FAST, INSIDE },       // 9
    { CHANGE, ANSWER, FAST },            // 10
    { NARROW, CROSS, REST },             // 11 switch edges, then breathe
    { OFFER, FAST, ANSWER, CHANGE },     // 12
    { SHOULDER, ANSWER, NARROW },        // 13
    { FAST, CHANGE, ISLAND, INSIDE },    // 14
    { CHANGE, NARROW, ANSWER, CROSS },   // 15
    { OFFER, ANSWER, FAST, FAST, INSIDE }, // 16
    { ISLAND, OFFER, FAST, INSIDE },     // 17
    { CHANGE, FAST, ANSWER, INSIDE },    // 18
    { OFFER, SWITCH, FAST },             // 19  leave the tempting lane
    { CHANGE, REPLY, SWITCH, REST },     // 20  two actions then a crossing
    { FAST, CHANGE, REPLY, INSIDE },     // 21
    { FAST, CHANGE, REPLY, FAST, INSIDE }, // 22
    { CHANGE, REPLY, NARROW, SWITCH },   // 23  come back across after the cut
    { OFFER, REPLY, FAST, CHANGE, INSIDE }, // 24
    { CHANGE, SWITCH, FAST, REPLY, REST },  // 25
    { OFFER, REPLY, ISLAND, FAST, INSIDE }  // 26
};
static uint8_t street, older, step, side, line, bend, same_bend;
static uint8_t without_narrow, without_rest, first_street;
static uint8_t last_kind, last_clearance, last_full, same_width;
static uint16_t last_at;

static uint8_t jump_kind(uint8_t kind) { return kind==TEAR || kind==CREEPER; }

// Draw each regular hazard once per group of four, in a new order each
// time. After the intro, prefer a change of action for an ANSWER and a
// jump with an escape shoulder for an OFFER. Never discard a draw.
static uint8_t next_hazard(uint8_t beat, uint8_t level) {
    if (!hazards_left) {
        // Build the slots directly. The GBDK 4.5 indexed swap used to
        // overwrite prior_kind on SM83. Exclude it from the first draw.
        hazard_bag[0]=prior_kind==TEAR ? CREEPER : TEAR;
        hazard_bag[1]=prior_kind==ROOT ? CREEPER : ROOT;
        hazard_bag[2]=prior_kind==SWOOP ? CREEPER : SWOOP;
        hazard_bag[3]=prior_kind ? prior_kind : CREEPER;
        hazards_left=4u;
    }
    uint8_t choices=hazards_left;
    if (choices==4u && prior_kind) --choices;
    uint8_t slot=random_byte()%choices;
    if (level>=3u && (beat==OFFER || beat==ANSWER || beat==REPLY)) {
        uint8_t want_jump=beat==OFFER || !jump_kind(prior_kind);
        for (uint8_t i=0;i<choices;++i) {
            if (jump_kind(hazard_bag[slot])==want_jump) break;
            if (++slot==choices) slot=0;
        }
    }
    prior_kind=hazard_bag[slot];
    hazard_bag[slot]=hazard_bag[--hazards_left];
    return prior_kind;
}

static uint8_t level_at(uint16_t distance) {
    if (pace_capped) return PACE_UPGRADES;
    uint16_t upgrades = distance<PACE_BREAK_AT ? distance/PACE_INTERVAL :
                        distance<EXPERT_AT ? PACE_BREAK+(distance-PACE_BREAK_AT)/EXPERT_INTERVAL :
                        EXPERT_LEVEL+(distance-EXPERT_AT)/FINAL_INTERVAL;
    if (upgrades > PACE_UPGRADES) upgrades = PACE_UPGRADES;
    return upgrades;
}

static uint16_t pace_at(uint16_t distance) {
    uint8_t tier=level_at(distance);
    return PACE_FOR_LEVEL(tier);
}

static uint8_t travel(uint16_t speed, uint8_t frames) {
    return (speed*frames+255u)>>8;
}

static uint8_t rift_trail_end(uint16_t at, uint8_t length) {
    uint8_t half = length*RIFT_HALF_LENGTH;
    uint16_t lip_pace = pace_at(at-half);
    uint16_t approach_pace = pace_at(at-RIFT_TAPE_LEAD);
    uint8_t lead = travel(lip_pace,RIFT_TAPE_LEAD_FRAMES);
    // A jump right after the pickup still has to clear the far lip.
    // Use the slower approach speed when this trail crosses a pace step.
    uint8_t tier=level_at(at);
    uint8_t flight=JUMP_TICKS(tier)-4u;
    uint8_t safe_lead = ((approach_pace*flight)>>8)-2u*half;
    return half+(lead < safe_lead ? lead : safe_lead);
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

// next_at is the next *entrance*. All following gaps start at the exit
// of a long cut. Reserve the faster pace before placing a line since a
// delay for landing or a lane crossing can move it across a tier change.
static void queue(uint8_t kind, uint8_t lane, uint8_t lanes, uint8_t depth) {
    Event *ev = &route[tail];
    uint8_t last=0;
    if (kind==SPLIT) {
        next_at+=SPLIT_LENGTH;
        last=89u-(random_byte()&7u);
    } else if (kind==TAPES && !opening) {
        uint16_t earliest=last_at+travel(pace_at(next_at+96u),38u)+2u*TAPE_SPACING;
        if (last_kind==TURN) earliest+=33u;
        if ((int16_t)(earliest-next_at)>0) next_at=earliest;
    } else if (lane!=NO_TAPE && kind!=TAPES) {
        uint16_t speed=pace_at(next_at+112u);
        uint8_t frames=kind==CREEPER ? VINE_TAPE_LEAD_FRAMES : kind==TEAR ? RIFT_TAPE_LEAD_FRAMES : 17u;
        uint8_t lead=travel(speed,frames);
        if (kind==TEAR) lead+=depth*RIFT_HALF_LENGTH;
        if (lead<TAPE_LAST_DEFAULT) lead=TAPE_LAST_DEFAULT;
        if (last_kind) {
            // A free line and a narrow path must both finish before
            // the next lane can be read. Allow time for two taps then.
            uint8_t settle=jump_kind(last_kind) || last_kind==SPLIT || last_kind==TAPES ? 39u : 29u;
            uint16_t earliest=last_at+last_clearance+travel(speed,settle)+lead+2u*TAPE_SPACING;
            if (last_kind==TURN) earliest+=33u+travel(speed,9u);
            if ((int16_t)(earliest-next_at)>0) next_at=earliest;
        }
        last=kind==TEAR ? rift_trail_end(next_at,depth) :
             travel(pace_at(next_at),frames);
    }
    ev->at = last_at = next_at;
    ev->kind = last_kind = kind;
    last_clearance=kind==TEAR ? depth*RIFT_HALF_LENGTH+2u : 0;
    ev->tape_lane = lane;
    ev->direction = kind==TURN ? (bend ? 1 : -1) : 0;
    ev->lanes = lanes;
    ev->rift_length = depth;
    ev->last_tape_ahead = last;
    ev->flags = 0;
    if (++tail == ROUTE_CAPACITY) tail = 0;
    ++route_count;
    if (lane!=NO_TAPE) line=lane;
}

// Select the shape of the street before choosing a layout. In the first
// deck, a street has its own line of jumps, ducks and crossings. In the
// second, a longer fracture temporarily closes at least one lane.
static const uint8_t open_streets[]={4,5,9,10,12,16,18,19,20,21,22,24,25};
static const uint8_t cut_streets[]={0,1,2,3,6,7,8,11,13,14,15,17,23,26};
static const uint8_t narrow_streets[]={0,1,2,3,6,11,15,23};
static const uint8_t easy_streets[]={9,3,1,20,25};

static uint8_t choose_street(const uint8_t *set, uint8_t count, uint8_t roll) {
    uint8_t slot=roll%count;
    while (set[slot]==street || set[slot]==older) {
        if (++slot==count) slot=0;
    }
    return set[slot];
}

static void pick_street(uint8_t level) {
    uint8_t roll=random_byte(), choice;
    if (first_street) {
        choice=(roll%7u)&1u;
        first_street=0;
    } else if (without_narrow>=3u) {
        // Never go four whole streets without a single dry side.
        choice=choose_street(narrow_streets,level<8u ? 5u : level<14u ? 6u : level<24u ? 7u : 8u,roll);
    } else if (without_rest>=4u) {
        choice=choose_street(easy_streets,level<18u ? 3u : level<30u ? 4u : 5u,roll);
    } else if (without_narrow && (roll&7u)<(without_narrow==1u ? 1u : 3u)) {
        choice=choose_street(cut_streets,level<4u ? 5u : level<8u ? 7u :
                 level<14u ? 10u : level<24u ? 12u : level<30u ? 13u : 14u,random_byte());
    } else {
        uint8_t count=level<4u ? 3u : level<8u ? 4u : level<14u ? 5u :
                      level<18u ? 8u : level<24u ? 9u : level<27u ? 10u :
                      level<30u ? 11u : 13u;
        // Retain simpler action pairs and recovery streets, with more of
        // the fast replies in the final tiers.
        if (level>=24u && (roll&16u)) choice=choose_street(open_streets+6,count-6u,random_byte());
        else choice=choose_street(open_streets,count,random_byte());
    }
    older=street;
    street=choice;
    step=0;
    line=1;
    ++without_narrow;
    ++without_rest;
    roll=random_byte();
    side=roll&2u;
    uint8_t next_bend=roll&1u;
    if (same_bend==3u) next_bend=bend^1u;
    same_bend=next_bend==bend ? same_bend+1u : 1u;
    bend=next_bend;
}

static uint8_t next_lane(uint8_t roll, uint8_t level) {
    if (line==1u) return roll&2u;
    if (level>=5u && (roll&1u)) return 2u-line;
    return 1u;
}

static void regular(uint8_t beat, uint8_t level, uint8_t roll) {
    uint8_t kind=next_hazard(beat,level);
    uint8_t lane=NO_TAPE, lanes=ALL_LANES, depth=1u;
    if (opening==1u) {
        // Keep the first approach simple. Save the sure side line for the sign.
        if ((roll&3u)==0u) lane=(roll>>2)%3u;
        else if (roll&4u) lane=1u;
    } else if (beat==INSIDE) lane=bend*2u;
    else if (beat==OFFER) {
        lane=line==1u ? side : 2u-line;
        // Let the first long rift teach one step from center. Later
        // streets can ask for a full crossing from the outside.
        if ((street==1u && step==1u && level<3u) ||
            (!jump_kind(kind) && line!=1u && (roll&1u))) lane=1u;
    }
    else if (beat==SWITCH) lane=line==1u ? side : 2u-line;
    else if (beat==CHANGE || (beat==ANSWER && (roll&3u))) lane=next_lane(roll,level);
    else if (last_kind==SPLIT && level<6u) lane=1u;
    if (jump_kind(kind)) {
        // Keep the opening passable on an outside lane. Later OFFER
        // beats favor a detour; other cracks more often demand a jump.
        uint8_t full=0;
        if (opening!=1u) {
            if (kind==TEAR) full=(roll&7u)<(beat==OFFER ? 2u : 6u);
            else full=beat!=OFFER && (roll&8u);
        }
        if (kind==TEAR) {
            if (same_width==2u) full=!last_full;
            same_width=last_full==full ? same_width+1u : 1u;
            last_full=full;
        }
        if (!full) {
            uint8_t blocked=lane==NO_TAPE || lane==1u ? (roll&64u) : lane;
            if (lane==NO_TAPE && last_kind==SPLIT) blocked=line;
            lanes=blocked ? CENTER_LANE|RIGHT_LANE : LEFT_LANE|CENTER_LANE;
        }
        if (kind==TEAR && opening!=1u) {
            // A slow jump covers fewer road units. Introduce the deeper
            // short gaps only once a jump can clear the far lip reliably.
            uint8_t depths=level<4u ? 1u : level<10u ? 2u : 3u;
            depth=1u+random_byte()%depths;
        }
    }
    queue(kind,lane,lanes,depth);
}

void route_reset(uint16_t seed) BANKED {
    route_seed = seed ? seed : 0x92d1u;
    lot_seed=route_seed;
    lot_variants=(uint8_t)lot_seed;
    lots_left=last_lot=0;
    route_head = route_count = tail = 0;
    next_at = OPENING_MIN + (random_byte() & 31u);
    uint8_t roll=random_byte();
    side=roll&2u;
    bend=(roll>>2)&1u;
    same_bend=first_street=opening=1u;
    street=older=255u;
    step=2u+(roll&1u);
    line=1u;
    without_narrow=without_rest=0;
    hazards_left=prior_kind=last_kind=last_full=same_width=0;
}

static void place_beat(uint8_t beat, uint8_t level, uint8_t roll) {
    if (beat==REST) {
        queue(TAPES,step==1u ? side : 1u,0,1);
        without_rest=0;
    } else if (beat>=NARROW) {
        // Don't pay out two consecutive lines just for camping on an
        // edge. Mirror the whole crossing, including a later cutback.
        if (beat!=CROSS && line==side) side=2u-side;
        uint8_t dry=beat==CROSS ? 2u-side : side;
        uint8_t lanes=dry ? LEFT_LANE|CENTER_LANE : CENTER_LANE|RIGHT_LANE;
        if (beat==SHOULDER) {
            lanes=dry ? LEFT_LANE : RIGHT_LANE;
            if (line!=1u && (roll&1u)) dry=1u;
        } else if (beat==ISLAND) lanes=CENTER_LANE;
        else without_narrow=0;
        queue(SPLIT,dry,lanes,SPLIT_LENGTH);
    } else regular(beat,level,roll);
}

void route_update(uint16_t distance, uint8_t level) BANKED {
    while (route_count && (int16_t)(route[route_head].at-distance) < -32) {
        if (++route_head == ROUTE_CAPACITY) route_head = 0;
        --route_count;
    }
    while (route_count < ROUTE_CAPACITY && (int16_t)(next_at-distance) < ROUTE_LOOKAHEAD) {
        uint8_t roll=random_byte();
        // Never apply the final speed to the approach just because the
        // far lip will reach it. Only the live clock can lock the cap
        // through the later 16-bit distance wraps.
        pace_capped=level>=PACE_UPGRADES;
        uint8_t stage=level_at(next_at);
        if (opening==1u) {
            regular(OFFER,0,roll);
            // A ground hazard sets the stripe phase from its four-unit
            // opening preview. A bat wave leaves the original road moving.
            route_welcome_at=last_kind==SWOOP ? ((next_at+24u+35u)/36u)*36u : next_at+32u;
            --step;
            opening=2u;
            next_at=route_welcome_at+148u+(random_byte()&7u);
            continue;
        }
        if (opening==2u) {
            if (line!=1u) side=2u-line;
            queue(TAPES,side,0,1);
            opening=3u;
            next_at=route_welcome_at+WELCOME_TRAVEL+184u+(roll&GAP_JITTER);
            continue;
        }
        uint8_t beat;
        if (opening) {
            beat=step ? (opening==3u ? OFFER : INSIDE) : END;
            if (step) { --step; ++opening; }
        } else beat=streets[street][step++];
        if (beat==END) {
            queue(TURN,NO_TAPE,ALL_LANES,1u);
            opening=0;
            pick_street(stage);
        } else place_beat(beat,stage,roll);

        // Leave the foreground, pan and all three pickup marks readable.
        // Fast unmarked beats are interspersed with room to finish a line.
        uint8_t next=opening ? (step ? INSIDE : END) : streets[street][step];
        uint8_t gap=stage<4u ? 134u : stage<12u ? 128u : 124u;
        if (!next) gap=JUNCTION_GAP;
        else if (next==REST) gap=last_kind==TURN ? 148u : 112u;
        else if (last_kind==TURN) gap=next>=NARROW ? 195u : 178u;
        else if (next>=NARROW) gap=172u;
        else if (last_kind==TAPES) gap=156u;
        else if (last_kind==SPLIT) gap=142u;
        else if (stage>=20u && (jump_kind(last_kind) || next==REPLY || next==FAST)) {
            // Only the unmarked beats tighten. A late jump still has to
            // land before the next action. Keep the tape windows intact.
            if (jump_kind(last_kind)) gap=stage>=27u ? 138u : 132u;
            else gap=stage>=30u ? 112u : stage>=25u ? 116u : 120u;
        }
        next_at+=gap+(random_byte()&GAP_JITTER);
    }
}
