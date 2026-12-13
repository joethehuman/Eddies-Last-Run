#pragma bank 4
#include <gb/gb.h>
#include "sound.h"

/* Original music. The guitar on pulse 2 answers the bass on wave 3.
 * Pulse 1 belongs to Eddie. The noise voice gives way to the wings,
 * the weather and impacts. All four voices work in mono. */
static const uint8_t bass_wave[16] = {
    0x89, 0xbd, 0xec, 0xba, 0x98, 0x76, 0x55, 0x67,
    0x88, 0x76, 0x54, 0x20, 0x13, 0x45, 0x66, 0x77
};

// Pulse periods. The same register on the wave channel sounds an octave lower.
enum Pitch {
    N_A2=856, N_Bb2=923, N_C3=1046, N_D3=1155, N_E3=1253, N_F3=1297,
    N_G3=1379, N_A3=1452, N_Bb3=1486, N_C4=1547, N_Cs4=1575, N_D4=1602,
    N_Eb4=1627, N_E4=1650, N_F4=1673, N_G4=1714, N_A4=1750, N_C5=1798, N_D5=1825
};

// Keep the first four roots of the chase. The second answer turns home
// over A. In the next eight bars the rhythm opens up around the same riff.
typedef struct {
    uint16_t root, fifth, notes[6];
} Measure;

static const Measure music[8] = {
    {N_D3,  N_A3,  {N_D4, 0,    N_A3,  N_Eb4, 0,     N_F4}},
    {N_F3,  N_C4,  {N_D4, 0,    N_Bb3, N_F4,  N_D4,  0}},
    {N_C3,  N_G3,  {N_C4, 0,    N_G3,  N_D4,  0,     N_E4}},
    {N_Bb2, N_F3,  {N_Bb3,N_A3, N_D4,  N_F4,  N_D4,  0}},
    {N_D3,  N_A3,  {N_D4, 0,    N_A3,  N_F4,  0,     N_G4}},
    {N_Bb2, N_F3,  {N_A4, N_F4, 0,     N_D4,  N_C4,  0}},
    {N_G3,  N_D4,  {N_Bb3,0,    N_D4,  N_G4,  0,     N_E4}},
    {N_A2,  N_E3,  {N_A3, 0,    N_E4,  N_Cs4, 0,     0}}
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
static uint8_t pickup_hold;
static const FxNote *next_fx;
static uint8_t fx_timer, fx_started;
static uint8_t accent_hold, accent_started;
static const FxNote *action_accent;
static uint8_t noise_hold;
enum MusicState { QUIET, CHASE, MEMORIAL, RECORD };
static uint8_t score_active, coda_age;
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
    for (i = 0u; i < sizeof(bass_wave); ++i) AUD3WAVE[i] = bass_wave[i];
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
    storm_age = storm_light = bolt_stage = 0u;
    storm_cooldown = 0u;
    score_active = QUIET;
    fx_timer = pickup_hold = 0u;
    next_fx = action_accent = 0;
    accent_hold = 0u;
    noise_hold = 0u;
    sound_quiet();
}

void sound_start(void) BANKED {
    sound_stop();
    beat_phase = step = bar = 0u;
    weather_rng ^= sys_time ^ ((uint16_t)DIV_REG << 8);
    if (!weather_rng) weather_rng = 0xb31du;
    storm_cooldown = 14u + (weather_byte() & 15u);
    score_active = CHASE;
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
            noise(0x91u,0x6du);
            next_fx = rift;
            break;
        default: return;
    }
    fx_timer = 0u;
}

// Several simulation ticks can be served in one refresh. Hold each
// note for its actual LCD time, even when a road upload ran long.
static void play_fx(void) {
    uint8_t now=(uint8_t)sys_time;
    if (action_accent && (uint8_t)(now-accent_started)>=accent_hold) {
        accent_hold=action_accent->duration;
        if (accent_hold) {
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

static void chase_step(uint8_t pressure) {
    const Measure *m=music+(bar&7u);
    uint8_t answer=bar&8u;
    // A low pedal on the downbeats, with syncopated fifths in the gaps.
    // The second pass leaves more space between downbeats.
    if (!(step&3u)) {
        bass(m->root,0x20u);
    } else if (step==6u || (step==14u && (bar&7u)!=7u)) {
        bass(m->fifth,0x40u);
    } else if (!answer && (step==2u || step==10u)) {
        bass(m->root,0x40u);
    }
    if (!action_accent) {
        uint16_t note=0;
        switch (step) {
            case  2u: note=m->notes[0]; break;
            case  4u: if (!answer) note=m->notes[1]; break;
            case  7u: note=m->notes[2]; break;
            case 10u: note=m->notes[3]; break;
            case 13u: note=m->notes[4]; break;
            case 15u: if (!answer) note=m->notes[5]; break;
        }
        if (note) pluck(note,next_fx ? 0x32u : 0x42u,answer ? 0x80u : 0x40u);
    }
    if (noise_hold || storm_age) return;
    if (pressure && (step&3u)==3u) noise(0x52u,0x39u);
    else if ((step&7u)==4u) noise(0x52u,0x42u);
    else if ((step&7u)==0u) noise(0x52u,0x61u);
    else if ((step&7u)==6u && !answer) noise(0x21u,0x23u);
}

static void play_coda(void) {
    uint8_t record=score_active==RECORD;
    switch (coda_age++) {
        case  0u: bass(N_D3,0x40u); pluck(N_D4,0x54u,0x80u); break;
        case 14u: pluck(record ? N_F4 : N_A3,0x43u,0x40u); break;
        case 21u: NR32_REG=0x60u; break;
        case 28u: pluck(record ? N_A4 : N_D3,0x55u,0x80u); break;
        case 35u: NR32_REG=0u; break;
        case 43u: if (record) pluck(N_D5,0x45u,0x40u); break;
        case 67u: score_active=QUIET; break;
    }
}

void sound_results(uint8_t record) BANKED {
    sound_stop();
    score_active=record ? RECORD : MEMORIAL;
    coda_age=0u;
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
    weather_tick();
    // Rise from 86 to 136 BPM across all 35 tiers. The melody keeps
    // breathing room at full road speed, with no tempo discontinuities.
    uint16_t tempo=222u+(pace>>2);
    if (beat_phase<tempo) chase_step(pressure);
    if (!(step&1u) && beat_phase>=9u*256u && beat_phase-tempo<9u*256u)
        NR32_REG=0u;
    beat_phase+=tempo;
    if (beat_phase>=12u*256u) {
        beat_phase-=12u*256u;
        if (++step==16u) {
            step=0u;
            bar=(bar+1u)&15u;
        }
    }
}

void sound_title_tick(uint8_t t) BANKED {
    // Fifteen downstrokes. The last D rings into a distant roll.
    static const uint16_t riff[]={
        N_D3,N_A3,N_D4,N_F4, N_Bb2,N_F3,N_Bb3,N_D4,
        N_C3,N_G3,N_C4,N_E4, N_A3,N_Cs4,N_D4
    };
    if (t<120u && !(t&7u)) {
        uint8_t i=t>>3;
        uint8_t env=i==14u ? 0x86u : (i&3u) ? 0x62u : 0x83u;
        pluck(riff[i],env,(i&1u) ? 0x40u : 0x80u);
        if (!(i&3u)) bass(riff[i],0x40u);
        if (i==14u) bass(N_D3,0x20u);
    }
    if (t==14u || t==46u || t==78u || t==105u || t==143u) NR32_REG=0x60u;
    if (t==24u || t==56u || t==88u || t==160u) NR32_REG=0u;
    if (t==124u) {
        NR32_REG=0x40u;
        noise(0x53u,0x65u);
    } else if (t==136u) noise(0x34u,0x74u);
}

// The call and answer give way to two exposed notes and a rest.
// The last phrase climbs back into the first D of the chase.
void sound_story(uint8_t shot, uint16_t t) BANKED {
    static const uint16_t melody[4][4]={
        {N_D4,N_A3,N_C4,N_G3},
        {N_D4,N_F4,N_E4,N_C4},
        {N_A3,N_D4,0,0},
        {N_F4,N_A4,N_D5,N_A4}
    };
    const uint16_t *notes=melody[shot];
    if (t==4u) {
        if (shot!=2u) bass(shot==1u ? N_Bb2 : N_D3,0x40u);
        pluck(notes[0],shot==2u ? 0x57u : 0x56u,0x80u);
    } else if (t==(shot==2u ? 58u : 40u)) {
        pluck(notes[1],shot==2u ? 0x57u : 0x45u,0x40u);
    }
    if (shot==2u) return;
    if (t==116u) {
        bass(shot==3u ? N_D3 : N_C3,0x40u);
        pluck(notes[2],shot==3u ? 0x66u : 0x56u,0x80u);
    } else if (t==168u) {
        pluck(notes[3],0x46u,0x40u);
    }
    if (t==25u || t==137u) NR32_REG=0x60u;
    if (t==56u || t==161u) NR32_REG=0u;
    if (shot==3u) {
        if (t==26u) noise(0x72u,0x56u);
        if (t==36u) noise(0x53u,0x73u);
        // Thunder trails the final flash by six frames. Keep the last
        // two notes anchored to the cut into the chase.
        if (t==228u) {
            noise(0x53u,0x65u);
            pluck(N_A3,0x74u,0x80u);
        }
        if (t==248u) pluck(N_Cs4,0x54u,0x40u);
    } else if (shot==1u && (t==68u || t==95u)) noise(0x32u,0x47u);
}
