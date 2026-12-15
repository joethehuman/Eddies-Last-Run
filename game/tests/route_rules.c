#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include "route.h"

static unsigned first_kind[7], first_lane[4], first_direction[2], first_distance[256];
static unsigned min_first=UINT_MAX, max_first, order_count;
static uint8_t opening_orders[4096];
static unsigned hazards, junctions, free_trails, paired, deep_rifts[3][3];
static unsigned splits, split_masks, opening_sides, forced_first, offer_count;

static unsigned minimum_margin = UINT_MAX;
static unsigned first_landmarks, full_cracks, partial_cracks, must_jump;

static unsigned tier_at(unsigned d) {
    unsigned level=d<13680u ? d/570u : d<29280u ? 24u+(d-13680u)/1560u :
                   34u+(d-29280u)/1637u;
    return level<PACE_UPGRADES ? level : PACE_UPGRADES;
}

static void check_landmarks(void) {
    uint16_t seed=route_seed;
    unsigned previous=0, last_house=0, last_ranch=0;
    for (unsigned group=0;group<3;++group) {
        unsigned seen=0;
        for (unsigned i=0;i<LOT_DESIGNS;++i) {
            unsigned art=route_next_landmark(), lot=art;
            if (art==LOT_LEFT_HOUSE) lot=LOT_HOUSE;
            if (art==LOT_BARE_RANCH) lot=LOT_RANCH;
            assert(lot && lot<=LOT_DESIGNS && lot!=previous);
            if (lot==LOT_TRAILER || lot==LOT_WARM_TRAILER)
                assert(previous!=LOT_TRAILER && previous!=LOT_WARM_TRAILER);
            if (lot==LOT_HOUSE) {
                assert(art!=last_house);
                last_house=art;
            }
            if (lot==LOT_RANCH) {
                assert(art!=last_ranch);
                last_ranch=art;
            }
            if (!group && !i) first_landmarks|=1u<<lot;
            assert(!(seen & (1u<<lot)));
            seen|=1u<<lot;
            previous=lot;
        }
    }
    assert(route_seed==seed);
}

static void check_opening(uint16_t seed) {
    route_reset(seed);
    check_landmarks();
    route_update(0,0);
    const Event *first=route_event(0);
    assert(first->kind==TEAR || first->kind==CREEPER || first->kind==ROOT || first->kind==SWOOP);
    assert(first->at>=180u && first->at<=245u && first->tape_lane<=NO_TAPE);
    assert(route_welcome_at>=first->at+24u);
    assert(first->kind==SWOOP ? route_welcome_at%36u==0 : route_welcome_at==first->at+32u);
    route_update(40u,0);
    assert(route_count>=3u);
    const Event *sign=route_event(1);
    assert(sign->kind==TAPES && (sign->tape_lane==0 || sign->tape_lane==2));
    assert(sign->tape_lane!=first->tape_lane);
    opening_sides |= 1u<<sign->tape_lane;
    assert(sign->at>=route_welcome_at+148u && sign->at<=route_welcome_at+155u);
    assert(route_event(2)->at>=route_welcome_at+WELCOME_TRAVEL+184u);
    ++first_kind[first->kind];
    ++first_lane[first->tape_lane];
    ++first_distance[first->at];
    if (first->at<min_first) min_first=first->at;
    if (first->at>max_first) max_first=first->at;

    unsigned order=0, count=0, seen=0, last=0, turned=0, narrow=0;
    for (unsigned d=0; (count<4 || !narrow) && d<3200; d+=200) {
        route_update(d,d/PACE_INTERVAL);
        for (uint8_t i=0;i<route_count;++i) {
            const Event *e=route_event(i);
            if (e->at<=last) continue;
            last=e->at;
            if (e->kind==TURN) {
                if (!turned) {
                    assert(count==2 || count==3);
                    ++first_direction[e->direction>0];
                    turned=1;
                }
            } else if (e->kind==SPLIT) {
                if (!narrow) {
                    assert(turned && (e->lanes==3 || e->lanes==6));
                    assert(e->at-SPLIT_LENGTH>=890 && e->at-SPLIT_LENGTH<1400);
                    ++forced_first;
                    narrow=1;
                }
            } else if (e->kind!=TAPES && count<4) {
                assert(!(seen & (1u<<e->kind)));
                seen|=1u<<e->kind;
                order=(order<<3)|e->kind;
                ++count;
            }
        }
    }
    assert(count==4 && turned && narrow);
    if (!opening_orders[order]) {
        opening_orders[order]=1;
        ++order_count;
    }
}

static void check_street(uint16_t seed) {
    unsigned previous=0, previous_kind=0, bag=0, bag_count=0, last_hazard=0;
    unsigned straight=0, since_narrow=0, same=0, prior_width=0, same_width=0;
    int bend=0;
    route_reset(seed);
    for (unsigned d=0; d<73000u; d+=8u) {
        unsigned level=tier_at(d);
        route_update((uint16_t)d,level>PACE_UPGRADES ? PACE_UPGRADES : level);
        for (uint8_t i=0;i<route_count;++i) {
            const Event *e=route_event(i);
            int ahead=(int16_t)(e->at-(uint16_t)d);
            if (ahead<0 || ahead>=8) continue;
            unsigned position=d+(unsigned)ahead;
            unsigned entry=position-(e->kind==SPLIT ? SPLIT_LENGTH : 0);
            assert(entry>previous && entry-previous>=112u);
            if (previous_kind==TURN) {
                assert(entry-previous>=(e->kind==TAPES ? 148u : 178u));
                // The first tape can come before the obstacle. Budget for
                // a late tap, the 33-unit bank and the exit tick. Even the
                // far lane must be reachable at four pixels per tick.
                unsigned target=e->tape_lane;
                unsigned need=entry;
                if (target<NO_TAPE) {
                    unsigned pickup=position-tape_distance(e,0);
                    if (pickup<need) need=pickup;
                }
                unsigned speed=PACE_FOR_LEVEL(tier_at(need));
                unsigned available=(need-previous-33u)*256u/speed;
                for (int lane=0;lane<3;++lane) {
                    int across=target==NO_TAPE ? 0 : (int)target-lane;
                    unsigned move=((across<0 ? -across : across)*34+3)/4;
                    assert(available>=4u+move+15u);
                    unsigned margin=available-4u-move;
                    if (margin<minimum_margin) minimum_margin=margin;
                }
            }
            if (previous_kind==TAPES && previous>500 && e->kind!=TURN)
                assert(entry-previous>=148u);
            if (e->tape_lane<NO_TAPE) {
                unsigned first=position-tape_distance(e,0);
                unsigned tier=tier_at(first);
                unsigned pace=PACE_FOR_LEVEL(tier);
                assert(tape_distance(e,0)<=MAX_TAPE_LEAD);
                assert(first>previous);
                assert(tape_distance(e,0)>tape_distance(e,1) && tape_distance(e,1)>tape_distance(e,2));
                if (previous_kind==TURN) assert((first-previous-33u)*256>=pace*37u);
                if (previous_kind==TEAR || previous_kind==CREEPER)
                    assert((first-previous)*256>=pace*37u);
                if (previous_kind==TAPES)
                    assert((first-previous)*256>=pace*38u);
                if (previous_kind==SPLIT) assert((first-previous)*256>=pace*36u);
                if (e->kind==TEAR) {
                    unsigned half=e->rift_length*RIFT_HALF_LENGTH;
                    assert(tape_distance(e,2)>half);
                    assert((tape_distance(e,2)+half)*256<=pace*(JUMP_TICKS(tier_at(position))-4u));
                }
            }
            if (e->kind==TURN) {
                // Roadside passes reserve this interval for the junction.
                assert(straight>=2u && straight<=5u);
                straight=0;
                same=bend==e->direction ? same+1u : 1u;
                bend=e->direction;
                assert((bend==1 || bend==-1) && same<=3u);
                assert(++since_narrow<=4u);
                assert(position-previous>=JUNCTION_GAP);
                assert(position-previous<=JUNCTION_GAP+GAP_JITTER);
                assert(e->tape_lane==NO_TAPE);
                ++junctions;
            } else if (e->kind==SPLIT) {
                assert(e->lanes>=1 && e->lanes<7 && e->lanes!=5);
                assert(e->rift_length==SPLIT_LENGTH);
                assert(e->tape_lane<3u && !(e->lanes & (1u<<e->tape_lane)));
                assert(tape_distance(e,0)<=SPLIT_LENGTH && tape_distance(e,2)>0);
                assert(entry-previous>=172u);
                if (e->lanes==3 || e->lanes==6) since_narrow=0;
                ++straight;
                split_masks|=1u<<e->lanes;
                ++splits;
            } else if (e->kind==TAPES) {
                assert(e->tape_lane<3u && !e->lanes && !tape_distance(e,2));
                if (position>500u) ++straight;
                ++free_trails;
            } else {
                ++straight;
                assert(e->lanes==3u || e->lanes==6u || e->lanes==7u);
                if (e->kind==ROOT || e->kind==SWOOP) assert(e->lanes==ALL_LANES);
                if (e->kind==TEAR) {
                    assert(e->rift_length>=1 && e->rift_length<=3);
                    unsigned width=e->lanes==ALL_LANES ? 3 : 2;
                    same_width=width==prior_width ? same_width+1u : 1u;
                    assert(same_width<=2u);
                    prior_width=width;
                    if (width==3) ++full_cracks;
                    else ++partial_cracks;
                    ++deep_rifts[e->lanes==3u ? 0 : e->lanes==6u ? 1 : 2][e->rift_length-1u];
                }
                if (e->tape_lane<3u) {
                    assert(e->lanes & (1u<<e->tape_lane));
                    if (e->lanes!=ALL_LANES && e->tape_lane!=1) ++offer_count;
                    ++paired;
                }
                if ((e->kind==TEAR || e->kind==CREEPER) && e->lanes==ALL_LANES) ++must_jump;
                assert(last_hazard!=e->kind && !(bag & (1u<<e->kind)));
                last_hazard=e->kind;
                bag|=1u<<e->kind;
                if (++bag_count==4u) { bag=0; bag_count=0; }
                ++hazards;
            }
            previous=position;
            previous_kind=e->kind;
        }
    }
}

int main(void) {
    assert(PACE_UPGRADES==49u && PACE_MAX==1096u && EXPERT_PACE==976u);
    unsigned start=0;
    for (unsigned level=0;level<=PACE_UPGRADES;++level) {
        assert(tier_at(start)==level && (!start || tier_at(start-1)==level-1));
        assert(PACE_FOR_LEVEL(level)==(level<=34u ? 296u+20u*level : 976u+8u*(level-34u)));
        if (level>=34) assert(DUCK_TICKS(level)==23 && JUMP_TICKS(level)==30);
        unsigned fastest=PACE_FOR_LEVEL(level==PACE_UPGRADES ? level : level+1);
        assert(JUMP_TICKS(level)*fastest < SPLIT_LENGTH*256u);
        assert((fastest*23u+255u)/256u+2*TAPE_SPACING<=MAX_TAPE_LEAD);
        if (level<PACE_UPGRADES) start+=PACE_GAP(level);
    }
    assert(start==53835u && RIFT_TAPE_LEAD==140u && VINE_TAPE_LEAD==141u);
    for (unsigned seed=1;seed<=65535u;++seed) check_opening((uint16_t)seed);
    assert(first_landmarks==(2u<<LOT_DESIGNS)-2u);
    assert(opening_sides==5u && forced_first==65535u);
    assert(order_count==24 && first_direction[0] && first_direction[1]);
    assert(first_kind[TEAR] && first_kind[CREEPER] && first_kind[ROOT] && first_kind[SWOOP]);
    for (unsigned lane=0;lane<4;++lane) assert(first_lane[lane]);
    for (unsigned at=min_first;at<=max_first;++at) assert(first_distance[at]);
    for (unsigned seed=1;seed<=256;++seed) check_street((uint16_t)(251u*seed));
    for (unsigned mask=0;mask<3;++mask)
        for (unsigned depth=0;depth<3;++depth) assert(deep_rifts[mask][depth]);
    assert(free_trails && paired && junctions && offer_count && split_masks==0x5eu);
    // Broad bands catch a regression to near-exclusive detours without
    // prescribing a quota on any one street, run or segment.
    unsigned rifts=splits+full_cracks+partial_cracks;
    assert(100*splits>28*rifts && 100*splits<42*rifts);
    assert(100*partial_cracks>23*rifts && 100*partial_cracks<37*rifts);
    assert(100*full_cracks>28*rifts && 100*full_cracks<42*rifts);
    assert(100*must_jump>18*hazards);
    printf("Minimum post-turn margin after steering: %u ticks\n", minimum_margin);
    printf("Rifts %u long, %u partial, %u full. %u forced jumps.\n",splits,partial_cracks,full_cracks,must_jump);
    printf("65535 start seeds, %u hazard orders, first centers %u–%u\n",order_count,min_first,max_first);
    printf("First rifts %u, low vines %u, high vines %u, bat waves %u\n",
           first_kind[TEAR],first_kind[CREEPER],first_kind[ROOT],first_kind[SWOOP]);
    printf("256 routes through 73000 units each: %u hazards, %u turns, %u paired and %u standalone trails\n",
           hazards,junctions,paired,free_trails);
    printf("%u long cuts in five layouts and %u optional outside lines over short hazards\n",
           splits,offer_count);
    return 0;
}
