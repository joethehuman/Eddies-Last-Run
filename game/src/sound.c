#pragma bank 4
#include <gb/gb.h>
#include "sound.h"

/* Original four-bar chase cue. CH3 carries the low repeating pedal, CH2
 * answers in short, widely spaced notes. CH1 stays free for Eddie's actions.
 * The noise channel puts the close wings in the gaps between percussion. */
static const uint8_t bass_wave[16] = {
    0x89, 0xbd, 0xec, 0xba, 0x98, 0x76, 0x55, 0x67,
    0x88, 0x76, 0x54, 0x20, 0x13, 0x45, 0x66, 0x77
};

/* Register pitches correspond to D2, F2, C2, Bb1 on the wave channel. */
static const uint16_t pedal[4] = {1155u, 1297u, 1046u, 923u};
static const uint16_t answers[4][6] = {
    {1602u, 0u,  1452u, 1627u, 0u,    1673u},
    {1602u, 0u,  1486u, 1673u, 1602u, 0u   },
    {1547u, 0u,  1379u, 1602u, 0u,    1627u},
    {1486u, 0u,  1452u, 1602u, 1627u, 1452u}
};

/* Each entry advances one audible gesture. Durations are VBlanks. */
typedef struct {
    uint16_t pitch;
    uint8_t duration;
    uint8_t envelope;
} FxNote;

static const FxNote jump[] = {{1379,3,0x62},{1673,4,0x52},{1881,6,0x41},{0,0,0}};
static const FxNote duck[] = {{1297,3,0x51},{856,5,0x42},{0,0,0}};
static const FxNote turn[] = {{1155,4,0x62},{1452,4,0x62},{1602,8,0x62},{0,0,0}};
static const FxNote stumble[] = {{711,5,0x92},{547,4,0x82},{263,8,0x71},{0,0,0}};
static const FxNote bats[] = {{1890,3,0x71},{1750,2,0x41},{1936,3,0x62},{0,0,0}};
static const FxNote caught[] = {{1379,5,0x82},{1297,5,0x72},{1046,6,0x72},{263,20,0x84},{0,0,0}};
static const FxNote rift[] = {{935,4,0x81},{690,8,0x72},{441,12,0x63},{200,18,0x52},{0,0,0}};
static const FxNote tape[] = {{1764,2,0x61},{1920,4,0x42},{0,0,0}};
// Keep the pickup attack at the same pitch and time. A full line
// resolves upward unless a new action needs the voice first.
static const FxNote line[] = {{1764,2,0x82},{1858,2,0x62},{1936,7,0x52},{0,0,0}};

// The same tape attack, followed by a rising D-major figure on a raise.
static const FxNote raise[] = {{1764,2,0x92},{1825,2,0x82},{1871,2,0x72},
                               {1899,3,0x72},{1936,8,0x62},{0,0,0}};
static uint8_t raise_hold;
static const FxNote *next_fx;
static uint8_t fx_timer;
static uint8_t accent_hold;
static const FxNote *action_accent;
static uint8_t noise_hold;
static uint8_t score_active;
static uint16_t beat_phase;
static uint8_t step;
static uint8_t bar;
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
    NR41_REG = 0u;
    NR42_REG = envelope;
    NR43_REG = pitch;
    NR44_REG = 0x80u;
}

static void lead(uint16_t pitch) {
    if (!pitch || accent_hold) return;
    NR21_REG = 0x40u;
    NR22_REG = 0x52u;
    NR23_REG = (uint8_t)pitch;
    NR24_REG = (uint8_t)(0x80u | (pitch >> 8));
}

static void bass(uint16_t pitch) {
    NR32_REG = 0x20u;
    NR33_REG = (uint8_t)pitch;
    NR34_REG = (uint8_t)(0x80u | (pitch >> 8));
}

void sound_init(void) BANKED {
    uint8_t i;
    NR52_REG = 0x80u;
    NR50_REG = 0x66u;
    NR51_REG = 0xffu;
    NR30_REG = 0u;
    for (i = 0u; i < sizeof(bass_wave); ++i) AUD3WAVE[i] = bass_wave[i];
    NR30_REG = 0x80u;
    sound_stop();
}

void sound_stop(void) BANKED {
    storm_age = storm_light = bolt_stage = 0u;
    storm_cooldown = 0u;
    score_active = raise_hold = 0u;
    next_fx = action_accent = 0;
    accent_hold = 0u;
    noise_hold = 0u;
    NR12_REG = 0u;
    NR22_REG = 0u;
    NR32_REG = 0u;
    NR42_REG = 0u;
}

void sound_start(void) BANKED {
    sound_stop();
    beat_phase = step = bar = 0u;
    weather_rng ^= sys_time ^ ((uint16_t)DIV_REG << 8);
    if (!weather_rng) weather_rng = 0xb31du;
    storm_cooldown = 14u + (weather_byte() & 15u);
    score_active = 1u;
}

void sound_fx(uint8_t effect) BANKED {
    switch (effect) {
        case SFX_LANE:
            if (noise_hold) return;
            noise(0x41u, 0x47u);
            noise_hold = 3u;
            return;
        case SFX_JUMP:
        case SFX_DUCK:
            // Let the raise resolve even when A follows the third sound.
            // The action attack replaces a backing note on CH2.
            if (raise_hold) {
                action_accent=effect==SFX_JUMP ? jump : duck;
                return;
            }
            next_fx=effect==SFX_JUMP ? jump : duck;
            break;
        case SFX_TURN: next_fx = turn; break;
        case SFX_STUMBLE:
            raise_hold=0;
            action_accent = 0;
            if (accent_hold) NR22_REG = 0u;
            accent_hold = 0u;
            noise(0xa2u, 0x54u);
            noise_hold = 14u;
            next_fx = stumble;
            break;
        case SFX_BATS:
            noise(0x72u, 0x29u);
            noise_hold = 9u;
            next_fx = bats;
            break;
        case SFX_CAUGHT:
            sound_stop();
            noise(0xa3u, 0x4du);
            next_fx = caught;
            break;
        case SFX_TAPE:
        case SFX_LINE:
        case SFX_RAISE:
            if (next_fx == stumble) return;
            if (next_fx == jump || next_fx == duck || next_fx == turn)
                action_accent = next_fx;
            if (effect==SFX_RAISE) {
                raise_hold=12u;
                next_fx=raise;
            } else next_fx = effect==SFX_LINE ? line : tape;
            break;
        case SFX_RIFT:
            sound_stop();
            noise(0x91u,0x6du);
            next_fx = rift;
            break;
        default: return;
    }
    fx_timer = 0u;
}

static void play_fx(void) {
    if (!next_fx) return;
    if (fx_timer) {
        --fx_timer;
        return;
    }
    if (!next_fx->duration) {
        NR12_REG = 0u;
        next_fx = 0;
        return;
    }
    NR10_REG = 0u;
    NR11_REG = 0x80u;
    NR12_REG = next_fx->envelope;
    NR13_REG = (uint8_t)next_fx->pitch;
    NR14_REG = (uint8_t)(0x80u | (next_fx->pitch >> 8));
    fx_timer = next_fx->duration - 1u;
    ++next_fx;
}

// Weather advances in VBlanks. A leader grows into a fork, the sky blooms,
 // and some strikes leave a single dimmer return stroke in the same channel.
static void weather_tick(void) {
    if (!storm_age) {
        if (--storm_cooldown) return;
        bolt_x = 17u + (weather_byte() >> 1);
        bolt_style = weather_byte();
        storm_cooldown = 37u + (weather_byte() >> 1);
        storm_age = 35u;
    }
    --storm_age;
    uint8_t near = bolt_style & 2u;
    switch (storm_age) {
        case 34u: bolt_stage = BOLT_LEADER; storm_light = 1u; break;
        case 31u: bolt_stage = BOLT_FULL; storm_light = near ? 4u : 3u; break;
        case 27u:
            if (!noise_hold) noise(near ? 0xb2u : 0x82u, 0x55u);
            break;
        case 24u: bolt_stage = BOLT_FADE; storm_light = 2u; break;
        case 21u: bolt_stage = BOLT_OFF; break;
        case 19u:
            if (!noise_hold) noise(near ? 0x94u : 0x73u, 0x74u);
            break;
        case 15u:
            if (bolt_style & 4u) {
                bolt_stage = BOLT_FULL;
                storm_light = 3u;
            }
            break;
        case 11u: if (bolt_stage) bolt_stage = BOLT_FADE; storm_light = 1u; break;
        case 8u:
            bolt_stage = BOLT_OFF;
            if (near && !noise_hold) noise(0x63u, 0x83u);
            break;
        case 0u: storm_light = 0u; break;
    }
}

void sound_tick(uint8_t pressure, uint16_t pace) BANKED {
    if (raise_hold) --raise_hold;
    if (accent_hold && !--accent_hold) NR22_REG = 0u;
    if (action_accent) {
        NR21_REG = 0x80u;
        NR22_REG = action_accent->envelope;
        NR23_REG = (uint8_t)action_accent->pitch;
        NR24_REG = (uint8_t)(0x80u | (action_accent->pitch >> 8));
        accent_hold = action_accent->duration;
        action_accent = 0;
    }
    play_fx();
    if (noise_hold) --noise_hold;
    if (!score_active) return;
    weather_tick();
    // A music step spans twelve opening strides. Its phase follows the
    // pace continuously, including fractional frames at faster speeds.
    if (beat_phase < pace) {
        if ((step & 3u) != 1u) bass(pedal[bar]);
        switch (step) {
            case 2u:  lead(answers[bar][0]); break;
            case 4u:  lead(answers[bar][1]); break;
            case 7u:  lead(answers[bar][2]); break;
            case 10u: lead(answers[bar][3]); break;
            case 13u: lead(answers[bar][4]); break;
            case 15u: lead(answers[bar][5]); break;
        }
        if (!noise_hold && !storm_age) {
            if ((step & 7u) == 4u) noise(0x63u, 0x42u);
            else if ((step & 3u) == 0u) noise(0x62u, 0x61u);
            else if (step & 1u) noise(0x31u, 0x22u);
        }
    } else if (beat_phase >= 7u * 256u && beat_phase - pace < 7u * 256u) {
        NR32_REG = 0u;
        if (!noise_hold && !storm_age && pressure &&
            ((step & 3u) == 1u || (pressure > 1u && (step & 3u) == 3u))) {
            noise(pressure > 1u ? 0x62u : 0x41u, 0x39u);
        }
    }
    beat_phase += pace;
    if (beat_phase >= 12u * 256u) {
        beat_phase -= 12u * 256u;
        if (++step == 16u) {
            step = 0u;
            bar = (bar + 1u) & 3u;
        }
    }
}

void sound_title_note(uint8_t index) BANKED {
    // The fifteen picked notes end before the title settles on its final pose.
    static const uint16_t phrase[]={1046,1379,1546,1379,1297,1452,1673,1452,
                                    1348,1546,1700,1546,1379,1640,1775};
    uint16_t f=phrase[index];
    NR21_REG=(index&1u) ? 0x40 : 0x80;
    NR22_REG=(index&3u) ? 0x62 : 0x82;
    NR23_REG=(uint8_t)f;
    NR24_REG=0x80u|(f>>8);
}

// Three slow, related phrases. Leave a breath before the title downbeat.
void sound_story(uint8_t shot, uint8_t tick) BANKED {
    if (tick==4u) {
        bass(pedal[shot ? 3u : 0u]);
        lead(shot ? 1673u : 1452u);
    } else if (tick==31u) {
        lead(shot==1u ? 1602u : 1673u);
    } else if (tick==67u) {
        NR32_REG=0u;
    } else if (tick==90u) {
        bass(pedal[shot==2u ? 0u : 2u]);
        lead(shot==2u ? 1825u : 1547u);
    } else if (tick==131u) {
        lead(shot==2u ? 1750u : 1379u);
    } else if (tick==155u) {
        NR32_REG=0u;
    }
    if (shot==2u) {
        if (tick==23u) noise(0x82u,0x56u);
        if (tick==33u) noise(0x63u,0x73u);
    } else if (shot==1u && (tick==53u || tick==74u)) noise(0x32u,0x47u);
}
