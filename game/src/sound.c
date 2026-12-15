#pragma bank 4
#include <gb/gb.h>
#include "sound_clock.h"

#include "road_copy.h"
#include "score.h"
#include "route.h"

/* Each entry advances one audible gesture. Durations are VBlanks. */
typedef struct {
    uint16_t pitch;
    uint8_t duration;
    uint8_t envelope;
} FxNote;

static const FxNote jump[] = {{1379,3,0x72},{1673,4,0x62},{1860,6,0x51},{0,0,0}};
static const FxNote duck[] = {{1486,3,0x61},{1046,5,0x52},{0,0,0}};
static const FxNote turn[] = {{1452,3,0x72},{1602,3,0x72},{1750,3,0x62},{1825,7,0x52},{0,0,0}};
static const FxNote stumble[] = {{1486,4,0xb2},{1155,4,0xa2},{846,5,0x93},{547,7,0x82},{0,0,0}};
static const FxNote bats[] = {{1890,3,0x71},{1750,2,0x41},{1936,3,0x62},{0,0,0}};
static const FxNote caught[] = {{1379,5,0x82},{1297,5,0x72},{1046,6,0x72},{263,20,0x84},{0,0,0}};
static const FxNote rift[] = {{935,4,0x81},{690,8,0x72},{441,12,0x63},{200,18,0x52},{0,0,0}};
static const FxNote tape[] = {{1764,2,0x61},{1899,3,0x31},{0,0,0}};
// Keep the pickup attack at the same pitch and time. A full line
// resolves upward unless a new action needs the voice first.
static const FxNote line[] = {{1764,2,0x71},{1825,2,0x52},{1899,4,0x42},{0,0,0}};

// The same tape attack, followed by a rising D-minor figure on a raise.
static const FxNote raise[] = {{1764,2,0x92},{1825,2,0x82},{1860,2,0x72},
                               {1899,3,0x72},{1936,8,0x62},{0,0,0}};
// A short answer to the ending on the second pulse. D5, F5, A5, D6.
static const FxNote high_score[] = {{1825,6,0x72},{1860,6,0x72},{1899,6,0x72},
                                     {1936,12,0x82},{0,0,0}};
static uint8_t record_note, record_started, record_hold;
static uint8_t pickup_hold;
static const FxNote *next_fx;
static uint8_t fx_timer, fx_started;
static uint8_t accent_hold, accent_started;
static const FxNote *action_accent;
static uint8_t noise_hold;
enum MusicState { QUIET, CHASE, TITLE_MUSIC, MEMORIAL, RECORD };
static uint8_t score_active;
// The road can span two or three display refreshes. Prepare the next
// sixteenth in the foreground. Only the actual register writes run at
// the end of the sky, after the scroll register is restored. No bank
// switch, score reads or pitch calculations inside the interrupt.
static uint8_t rows[2][MUSIC_ROW];
static uint8_t step, bar, part, buffer, fraction, resume_delay;
static const uint8_t *measure;
static uint8_t source_bank, next_part;

static void prepare(uint16_t period, uint8_t pressure) {
    if (!step) {
        if (!(bar&3u) && part<next_part) {
            bar=0;
            part=next_part;
        }
        const Part *section=parts+part;
        if (bar==section->count) bar=0;
        const Bar *next=score+section->bars[bar++];
        measure=next->data;
        source_bank=next->bank;
    }
    uint8_t *dst=rows[buffer];
    copy_from_rom(source_bank,measure,dst,MUSIC_ROW);
    // A flick of closed hat fills a vacant offbeat under pursuit.
    if (pressure && (step&1u) && !(dst[0]&8u)) {
        dst[0]|=8u;
        dst[14]=57u;
        dst[15]=0x41u;
        dst[16]=0x29u;
        dst[17]=0xc0u;
    }
    measure+=MUSIC_ROW;
    buffer^=1;
    step=(step+1u)&15u;
    period+=fraction;
    fraction=(uint8_t)period;
    row_duration=period>>8;
    next_row=dst;
    row_ready=1;  // Publish last.
}

// Only load a new waveform at a silent scene boundary. In particular,
// the road never has to stop the wave DAC or touch its sample RAM.
static uint8_t soft;
static void strings(uint8_t clean) {
    if (soft!=clean) {
        const uint8_t *wave=clean ? clean_wave : string_wave;
        NR30_REG=0;
        for (uint8_t i=0;i<16u;++i) AUD3WAVE[i]=wave[i];
        soft=clean;
    }
    NR30_REG=0x80u;
}

static void start_part(uint8_t n) {
    step=bar=fraction=0;
    part=next_part=n;
    strings(n==TITLE_PART+1u);
}

uint8_t storm_light, bolt_stage, bolt_x, bolt_style;
static uint16_t weather_rng;
static uint8_t weather_byte(void) {
    // A separate generator keeps storm timing independent of the route.
    weather_rng ^= weather_rng << 7;
    weather_rng ^= weather_rng >> 9;
    weather_rng ^= weather_rng << 8;
    return (uint8_t)(weather_rng >> 8);
}
static uint8_t storm_age;
static uint8_t storm_cooldown;

static void noise(uint8_t envelope, uint8_t pitch) {
    music_block|=8u;
    noise_hold=3u;
    NR41_REG = 0u;
    NR42_REG = envelope;
    NR43_REG = pitch;
    NR44_REG = 0x80u;
}

static void pluck(uint16_t pitch, uint8_t envelope, uint8_t duty) {
    NR21_REG = duty;
    NR22_REG = envelope;
    NR23_REG = (uint8_t)pitch;
    NR24_REG = (uint8_t)(0x80u | (pitch >> 8));
}

static void bass(uint16_t pitch, uint8_t volume) {
    // First enable the wave DAC on a played note, after the dedication.
    NR30_REG = 0x80u;
    NR32_REG = volume;
    NR33_REG = (uint8_t)pitch;
    NR34_REG = (uint8_t)(0x80u | (pitch >> 8));
}

void sound_init(void) BANKED {
    uint8_t i;
    NR52_REG = 0x80u;
    NR50_REG = 0x66u;
    NR51_REG = 0xffu;
    NR30_REG = 0u;
    for (i = 0u; i < sizeof(string_wave); ++i) AUD3WAVE[i] = string_wave[i];
    sound_stop();
}

// Leave the converters biased between phrases. Turning off a DAC, or
// disconnecting a whole side of the mixer, clicks even after decay to zero.
// Give an active voice one length tick (at most 1/256 s) to fall silent.
// No retrigger and no change of envelope during playback.
static void end_action(void) {
    NR11_REG=0xbfu;
    NR14_REG=0x40u;
}

static void end_lead(void) {
    NR21_REG=0xbfu;
    NR24_REG=0x40u;
}

void sound_quiet(void) BANKED {
    __critical {
        resume_delay=music_delay;
        music_delay=0;
    }
    // A long pause must not release the last half of an old chime.
    tail_delay=0;
    fx_timer=pickup_hold=accent_hold=noise_hold=music_block=0;
    next_fx=action_accent=0;
    if (record_note>1u) record_note=0; // Never replay a half-heard flourish.
    uint8_t active=NR52_REG;
    if (active&1u) end_action();
    if (active&2u) end_lead();
    NR32_REG=0u;
    if (active&8u) {
        NR41_REG=0x3fu;
        NR44_REG=0x40u;
    }
}

void sound_stop(void) BANKED {
    music_delay=0;
    row_ready=0;
    storm_age = storm_light = bolt_stage = 0u;
    storm_cooldown = 0u;
    score_active = QUIET;
    record_note=0;
    sound_quiet();
}

void sound_start(void) BANKED {
    sound_stop();

    weather_rng ^= sys_time ^ ((uint16_t)DIV_REG << 8);
    if (!weather_rng) weather_rng = 0xb31du;
    storm_cooldown = 14u + (weather_byte() & 15u);
    score_active = CHASE;
    start_part(0);
    prepare(1594u,0);
    music_delay=1;
}

void sound_fx(uint8_t effect) BANKED {
    switch (effect) {
        case SFX_RECORD:
            record_note=1u;
            record_hold=0;
            return;
        case SFX_LANE:
            if (noise_hold) return;
            noise(0x41u, 0x47u);
            noise_hold = 3u;
            return;
        case SFX_JUMP:
        case SFX_DUCK:
            // Preserve the pickup cue even if the player jumps on it.
            // The action borrows pulse 2 until the gesture resolves.
            if (pickup_hold) {
                action_accent=effect==SFX_JUMP ? jump : duck;
                accent_hold=0u;
                return;
            }
            next_fx=effect==SFX_JUMP ? jump : duck;
            break;
        case SFX_TURN: next_fx = turn; break;
        case SFX_STUMBLE:
            pickup_hold=0;
            action_accent = 0;
            if (accent_hold) end_lead();
            accent_hold = 0u;
            noise(0xb3u, 0x54u);
            noise_hold = 18u;
            next_fx = stumble;
            break;
        case SFX_BATS:
            noise(0x72u, 0x29u);
            noise_hold = 9u;
            next_fx = bats;
            break;
        case SFX_CAUGHT:
            sound_stop();
            noise(0xa2u, 0x47u);
            bass(1155u,0x40u);
            pluck(1452u,0x63u,0x40u);
            next_fx = caught;
            break;
        case SFX_TAPE:
        case SFX_LINE:
        case SFX_RAISE:
            if (next_fx == stumble) return;
            if (next_fx == jump || next_fx == duck || next_fx == turn) {
                action_accent = next_fx;
                accent_hold = 0u;
            }
            if (effect==SFX_RAISE) {
                pickup_hold=12u;
                next_fx=raise;
            } else {
                pickup_hold=effect==SFX_LINE ? 6u : 4u;
                next_fx=effect==SFX_LINE ? line : tape;
            }
            break;
        case SFX_RIFT:
            sound_stop();
            noise(0x93u,0x5du);
            bass(1046u,0x40u);
            pluck(1379u,0x53u,0x40u);
            next_fx = rift;
            break;
        default: return;
    }
    fx_timer = 0u;
}

// Wait for the pickup/action that crossed the record. Once underway,
// pulse 1 remains available for gameplay. An overlapping jump or duck
// has first claim on pulse 2 and can delay the next note.
static void play_record(void) {
    if (action_accent || (record_note==1u && next_fx)) return;
    uint8_t now=(uint8_t)sys_time;
    if ((uint8_t)(now-record_started)<record_hold) return;
    const FxNote *note=&high_score[record_note-1u];
    if (!note->duration) {
        end_lead();
        record_note=0u;
        return;
    }
    music_block|=2u;
    pluck(note->pitch,note->envelope,0x40u);
    record_started=now;
    record_hold=note->duration;
    ++record_note;
}

// Several simulation ticks can be served in one refresh. Hold each
// note for its actual LCD time, even when a road upload ran long.
static void play_fx(void) {
    uint8_t now=(uint8_t)sys_time;
    if (action_accent && (uint8_t)(now-accent_started)>=accent_hold) {
        accent_hold=action_accent->duration;
        if (accent_hold) {
            music_block|=2u;
            pluck(action_accent->pitch,action_accent->envelope,0x80u);
            accent_started=now;
            ++action_accent;
        } else {
            end_lead();
            action_accent=0;
        }
    }
    if (!next_fx || (uint8_t)(now-fx_started)<fx_timer) return;
    fx_timer=next_fx->duration;
    if (!fx_timer) {
        end_action();
        next_fx=0;
        return;
    }
    music_block|=1u;
    NR10_REG=0u;
    NR11_REG=0x80u;
    NR12_REG=next_fx->envelope;
    NR13_REG=(uint8_t)next_fx->pitch;
    NR14_REG=(uint8_t)(0x80u | (next_fx->pitch >> 8));
    fx_started=now;
    ++next_fx;
}

// Weather advances in VBlanks. A leader grows into a fork, the sky blooms,
// and some strikes leave a single dimmer return stroke in the same channel.
static void weather_tick(void) {
    if (!storm_age) {
        if (--storm_cooldown) return;
        bolt_x = 17u + (weather_byte() >> 1);
        bolt_style = weather_byte();
        storm_cooldown = 38u + (weather_byte() >> 1);
        if (bolt_style&64u) storm_cooldown+=28u;
        storm_age = 35u;
    }
    --storm_age;
    uint8_t near = bolt_style & 2u;
    switch (storm_age) {
        case 34u: bolt_stage = BOLT_LEADER; storm_light = 1u; break;
        case 31u: bolt_stage = BOLT_FULL; storm_light = near ? 4u : 3u; break;
        case 27u:
            // A close crack follows the lit frame. Leave the action
            // attacks in front, especially the low note of a turn.
            if (near && !noise_hold)
                noise(next_fx ? 0x72u : 0xa2u,bolt_style&8u ? 0x54u : 0x55u);
            break;
        case 24u:
            bolt_stage = BOLT_FADE;
            storm_light = 2u;
            if (!near && !noise_hold) noise(next_fx ? 0x52u : 0x72u,0x65u);
            break;
        case 21u: bolt_stage = BOLT_OFF; break;
        case 19u:
            if (!noise_hold) {
                uint8_t gain=near ? 0x84u : 0x63u;
                if (next_fx) gain-=0x20u;
                noise(gain,bolt_style&128u ? 0x74u : 0x73u);
            }
            break;
        case 15u:
            if ((bolt_style&20u)==4u) {
                bolt_stage = BOLT_FULL;
                storm_light = 3u;
            }
            break;
        case 11u: if (bolt_stage) bolt_stage = BOLT_FADE; storm_light = 1u; break;
        case 8u:
            bolt_stage = BOLT_OFF;
            if (near && !noise_hold && !next_fx) noise(0x53u,0x83u);
            break;
        case 0u: storm_light = 0u; break;
    }
}

// Wait through the last authored sixteenth, then leave the memorial quiet.
static void play_coda(void) {
    if (!row_ready) {
        if (!step && bar==parts[part].count) {
            if (music_delay==1u) {
                sound_stop();
                return;
            }
        } else prepare(score_active==RECORD ? 8u*256u : 10u*256u,0);
    }
    sound_clock();
}

void sound_results(uint8_t record) BANKED {
    sound_stop();
    score_active=record ? RECORD : MEMORIAL;
    start_part(record ? TITLE_PART+2 : TITLE_PART+1);
    music_delay=1;
}

void sound_tick(uint8_t pressure, uint16_t pace) BANKED {
    if (score_active>=MEMORIAL) {
        play_coda();
        return;
    }

    if (pickup_hold) --pickup_hold;
    play_fx();
    if (noise_hold) --noise_hold;
    if (score_active!=CHASE) return;
    if (record_note) play_record();
    weather_tick();
    music_block=(next_fx ? 1u : 0u) | (action_accent || record_note>1u ? 2u : 0u) | (noise_hold ? 8u : 0u);
    // A change of gear never truncates a phrase or resets the clock.
    if (!row_ready) {
        next_part=pace>=EXPERT_PACE ? 3u : pace>=PACE_START+21u*PACE_STEP ? 2u :
                  pace>=PACE_START+9u*PACE_STEP ? 1u : 0u;
        prepare(1760u-(pace>>1)-(pace>>4),pressure);
    }
    if (resume_delay) {
        music_delay=resume_delay;
        resume_delay=0;
    }
}

uint8_t sound_title_tick(void) BANKED {
    if (score_active!=TITLE_MUSIC) {
        score_active=TITLE_MUSIC;
        start_part(TITLE_PART);
        music_delay=1;
    }
    if (!row_ready) prepare(6u*256u,0);
    uint8_t pick=music_delay==1u && (*next_row&128u);
    sound_clock();
    return pick;
}

// Start a new cue at each cut. No catch-up or queued attacks survive a skip.
void sound_story(uint8_t shot, uint16_t t) BANKED {
    static const Cue *cue;
    if (!t) {
        cue=film[shot];
        if (!shot) strings(1);
    }
    if (t==cue->at) {
        sound_strike(cue->notes);
        ++cue;
    }
}
