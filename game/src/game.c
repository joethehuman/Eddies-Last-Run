#include <gb/gb.h>
#include <gb/cgb.h>
#include "art.h"
#include "road.h"
#include "road_copy.h"
#include "route.h"
#include "save.h"
#include "sound.h"
#include "ui.h"

#include "rift_support.h"

#define RIFT_TAKEOFF_FRAMES 5u
#define ROAD_FEET 128u
#define LANE_WIDTH 34
#define TAPE_SIGHT 148
#define TURN_PRESS_TICKS 34u
#define TURN_GRACE_TICKS 3u
#define JUMP_LENGTH 38u
#define SLIDE_LENGTH 29u
#define RECOVERY 420u

static const uint8_t jump_arc[JUMP_LENGTH] = {
    0,4,7,10,13,16,18,20,22,24,25,26,27,28,29,29,30,30,30,
    30,30,29,29,28,27,26,25,24,22,20,18,16,13,10,7,4,2,0
};

// Display work may skip a pose while the simulation follows the VBlank clock.
static uint16_t distance, pace, next_speed, chase, turn_start, run_seed;
static uint32_t score, best;
static uint8_t screen, fraction, rhythm, road_phase, level, points_fraction;
static uint8_t jump, slide, jump_buffer, slide_buffer, hit, streak, death_timer, fail_reason;
static uint8_t district, turning, armed, new_record, tape_flash;
static int8_t lane, offset, turn_direction, turn_origin;
static uint8_t hud_delay, pace_flash, turn_length, hud_alert;
static uint16_t landmark_start, lot_clock, lot_step;
static uint8_t active_lot, alternate_lots, welcome_pending;
static uint8_t rift_pending;
static uint16_t footfall_time;
static int8_t rift_contact;

static const char *hud_notice;
static char pace_notice[] = "PACE UP  01";
static volatile uint8_t sampled_keys, pending_presses;
static char hud_score[] = "SCORE 00000000    X1";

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

static uint8_t multiplier(void) { return 1u + streak/3u; }

static void add_score(uint16_t value) {
    uint32_t sum = score + value;
    score = sum > SCORE_MAX ? SCORE_MAX : sum;
}

static void clear_hazard(uint8_t is_turn) {
    if (streak < 12u) ++streak;
    add_score((is_turn ? 100u : 35u) * multiplier());
    if (chase > 90u) chase -= 90u;
    else chase = 0;
}

static void present_road(void) {
    road_hud(hud_score,"",0);
    road_init(district,turn_direction);
    art_init();
    art_eddie(80+offset,ROAD_FEET,0,ART_RUN,0);
    road_reveal();
    screen = RUNNING;
    hud_delay = 0;
    hud_notice = 0;
}

static void begin_run(void) {
    turn_length=road_turn_length();
    uint16_t clock_bits=sys_time ^ ((uint16_t)DIV_REG<<8);
    if (!run_seed) run_seed=0x6731u;
    run_seed ^= clock_bits;
    screen_off();
    route_reset(run_seed);
    run_seed=route_seed;
    route_update(0,0);
    score=0;
    distance=fraction=rhythm=road_phase=level=points_fraction=0;
    jump=slide=jump_buffer=slide_buffer=hit=streak=death_timer=fail_reason=0;
    offset=lane=chase=turning=armed=tape_flash=0;
    district=(uint8_t)(run_seed>>9)&7u;
    pace_flash=0;
    lot_clock=0;
    welcome_pending=1;
    rift_pending=0;
    alternate_lots=0;
    active_lot=NO_LANDMARK;
    next_speed=PACE_INTERVAL;
    pace=PACE_START;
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

static uint8_t jump_height(void) { return jump ? jump_arc[JUMP_LENGTH-jump] : 0; }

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
    if (chase) {
        finish_run(END_BATS);
        return;
    }
    chase=RECOVERY;
    hit=22u;
    streak=0;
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
        if (near_lane(ev->tape_lane,16u) && jump_height()<9u) {
            add_score(25u*multiplier());
            tape_flash=24u;
            sound_fx(SFX_TAPE);
        }
    }
}

// A rift is a loss of support under the soles. Vines still require jump height.
static uint8_t passed_rift(const Event *ev, int16_t ahead) {
    if (ahead>12) return 0;
    uint8_t layout=(ev->rift_length-1u)*3u + (ev->lanes==ALL_LANES ? 0u :
                   (ev->lanes & RIGHT_LANE ? 2u : 1u));
    const RiftContact *lip=&rift_support[layout][offset+LANE_WIDTH];
    uint8_t over=ahead<=lip->near && ahead>=lip->far;
    if (jump>2u) {
        rift_pending=0;
    } else if (rift_pending) {
        // A step back onto the intact shoulder also recovers a marginal landing.
        if (!over && (rift_contact>lip->near || rift_contact<lip->far)) rift_pending=0;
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
            rift_contact=(int8_t)(((ahead+14)&~3)-12);
            footfall_time=sys_time;
            rift_pending=1;
        }
    }
    // Even a short rift at full pace must consume a pending footfall.
    return !rift_pending && ahead<-(int16_t)(ev->rift_length*RIFT_HALF_LENGTH+2u);
}

static void check_events(void) {
    for (uint8_t i = 0; i < route_count; ++i) {
        Event *ev = route_event(i);
        int16_t ahead = ahead_of(ev);
        if (ahead > (int16_t)MAX_TAPE_LEAD) break;
        if (ev->flags & EVENT_DONE) continue;
        collect(ev,ahead);
        if (ev->kind==TEAR) {
            uint8_t passed=passed_rift(ev,ahead);
            if (death_timer) return;
            if (!passed) continue;
        } else if (ahead>0) continue;
        // Keep the intersection live through the last three ticks of steering.
        if (ev->kind==TURN && !armed && -ahead<=(int16_t)((pace*TURN_GRACE_TICKS+255u)>>8)) continue;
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
            jump=JUMP_LENGTH;
            sound_fx(SFX_JUMP);
        } else if (slide_buffer && !slide) {
            slide=SLIDE_LENGTH;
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
    if (horizontal && ahead<=(int16_t)((pace*TURN_PRESS_TICKS+255u)>>8) &&
        ahead>=-(int16_t)((pace*TURN_GRACE_TICKS+255u)>>8)) {
        if (horizontal==inside && !armed) sound_fx(SFX_LANE);
        armed=horizontal==inside;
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
    sound_tick(chase ? 2u : 0u,pace);
    if (death_timer) {
        if (fail_reason==END_RIFT && !road_fall_ready()) return;
        if (--death_timer == 0) {
            ui_results(score,best,new_record,fail_reason);
            screen=CAUGHT;
        }
        return;
    }

    if (lot_clock<600u) ++lot_clock;
    if (hit && --hit==10u) sound_fx(SFX_BATS);
    if (chase && --chase == 0) sound_fx(SFX_LANE);
    if (tape_flash) --tape_flash;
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
        pace_flash=180u;
        pace_notice[9]='0'+(level+1u)/10u;
        pace_notice[10]='0'+(level+1u)%10u;
        next_speed += PACE_INTERVAL;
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

static void project(int16_t ahead, uint8_t track, uint8_t *x, uint8_t *y) {
    uint8_t depth = 1260u/(uint8_t)(ahead+17);
    int8_t displacement = ((int8_t)track-1)*((uint16_t)depth*LANE_WIDTH/74u);
    *x = 80 + displacement;
    *y = 54u + depth;
}

static void draw_wave(int16_t ahead) {
    // Offset their height enough to keep the three wings readable at contact.
    static const int8_t flight_height_offsets[] = {23,-29,-3};
    uint8_t depth = 1260u/(uint8_t)(ahead+17);
    uint8_t size = depth<11 ? 0u : depth<20 ? 1u : depth<37 ? 2u : depth<57 ? 3u : 4u;
    int16_t y = 54u+(uint16_t)depth*56u/100u;
    int16_t spacing = (uint16_t)depth*LANE_WIDTH/74u;
    // The far formation clears the treeline before diving. Give each distant
    // head its own silhouette while the three lane centers still converge.
    if (depth<20u) y-=(20u-depth)*3u/4u;
    if (spacing<7) spacing=7;
    for (uint8_t track=0; track<3u; ++track) {
        int16_t x = 80+((int8_t)track-1)*spacing;
        int16_t stagger = (int16_t)flight_height_offsets[track]*depth/74;
        uint8_t phase = (rhythm+track*3u)>>2;
        art_swoop(x,y+stagger,size,phase);
    }
}

// The four-color enamel still needs its own map. Only repeat it in
// district zero when a complete stripe-aligned pass fits between events.
static uint8_t welcome_fits(void) {
    if (road_phase>5u) return 0;
    for (uint8_t i=0; i<route_count; ++i) {
        const Event *event=route_event(i);
        int16_t ahead=ahead_of(event);
        if (ahead > (int16_t)(TURN_LEAD+WELCOME_TRAVEL+8u)) break;
        if (ahead < -24 || event->kind==TAPES) continue;
        int16_t lead;
        if (event->kind==TURN) {
            if (event->flags & EVENT_DONE) continue;
            lead=TURN_LEAD;
        } else if (event->kind==SWOOP) lead=180;
        else lead=156+2*((pace>>8)+1u);
        if (ahead-lead-4<(int16_t)WELCOME_TRAVEL) return 0;
    }
    return 1;
}

// A complete approach takes 144 running ticks. Begin a little earlier
// before a junction, or wait for the next straight when already banking.
// The generator queues 570 units ahead, beyond the longest pass at top pace.
static uint8_t roadside_lot(uint8_t *age) {
    if (turning) return NO_LANDMARK;
    if (active_lot!=NO_LANDMARK) {
        uint16_t elapsed=active_lot==WELCOME_LOT ? distance-landmark_start :
                         (lot_clock*lot_step)>>8;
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
        alternate_lots|=1u;
        lot_clock=0;
        *age=(uint8_t)(distance-landmark_start);
        return active_lot;
    }
    if (lot_clock<290u) return NO_LANDMARK;
    uint16_t room=255u;
    for (uint8_t i=0; i<route_count; ++i) {
        const Event *ev=route_event(i);
        // A hanging vine sweeps out across both shoulders. Let it
        // clear, or finish the pass before it reaches the near verge.
        uint8_t bend=ev->kind==TURN;
        if (!bend && ev->kind!=ROOT) continue;
        int16_t ahead=ahead_of(ev);
        if (bend && (ev->flags&EVENT_DONE)) continue;
        if (!bend && ahead < -5) continue;
        // The sign and vines reach the outside columns only at the end
        // of their approach. Leave space for the hazard preview and DMA.
        if (ahead<=12) return NO_LANDMARK;
        uint16_t ticks=((uint32_t)(ahead-12)<<8)/(pace+PACE_STEP);
        if (ticks<room) room=ticks;
        if (bend) break;
    }
    // Aim for 5.8 seconds, with up to a second of leeway on short blocks.
    if (room<86u || (lot_clock<300u && room>100u) ||
        (lot_clock<346u && room>LANDMARK_DURATION+4u)) return NO_LANDMARK;
    uint8_t mask=1u<<district;
    uint8_t lot=district+((alternate_lots & mask) ? 8u : 0u);
    alternate_lots^=mask;
    if (lot==WELCOME_LOT) {
        if (welcome_fits()) landmark_start=distance-road_phase;
        else lot=16u;  // An occupied street gets a bungalow opposite the tower.
    }
    lot_step=room<LANDMARK_DURATION ? (LANDMARK_DURATION*256u+room-1u)/room : 256u;
    lot_clock=0;
    *age=lot==WELCOME_LOT ? road_phase : 0u;
    active_lot=lot;
    return lot;
}

static const Event *draw_events(uint8_t *landmark) {
    const Event *road_hazard = 0;
    art_roadside_begin();
    for (uint8_t i=0; i<route_count; ++i) {
        Event *ev = route_event(i);
        int16_t ahead=ahead_of(ev);
        if (turning || ahead>TAPE_SIGHT+(int16_t)MAX_TAPE_LEAD ||
            (ev->kind==TURN && !(ev->flags & EVENT_DONE))) break;
        if (!road_hazard && ahead<166 && ahead>=-22 &&
            (ev->kind==TEAR || ev->kind==ROOT || ev->kind==CREEPER)) road_hazard=ev;
        if (ev->kind==SWOOP) {
            // Give the welcome sign's object ink a full map swap to clear
            // before the incoming formation and its tapes share those rows.
            if (*landmark==WELCOME_LOT && ahead<=180 && ahead>=-22) *landmark=NO_LANDMARK;
            if (ahead<=150 && ahead>=-8) draw_wave(ahead);
        }
        if (ev->tape_lane==NO_TAPE) continue;
        for (int8_t tape=2; tape>=0; --tape) {
            int16_t d=ahead-tape_distance(ev,tape);
            if ((ev->flags&(1u<<tape)) || d<0 || d>TAPE_SIGHT) continue;
            uint8_t x,y;
            project(d,ev->tape_lane,&x,&y);
            uint8_t size=y<73 ? 0u : y<88 ? 1u : y<108 ? 2u : 3u;
            art_cassette(x,y-2u,size);
        }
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
        if (ahead<0 && ev->kind!=TEAR) continue;
        if (ahead>148) break;
        if (ev->kind==TAPES) return "< > COLLECT TAPES";
        // Leave enough airtime for the far lip when the jump prompt first appears.
        uint8_t half=ev->kind==TEAR ? ev->rift_length*RIFT_HALF_LENGTH : 0u;
        uint8_t start=(pace*24u>>8)+half;
        if (half) {
            uint8_t far_limit=(pace*33u>>8)-half;
            if (start>far_limit) start=far_limit;
        }
        if (ahead>start) return approach_notice(ev);
        *alert=1;
        if (ev->kind==TEAR) return "A/UP JUMP THE RIFT";
        if (ahead<=half+(pace>>8)*2u) return approach_notice(ev);
        if (ev->kind==ROOT) return "B/DOWN DUCK VINES";
        if (ev->kind==CREEPER) return "A/UP JUMP LOW VINES";
        return "B/DOWN DUCK DEMOBATS";
    }
    if (chase) {
        *alert=1;
        return "BATS CLOSE";
    }
    if (tape_flash) return "+ CASSETTE";
    if (pace_flash) return pace_notice;
    return "";
}

static void update_hud(int16_t turn_ahead, int8_t direction) {
    uint8_t alert=0;
    const char *message="";
    if (death_timer) {
        alert=1;
        if (fail_reason==END_TURN) message="MISSED THE TURN";
        else if (fail_reason==END_RIFT) message="FELL INTO THE RIFT";
        else message="CAUGHT";
    } else if (turning) {
        message=direction<0 ? "LEFT TURN   + BONUS" : "RIGHT TURN  + BONUS";
    } else if (turn_ahead <= TURN_LEAD) {
        alert=1;
        if (armed) message=direction<0 ? "<<  LEFT READY" : "RIGHT READY  >>";
        else if (turn_ahead<=(int16_t)((pace*TURN_PRESS_TICKS+255u)>>8)) message=direction<0 ? "<<  TAP LEFT" : "TAP RIGHT  >>";
        else message=direction<0 ? "<<  LEFT TURN AHEAD" : "RIGHT TURN AHEAD  >>";
    } else message=hazard_notice(&alert);
    if (!hud_delay) {
        score_digits(hud_score+6,score);
        hud_score[19]='0'+multiplier();
    }
    if (!hud_delay || message != hud_notice || alert != hud_alert) {
        road_hud(hud_score,message,alert);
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
    else
        art_eddie(80+offset,ROAD_FEET,height,pose,rhythm>>(level>=8u ? 2u : 3u));
    uint8_t landmark_age=0;
    uint8_t landmark=roadside_lot(&landmark_age);
    const Event *road_hazard=draw_events(&landmark);
    int16_t road_ahead=road_hazard ? ahead_of(road_hazard) : 0;
    art_bats(80+offset,chase || (death_timer && fail_reason!=END_RIFT),rhythm);
    _shadow_OAM_base=actor_page;
    // Poses take up to three VBlanks to stream into the hidden map.
    int16_t preview=road_ahead-((pace>>8)+1u)*2u;
    if (preview < -20 && road_ahead >= -20) preview=-20;
    // Show the exact native cel used to decide support throughout the takeoff window.
    if (rift_pending) preview=rift_contact;
    uint8_t arc_step=turning ? 1u+(uint8_t)(distance-turn_start) : 0u;
    road_draw(district,direction,turn_ahead,arc_step,road_phase,
              road_hazard,preview,landmark,landmark_age);
    // The VBlank handler consumes the clipped tiles and complete actor list together.
    if (falling) fall_pending=1;
}

// Stop at the accepted input boundary. The caller keeps its elapsed time,
// road presentation and pending simulation step on its own stack.
static uint8_t pause_run(void) {
    NR51_REG=0;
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
            NR51_REG=0xffu;
            register_record();
            ui_results(score,best,new_record,END_QUIT);
            screen=CAUGHT;
            return 0;
        }
        if (keys & J_START) {
            ui_resume();
            NR51_REG=0xffu;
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
    uint16_t opening_start=sys_time;
    cpu_fast();
    __critical { sample_controller(); }
    sound_init();
    best=load_record();
    ui_prepare_title(best);
    road_preload();
    while ((uint16_t)(sys_time-opening_start)<150u && !(pending_presses & (J_A|J_START))) {
        vsync();
    }
    ui_reveal_title();
    __critical { pending_presses=0; }
    screen=TITLE;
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
            if (screen==RUNNING) draw_run();
        } else {
            sound_tick(0,PACE_START);
            if (screen==TITLE) {
                if (pressed & (J_B|J_SELECT)) {
                    ui_guide();
                    screen=GUIDE;
                } else if (pressed & (J_START|J_A)) begin_run();
            } else if (screen==GUIDE || screen==CAUGHT) {
                if (pressed & J_B) { ui_title(best); screen=TITLE; }
                else if (pressed & (J_START|J_A)) begin_run();
            }
            last=sys_time;
        }
    }
}
