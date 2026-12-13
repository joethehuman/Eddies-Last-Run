#include <gb/gb.h>
#include <gb/cgb.h>
#include "art.h"
#include "long_rift.h"
#include "road.h"
#include "road_copy.h"
#include "route.h"
#include "save.h"
#include "sound.h"
#include "ui.h"

#define RIFT_TAKEOFF_FRAMES 5u
#define ROAD_FEET 128u
#define LANE_WIDTH 34
#define TAPE_SIGHT 148
#define RECOVERY 420u

// Keep the ascent and descent independent of the pace. Shorter flights
// remove frames near the peak only, and a pace change cannot cut a jump.
static const uint8_t rise[] = {0,4,7,10,13,16,18,20,22,24,25,26,27,28,29,29,30,30,30};
static uint8_t jump_span, flight, crouch, turn_lead, turn_tail, hold_lead;

// Display work may skip a pose while the simulation follows the VBlank clock.
static uint16_t distance, pace, next_speed, chase, turn_start, run_seed;
static uint32_t score, best;
static uint8_t screen, fraction, rhythm, road_phase, level, points_fraction;
static uint8_t jump, slide, jump_buffer, slide_buffer, hit, bonus, death_timer, fail_reason;
static uint8_t district, turning, armed, new_record, tape_flash, turn_hold;
static int8_t lane, offset, turn_direction, turn_origin;
static uint8_t hud_delay, pace_flash, turn_length, hud_alert;
static uint16_t landmark_start, lot_clock, lot_step;
static uint8_t active_lot, welcome_pending, turn_settle;
static uint8_t rift_pending;
static uint16_t footfall_time;
static int16_t rift_contact;
static uint16_t easing_at;
static uint8_t easing_span;

static const char *hud_notice;
static char pace_notice[] = "PACE UP  01";
static volatile uint8_t sampled_keys, pending_presses;
static char hud_score[] = "SCORE 00000000    X1";

// Free-running visual cadence. Changing tiers never restarts a footfall.
static uint8_t stride_phase, stride_rate;

static void sample_controller(void) {
    uint8_t keys=joypad();
    uint8_t edges=keys & ~sampled_keys;
    sampled_keys=keys;
    if (edges) {
        // Keep the last distinct direction across refreshes. A fresh chord is neutral.
        uint8_t horizontal=edges & (J_LEFT | J_RIGHT);
        if (horizontal == (J_LEFT | J_RIGHT)) edges &= ~(J_LEFT | J_RIGHT);
        else if (horizontal) pending_presses &= ~(J_LEFT | J_RIGHT);
        pending_presses |= edges;
    }
}

static uint8_t multiplier(void) { return 1u + bonus; }

static void add_score(uint16_t value) {
    uint32_t sum = score + value;
    if (sum >= SCORE_MAX) {
        score=SCORE_MAX;
        for (uint8_t i=6;i<14;++i) hud_score[i]='9';
        return;
    }
    score=sum;
    // Increment the decimal mirror in place. Most updates change one digit.
    char *digit=hud_score+13;
    while (value) {
        uint8_t add;
        if (value<10u) { add=value; value=0; }
        else { add=value%10u; value/=10u; }
        if ((*digit+=add)>'9') { *digit-=10; ++value; }
        --digit;
    }
}

static void clear_hazard(uint8_t is_turn) {
    add_score((is_turn ? 100u : 35u) * multiplier());
    if (chase > 90u) chase -= 90u;
    else chase = 0;
}

// Keep tracking held buttons across every scene. Drop only the queued
// edges from the previous scene and the transfer before this one appeared.
static void enter_screen(uint8_t next) {
    __critical { pending_presses=0; }
    screen=next;
}

static void present_road(void) {
    road_hud(hud_score,"",0);
    road_init(district,turn_direction);
    art_init();
    art_eddie(80+offset,ROAD_FEET,0,ART_RUN,0);
    road_reveal();
    enter_screen(RUNNING);
    hud_delay = 0;
    hud_notice = 0;
}

// Level is zero based. Resolve the input limits into road units once
// per tier, so the cue and the control always use the same boundary.
static void tune_controls(void) {
    uint8_t ticks=34u-(level>>1);
    turn_lead=(pace*ticks+255u)>>8;
    turn_tail=(pace*(level<12u ? 3u : 2u)+255u)>>8;
    if (level<4u) hold_lead=TURN_LEAD;
    else if (level<24u) hold_lead=(pace*(ticks+(24u-level)*2u)+255u)>>8;
    else hold_lead=turn_hold=0;
    flight=JUMP_TICKS(level);
    crouch=29u-level/5u;
}

static void begin_run(uint8_t story) {
    if (story) {
        screen=OPENING;
        ui_opening(&pending_presses);
    }
    sound_stop();
    turn_length=road_turn_length();
    uint16_t clock_bits=sys_time ^ ((uint16_t)DIV_REG<<8);
    if (!run_seed) run_seed=0x6731u;
    run_seed ^= clock_bits;
    screen_off();
    // Keep the road cache resident through results for a fast retry.
    if (story) road_preload();
    route_reset(run_seed);
    run_seed=route_seed;
    route_update(0,0);
    score=0;
    distance=fraction=rhythm=road_phase=level=points_fraction=0;
    stride_phase=0u;
    stride_rate=8u;
    jump=slide=jump_buffer=slide_buffer=hit=bonus=death_timer=fail_reason=0;
    offset=lane=chase=turning=armed=tape_flash=turn_hold=0;
    tape_progress=line_flash=0;
    district=(uint8_t)(run_seed>>9)&7u;
    pace_flash=0;
    lot_clock=0;
    welcome_pending=1;
    turn_settle=0;
    rift_pending=0;
    easing_at=easing_span=0;
    active_lot=NO_LANDMARK;
    next_speed=PACE_INTERVAL;
    pace=PACE_START;
    tune_controls();
    turn_direction=-1;
    road_start_pan(-1,0,turn_length);
    score_digits(hud_score+6,0);
    hud_score[19]='1';
    present_road();
    sound_start();
}

static int16_t ahead_of(const Event *ev) { return (int16_t)(ev->at-distance); }

static int16_t find_turn(int8_t *direction) {
    for (uint8_t i = 0; i < route_count; ++i) {
        Event *ev = route_event(i);
        if (ev->flags & EVENT_DONE) continue;
        if (ev->kind!=TURN) break;
        *direction=ev->direction;
        return ahead_of(ev);
    }
    return NO_TURN;
}

static uint8_t jump_height(void) {
    if (!jump) return 0;
    uint8_t age=jump_span-jump;
    return rise[age<jump ? age : jump-1u];
}

static void register_record(void) {
    new_record = score > best;
    if (new_record) {
        best = score;
        store_record(best);
    }
}

static void finish_run(uint8_t reason) {
    fail_reason=reason;
    death_timer=38u;
    jump=slide=0;
    sound_fx(reason==END_RIFT ? SFX_RIFT : SFX_CAUGHT);
    register_record();
}

static void stumble(void) {
    bonus=tape_progress=line_flash=tape_flash=hud_delay=0;
    if (chase) {
        finish_run(END_BATS);
        return;
    }
    chase=RECOVERY;
    hit=22u;
    jump=slide=jump_buffer=slide_buffer=0;
    sound_fx(SFX_STUMBLE);
}

static uint8_t near_lane(uint8_t track, uint8_t tolerance) {
    int8_t dx = offset - ((int8_t)track - 1)*LANE_WIDTH;
    return dx >= -(int8_t)tolerance && dx <= (int8_t)tolerance;
}

static uint8_t blocked_lane(const Event *ev) {
    uint8_t runner_lane = CENTER_LANE;
    if (offset < -LANE_WIDTH/2) runner_lane = LEFT_LANE;
    if (offset > LANE_WIDTH/2) runner_lane = RIGHT_LANE;
    return ev->lanes & runner_lane;
}

static void collect(Event *ev, int16_t ahead) {
    if (ev->tape_lane == NO_TAPE) return;
    for (uint8_t i = 0; i < 3u; ++i) {
        uint8_t mask = 1u<<i;
        if ((ev->flags & mask) || ahead > tape_distance(ev,i)) continue;
        ev->flags |= mask;
        // At speed, the next line can start before the previous gold fades.
        if (!i) line_flash=0;
        if (near_lane(ev->tape_lane,16u) && jump_height()<9u) {
            add_score(25u*multiplier());
            tape_flash=24u;
            hud_delay=0;
            if (i==2u && !(ev->flags & LINE_MISSED)) {
                // The third tape still pays at the old rate. The new rate
                // applies immediately to the next clear, turn or pickup.
                tape_progress=0;
                if (bonus<4u) {
                    ++bonus;
                    line_flash=LINE_GLOW+26u;
                    sound_fx(SFX_RAISE);
                } else {
                    tape_flash=line_flash=LINE_GLOW;
                    sound_fx(SFX_LINE);
                }
            } else {
                if (!(ev->flags & LINE_MISSED)) tape_progress=i+1u;
                sound_fx(SFX_TAPE);
            }
        } else {
            tape_flash=tape_progress=hud_delay=0;
            ev->flags |= LINE_MISSED;
        }
    }
}

// A rift is a loss of support under the soles. Vines still require jump height.
static uint8_t passed_rift(const Event *ev, int16_t ahead) {
    uint8_t split=ev->kind==SPLIT;
    if (ahead>(split ? SPLIT_LENGTH : 12)) return 0;
    uint8_t over=split ? ahead>=0 && blocked_lane(ev) : rift_over(ev,offset,ahead);
    if (jump>2u) {
        rift_pending=0;
    } else if (rift_pending) {
        // A step back onto the intact shoulder also recovers a marginal landing.
        if (!over && (split || !rift_over(ev,offset,rift_contact))) rift_pending=0;
        else if ((uint16_t)(sys_time-footfall_time)>=RIFT_TAKEOFF_FRAMES &&
                 road_lip_shown(ev,rift_contact,RIFT_TAKEOFF_FRAMES)) {
            rift_pending=0;
            art_start_fall(80+offset,ev,rift_contact);
            finish_run(END_RIFT);
        }
    } else if (over) {
        if (jump) {
            art_start_fall(80+offset,ev,ahead);
            finish_run(END_RIFT);
        } else {
            rift_contact=split ? ahead : ((ahead+14)&~3)-12;
            footfall_time=sys_time;
            rift_pending=1;
        }
    }
    // Even a short rift at full pace must consume a pending footfall.
    return !rift_pending && (split ? ahead<0 : ahead<-(int16_t)(ev->rift_length*RIFT_HALF_LENGTH+2u));
}

static void check_events(void) {
    for (uint8_t i = 0; i < route_count; ++i) {
        Event *ev = route_event(i);
        int16_t ahead = ahead_of(ev);
        if (ahead > SPLIT_LENGTH) break;
        if (ev->flags & EVENT_DONE) continue;
        collect(ev,ahead);
        if (ev->kind==TEAR || ev->kind==SPLIT) {
            uint8_t passed=passed_rift(ev,ahead);
            if (death_timer) return;
            if (!passed) continue;
        } else if (ahead>0) continue;
        // Keep the intersection live through the last steering sample.
        if (ev->kind==TURN && !armed && ahead>=-(int16_t)turn_tail) continue;
        ev->flags |= EVENT_DONE;
        if (ev->kind==TAPES) continue;
        if (ev->kind==TURN) {
            if (!armed) {
                turn_direction=ev->direction;
                finish_run(END_TURN);
            } else {
                turn_start=distance;
                turn_origin=offset;
                turn_direction=ev->direction;
                road_start_pan(turn_direction,hit ? pace*3u/4u : pace,turn_length);
                turning=1;
                armed=0;
                clear_hazard(1);
                sound_fx(SFX_TURN);
            }
        } else {
            uint8_t clipped=0;
            if (ev->kind==CREEPER) clipped=blocked_lane(ev) && jump_height()<9u;
            if (ev->kind==ROOT) clipped=blocked_lane(ev) && slide==0;
            if (ev->kind==SWOOP) clipped=slide==0;
            if (clipped) stumble();
            else clear_hazard(0);
        }
        if (death_timer) return;
    }
}

static void handle_actions(uint8_t pressed) {
    if (jump) --jump;
    if (slide) --slide;
    if (pressed & (J_A|J_UP)) jump_buffer=7u;
    if (pressed & (J_DOWN|J_B)) slide_buffer=7u;
    if (!jump && hit < 13u && !turning) {
        if (jump_buffer) {
            slide=slide_buffer=jump_buffer=0;
            jump=jump_span=flight;
            sound_fx(SFX_JUMP);
        } else if (slide_buffer && !slide) {
            slide=crouch;
            slide_buffer=0;
            sound_fx(SFX_DUCK);
        }
    }
    if (slide_buffer) --slide_buffer;
    if (jump_buffer) --jump_buffer;
}

static void steer(uint8_t pressed) {
    if (turning) {
        uint8_t arc = (uint8_t)(distance-turn_start);
        if (arc >= turn_length) {
            turning=0;
            district=(district+8+turn_direction)&7u;
            turn_settle=8u;
            active_lot=NO_LANDMARK;
            road_phase=road_turn_exit_phase()+arc-turn_length;
            offset=lane=0;
            return;
        }
        turning=1u+(arc*16u)/turn_length;
        if (turning <= 7u) {
            int8_t apex=turn_direction*31;
            offset=turn_origin+((int16_t)(apex-turn_origin)*turning)/7;
        } else {
            offset=turn_direction*(int8_t)((17u-turning)*3u);
        }
        return;
    }

    int8_t direction=turn_direction;
    int16_t ahead=find_turn(&direction);
    uint8_t inside=direction<0 ? J_LEFT : J_RIGHT;
    uint8_t horizontal=pressed & (J_LEFT|J_RIGHT);
    // An edge in the entry buffer can become a turn only if held until
    // TAP. Earlier presses steer only. At tier 25 and up require a tap.
    if (!hold_lead || ahead>hold_lead || (sampled_keys & (J_LEFT|J_RIGHT))!=inside) turn_hold=0;
    else if (horizontal) turn_hold=horizontal==inside;
    if ((horizontal || turn_hold) && ahead<=turn_lead && ahead>=-(int16_t)turn_tail) {
        uint8_t commit=horizontal ? horizontal==inside : turn_hold;
        if (commit!=armed) sound_fx(SFX_LANE);
        armed=commit;
        turn_hold=0;
        // This press has one meaning. Cancelling restores the lane that
        // Eddie was aiming for before the turn command.
        pressed &= ~(J_LEFT|J_RIGHT);
    }
    if ((pressed&J_LEFT) && !(pressed&J_RIGHT) && lane > -1) {
        --lane;
        sound_fx(SFX_LANE);
    }
    if ((pressed&J_RIGHT) && !(pressed&J_LEFT) && lane < 1) {
        ++lane;
        sound_fx(SFX_LANE);
    }
    int8_t goal=(armed ? direction : lane)*LANE_WIDTH;
    int8_t difference=goal-offset;
    if (difference > 4) offset+=4;
    else if (difference < -4) offset-=4;
    else offset=goal;
}

static void tick(uint8_t pressed) {
    ++rhythm;
    stride_phase+=stride_rate;
    sound_tick(chase ? 2u : 0u,pace);
    if (death_timer) {
        if (fail_reason==END_RIFT && !road_fall_ready()) return;
        if (--death_timer == 0) {
            ui_results(score,best,new_record,fail_reason);
            enter_screen(CAUGHT);
        }
        return;
    }

    if (lot_clock<600u) ++lot_clock;
    if (turn_settle) --turn_settle;
    if (hit && --hit==10u) sound_fx(SFX_BATS);
    if (chase && --chase == 0) sound_fx(SFX_LANE);
    if (tape_flash) --tape_flash;
    if (line_flash && !--line_flash) hud_delay=0;
    if (pace_flash) --pace_flash;
    handle_actions(pressed);

    // A committed footfall stays at the painted lip while the LCD catches up.
    // A fresh jump resumes travel on its own input tick.
    uint16_t travel=fraction;
    if (!rift_pending || jump) travel+=hit ? pace*3u/4u : pace;
    fraction = (uint8_t)travel;
    uint8_t stride = travel>>8;
    distance += stride;
    road_phase += stride;
    if (road_phase >= 36u) road_phase-=36u;
    if (pace < PACE_MAX && (int16_t)(distance-next_speed) >= 0) {
        pace += PACE_STEP;
        ++level;
        stride_rate=level<24u ? 8u+level/3u : 16u;
        pace_flash=180u;
        pace_notice[9]='0'+(level+1u)/10u;
        pace_notice[10]='0'+(level+1u)%10u;
        next_speed += PACE_GAP(level);
        tune_controls();
    }
    points_fraction += stride;
    if (points_fraction >= 8u) {
        points_fraction -= 8u;
        add_score(1u);
    }
    route_update(distance,level);
    steer(pressed);
    check_events();
}

// find_turn cannot show a junction until the preceding hazard clears.
// Reserve its longest possible gap and nine units for the last page swap.
#define JUNCTION_CLEARANCE (JUNCTION_GAP + GAP_JITTER + 9u)
static uint8_t roadside_lot(uint8_t *age) {
    if (turning || turn_settle) return NO_LANDMARK;
    if (active_lot!=NO_LANDMARK) {
        uint16_t elapsed=active_lot==WELCOME_LOT ? distance-landmark_start :
                         ((distance-landmark_start)*lot_step)>>8;
        if (elapsed<(active_lot==WELCOME_LOT ? WELCOME_TRAVEL : LANDMARK_DURATION)) {
            *age=(uint8_t)elapsed;
            return active_lot;
        }
        active_lot=NO_LANDMARK;
    }
    if (death_timer) return NO_LANDMARK;
    if (welcome_pending) {
        if (distance<route_welcome_at) return NO_LANDMARK;
        welcome_pending=0;
        active_lot=WELCOME_LOT;
        landmark_start=route_welcome_at;
        lot_clock=0;
        *age=(uint8_t)(distance-landmark_start);
        return active_lot;
    }
    if (lot_clock<260u) return NO_LANDMARK;
    // Even an unqueued junction just beyond the horizon must be safe.
    // Use a fixed stretch of road for the whole elevation. Its span
    // grows more slowly than pace, from about 145 ticks down to 98.
    // Distance also keeps the lot moving with a stumble or a held lip.
    uint16_t span=168u+6u*level;
    if (span>ROUTE_LOOKAHEAD-JUNCTION_CLEARANCE) return NO_LANDMARK;
    for (uint8_t i=0; i<route_count; ++i) {
        const Event *ev=route_event(i);
        // A hanging vine sweeps out across both shoulders. Let it
        // clear, or finish the pass before it reaches the near verge.
        uint8_t bend=ev->kind==TURN;
        if (!bend && ev->kind!=ROOT) continue;
        int16_t ahead=ahead_of(ev);
        if (bend && (ev->flags&EVENT_DONE)) continue;
        if (!bend && ahead < -5) continue;
        ahead-=bend ? JUNCTION_CLEARANCE : 12;
        if (ahead<(int16_t)span) return NO_LANDMARK;
        if (bend) break;
    }
    // Never compress a building to squeeze it in before a corner.
    uint8_t lot=route_next_landmark();
    landmark_start=distance;
    lot_step=(LANDMARK_DURATION*256u+span-1u)/span;
    lot_clock=0;
    *age=0;
    active_lot=lot;
    return lot;
}

static const Event *draw_events(uint8_t *landmark) {
    const Event *road_hazard = 0;
    art_roadside_begin();
    // The falling pose, bats and crack details can fill a scanline.
    // The final map is already locked. Retire uncollectible tapes only
    // once the loss is committed, never during the rescue window.
    if (death_timer && fail_reason==END_RIFT) {
        art_roadside_end();
        return 0;
    }
    for (uint8_t i=0; i<route_count; ++i) {
        Event *ev = route_event(i);
        int16_t ahead=ahead_of(ev);
        if (turning || ahead>SPLIT_FAR+8 ||
            (ev->kind==TURN && !(ev->flags & EVENT_DONE))) break;
        if (!road_hazard && ahead<166 && ahead>=-22 &&
            (ev->kind==TEAR || ev->kind==ROOT || ev->kind==CREEPER)) road_hazard=ev;
        if (!road_hazard && ev->kind==SPLIT && ahead>=SPLIT_LAST) road_hazard=ev;
        if (ev->kind==SWOOP) {
            // Give the welcome sign's object ink a full map swap to clear
            // before the incoming formation and its tapes share those rows.
            if (*landmark==WELCOME_LOT && ahead<=180 && ahead>=-22) *landmark=NO_LANDMARK;
            // The flock flies on even if a second hit stops the road.
            int16_t flight=ahead;
            if (death_timer && ahead<=0) flight-=(38u-death_timer)*2u;
            if (flight<=150 && flight>=-WAVE_EXIT) art_wave(flight+WAVE_EXIT,rhythm);
        }
        // Let the first hazard leave before the town line comes into view.
        // Never lure the runner off the dry shoulder before the far lip.
        if (ev->kind==TAPES && welcome_pending) break;
        if (ev->tape_lane!=NO_TAPE) {
            for (int8_t tape=2; tape>=0; --tape) {
                int16_t d=ahead-tape_distance(ev,tape);
                if ((ev->flags&(1u<<tape)) || d<0 || d>TAPE_SIGHT) continue;
                art_pickup(d,ev->tape_lane);
            }
            if (!(ev->flags & 4u)) break;
        }
        if (!(ev->flags & EVENT_DONE) &&
            (ev->kind==TEAR || ev->kind==CREEPER || ev->kind==SPLIT)) break;
    }
    art_roadside_end();
    return road_hazard;
}

static const char *approach_notice(const Event *ev) {
    if (ev->kind==SWOOP) return "DEMOBATS AHEAD";
    if (ev->kind==CREEPER) {
        if (ev->lanes==(LEFT_LANE|CENTER_LANE)) return "LOW VINE  RIGHT OPEN";
        if (ev->lanes==(CENTER_LANE|RIGHT_LANE)) return "LOW VINE   LEFT OPEN";
        return "LOW VINES AHEAD";
    }
    if (ev->kind==ROOT) return "HIGH VINES AHEAD";
    switch (ev->lanes) {
        case LEFT_LANE|CENTER_LANE: return "RIFT   RIGHT CLEAR";
        case CENTER_LANE|RIGHT_LANE: return "RIFT   LEFT CLEAR";
        default: return "RIFT AHEAD";
    }
}

static const char *hazard_notice(uint8_t *alert) {
    for (uint8_t i=0; i<route_count; ++i) {
        const Event *ev=route_event(i);
        int16_t ahead=ahead_of(ev);
        if (ev->flags&EVENT_DONE) continue;
        if (ev->kind==SPLIT) {
            if (ahead>SPLIT_FAR) break;
            *alert=blocked_lane(ev)!=0;
            switch (ev->lanes) {
                case LEFT_LANE|CENTER_LANE:
                    return *alert ? "LONG RIFT  RIGHT >>>" : "LONG RIFT STAY RIGHT";
                case CENTER_LANE|RIGHT_LANE:
                    return *alert ? "<<< LEFT   LONG RIFT" : "STAY LEFT  LONG RIFT";
                case CENTER_LANE:
                    if (ahead<=SPLIT_LENGTH && !*alert)
                        return offset<0 ? "STAY LEFT  LONG RIFT" : "LONG RIFT STAY RIGHT";
                    return ev->tape_lane==0 ? "<TAPES   RIFT  OPEN>" : "<OPEN   RIFT  TAPES>";
                case LEFT_LANE: return "CENTER OR RIGHT  >>";
                default: return "<<  LEFT OR CENTER";
            }
        }
        if (ahead<0 && ev->kind!=TEAR) continue;
        if (ahead>148) break;
        if (ev->kind==TAPES) {
            if (welcome_pending) return "";
            // The next hazard can take over just after the third tape.
            // Explain the reward during the approach, while it is in reach.
            return bonus<4u && !(ev->flags&LINE_MISSED)
                ? "< > ALL 3 TAPES  +1X" : "< > COLLECT TAPES";
        }
        // Leave enough airtime for the far lip when the jump prompt first appears.
        uint8_t half=ev->kind==TEAR ? ev->rift_length*RIFT_HALF_LENGTH : 0u;
        // Boots need three ticks of rise to clear a low vine. Give that
        // command four more ticks (two normal road drawings) to respond.
        uint8_t cue=ev->kind==CREEPER ? 28u : half ? 24u : 26u;
        if (level<5u) cue+=3u;
        else if (level>=25u) cue-=(level-23u)/2u;
        if (!half && ev->kind!=CREEPER && cue>crouch) cue=crouch;
        uint8_t start=((pace*cue)>>8)+half;
        if (half) {
            uint8_t far_limit=(pace*(flight-4u)>>8)-half;
            if (start>far_limit) start=far_limit;
        }
        if (ahead>start) return approach_notice(ev);
        if (ev->lanes!=ALL_LANES && !blocked_lane(ev) && lane) return approach_notice(ev);
        *alert=NOTICE_ACTION;
        if (ev->kind==TEAR) return "A/UP JUMP THE RIFT";
        if (ahead<=half+(pace>>8)*2u) return approach_notice(ev);
        if (ev->kind==ROOT) return "B/DOWN DUCK VINES";
        if (ev->kind==CREEPER) return "A/UP JUMP LOW VINES";
        return "B/DOWN DUCK DEMOBATS";
    }
    if (chase) {
        *alert=NOTICE_ACTION;
        return hit ? "STUMBLE  X1" : "BATS CLOSE";
    }
    if (tape_flash) {
        if (!line_flash) return "+ CASSETTE";
        return line_flash>LINE_GLOW ? "3 TAPES   +1X" : "3 TAPES   MAX X5";
    }
    if (pace_flash) return pace_notice;
    return "";
}

static void update_hud(int16_t turn_ahead, int8_t direction) {
    uint8_t alert=NOTICE_NORMAL;
    const char *message="";
    if (death_timer) {
        alert=NOTICE_ACTION;
        if (fail_reason==END_TURN) message="MISSED THE TURN";
        else if (fail_reason==END_RIFT) message="FELL INTO THE RIFT";
        else message="CAUGHT";
    } else if (turning) {
        message=direction<0 ? "LEFT TURN   + BONUS" : "RIGHT TURN  + BONUS";
    } else if (turn_ahead <= TURN_LEAD) {
        // The next input runs on the first tick of a batch, even if
        // the page spans two or three refreshes. Never advertise a tap
        // before that step can accept it. Reserve red for the action.
        uint8_t stride=(hit ? pace*3u/4u : pace)>>8;
        alert=NOTICE_WAIT;
        if (armed) message=direction<0 ? "<<  LEFT READY" : "RIGHT READY  >>";
        else if (turn_ahead<=turn_lead+stride) {
            alert=NOTICE_ACTION;
            message=direction<0 ? "<<  TAP LEFT" : "TAP RIGHT  >>";
        } else if (turn_hold) message=direction<0 ? "<<  HOLD LEFT" : "HOLD RIGHT  >>";
        else message=direction<0 ? "<<  LEFT TURN AHEAD" : "RIGHT TURN AHEAD  >>";
    } else message=hazard_notice(&alert);
    if (!hud_delay) {
        hud_score[19]='0'+multiplier();
    }
    if (!hud_delay || message != hud_notice || alert != hud_alert) {
        // The tape display can change during a long command. Keep a
        // previously drawn caption unless the pace digits can have changed.
        road_hud(hud_score,message!=hud_notice || message==pace_notice ? message : 0,alert);
        hud_notice=message;
        hud_alert=alert;
    }
    hud_delay=(hud_delay+1u)&3u;
}

static void draw_run(void) {
    int8_t direction=turn_direction;
    int16_t turn_ahead=turning ? NO_TURN : find_turn(&direction);
    if (turn_ahead<0 || (death_timer && fail_reason==END_TURN)) turn_ahead=0;
    uint8_t height=jump_height();
    uint8_t pose=ART_RUN;
    if (death_timer) pose=ART_HIT;
    else if (jump) pose=ART_JUMP;
    else if (slide) pose=ART_SLIDE;
    else if (hit) pose=ART_HIT;
    else if (turning || armed) pose=direction<0 ? ART_LEFT : ART_RIGHT;
    else if (offset != lane*LANE_WIDTH) pose=offset<lane*LANE_WIDTH ? ART_RIGHT : ART_LEFT;
    update_hud(turn_ahead,direction);
    if (!turning && turn_ahead<=TURN_LEAD && turn_ahead>=0)
        pan_target=direction>0 ? 0u : 160u;
    // A streaming road can carry the draw across VBlank. Keep the last full
    // actor list on the LCD while standard OAM is being assembled.
    uint8_t actor_page=_shadow_OAM_base;
    if (actor_page==(uint8_t)((uint16_t)shadow_OAM>>8)) { DISABLE_OAM_DMA; }
    uint8_t falling=death_timer && fail_reason==END_RIFT && road_fall_ready();
    if (falling)
        art_fall(80+offset,38u-death_timer);
    else {
        uint8_t frame=stride_phase>>6;
        if (pose==ART_SLIDE) frame=slide>=7u && slide<=18u;
        if (pose==ART_HIT) frame=death_timer ? death_timer<24u : hit<=12u;
        art_eddie(80+offset,ROAD_FEET,height,pose,frame);
    }
    uint8_t landmark_age=0;
    uint8_t landmark=roadside_lot(&landmark_age);
    if (landmark==WELCOME_LOT) road_phase=landmark_age%36u;
    const Event *road_hazard=draw_events(&landmark);
    int16_t road_ahead=road_hazard ? ahead_of(road_hazard) : 0;
    art_bats(80+offset,chase || (death_timer && fail_reason!=END_RIFT),rhythm);
    _shadow_OAM_base=actor_page;
    // Poses take up to three VBlanks to stream into the hidden map.
    int16_t preview=road_ahead-((pace>>8)+1u)*2u;
    // Show the exact native cel used to decide support throughout the takeoff window.
    uint8_t floor=road_phase;
    if (rift_pending) {
        preview=rift_contact;
        // A held long cut is drawn at the boot contact, without the usual
        // two-tick lead. Align only the displayed road to that lip.
        if (road_hazard && road_hazard->kind==SPLIT)
            floor=(144u-(uint8_t)preview)%36u;
    }
    uint8_t arc_step=turning ? 1u+(uint8_t)(distance-turn_start) : 0u;
    // Ease the repeating road into the near, precomposited contact
    // frames over the length of the approach. Never reset it on exit.
    if (road_hazard && preview<=SPLIT_FAR && preview>=-20 && !rift_pending) {
        int16_t approach=preview;
        if (road_hazard->kind==SPLIT) approach-=SPLIT_LENGTH;
        uint16_t target=(preview>180 ? 324 : 180)-preview;
        while (target>=36u) target-=36u;
        if (approach<=60) road_phase=floor=(uint8_t)target;
        else {
            // A close pair can hide much of the second approach. Start
            // blending on its first draw instead of jumping halfway in.
            if (!easing_span || road_hazard->at!=easing_at) {
                easing_at=road_hazard->at;
                easing_span=(uint8_t)(approach-60);
            }
            int16_t error=floor-target;
            if (error>=18) error-=36;
            if (error< -18) error+=36;
            int8_t step=target+error*(approach-60)/easing_span;
            floor=step<0 ? step+36 : step>=36 ? step-36 : step;
        }
    }
    road_draw(district,direction,turn_ahead,arc_step,floor,
              road_hazard,preview,landmark,landmark_age);
    // The VBlank handler consumes the clipped tiles and complete actor list together.
    if (falling) fall_pending=1;
}

// Stop at the accepted input boundary. The caller keeps its elapsed time,
// road presentation and pending simulation step on its own stack.
static uint8_t pause_run(void) {
    sound_quiet();
    ui_pause(score);
    screen=PAUSED;
    for (;;) {
        vsync();
        uint8_t keys;
        __critical {
            keys=pending_presses;
            pending_presses=0;
        }
        if (keys & J_SELECT) {
            sound_stop();
            register_record();
            ui_results(score,best,new_record,END_QUIT);
            enter_screen(CAUGHT);
            return 0;
        }
        if (keys & J_START) {
            ui_resume();
            // Let the restored LCD scan out before accepting the next move.
            vsync();
            road_pan_unfreeze();
            if (rift_pending) footfall_time=sys_time;
            screen=RUNNING;
            __critical {
                keys |= pending_presses;
                pending_presses=0;
            }
            return keys & ~J_START;
        }
    }
}

void main(void) {
    ENABLE_OAM_DMA;
    disable_interrupts();
    sampled_keys=joypad();
    add_VBL(sample_controller);
    enable_interrupts();
    ui_dedication();
    uint16_t dedication_start=sys_time;
    cpu_fast();
    __critical { sample_controller(); }
    sound_init();
    best=load_record();
    ui_prepare_title(best);
    while ((uint16_t)(sys_time-dedication_start)<150u &&
           !(pending_presses & (J_A|J_START))) vsync();
    ui_reveal_title();
    enter_screen(TITLE);
    // A fresh edge is retained while the now-hidden map is being restored.
    ui_prepare_strum(best);
    uint16_t last=sys_time;
    for (;;) {
        vsync();
        if (screen==TITLE) ui_title_frame();
        if (screen==RUNNING) {
            road_present();
        }
        // Capture edges even when a larger road map spans an extra VBlank.
        disable_interrupts();
        uint16_t now=sys_time;
        uint8_t pressed=pending_presses;
        pending_presses=0;
        enable_interrupts();
        uint8_t elapsed=(uint8_t)(now-last);
        last=now;
        if (screen==RUNNING) {
            if ((pressed&J_START) && !death_timer) {
                pressed=pause_run();
                last=sys_time;
                if (screen!=RUNNING) continue;
            }
            if (!elapsed) elapsed=1;
            if (elapsed>4u) elapsed=4u;
            do {
                tick(pressed);
                pressed=0;
            } while (--elapsed && screen==RUNNING);
            if (screen==RUNNING) {
                camera_tick=last;
                draw_run();
            }
        } else {
            sound_tick(0,PACE_START);
            if (screen==CAUGHT && new_record) ui_record_frame();
            if (screen==TITLE) {
                if (pressed & (J_B|J_SELECT)) {
                    ui_guide();
                    enter_screen(GUIDE);
                } else if (pressed & (J_START|J_A)) begin_run(1);
            } else if (screen==GUIDE || screen==CAUGHT) {
                if (pressed & J_B) { ui_title(best); enter_screen(TITLE); }
                else if (pressed & (J_START|J_A)) begin_run(screen==GUIDE);
            }
            last=sys_time;
        }
    }
}
