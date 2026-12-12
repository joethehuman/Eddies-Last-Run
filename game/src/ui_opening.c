#pragma bank 3
#include <gb/cgb.h>
#include <string.h>
#include "ui.h"
#include "sound.h"
#include "opening_data.h"

#define SKIP (J_A | J_START)
#define HOLD 188u

// First eight slots pass in front of the painted details. The large silhouette
// never enters the busier rows of the portrait.
static void wing(uint8_t first, uint8_t x, uint8_t y, uint8_t clock, uint8_t near) {
    uint8_t phase=(clock>>3)&3u;
    if (phase==3u) phase=1u;
    uint8_t n=near ? 4u : 2u;
    uint8_t tile=FLOCK_FIRST+(near ? 12u+phase*8u : phase*4u);
    for (uint8_t i=0;i<n;++i) {
        set_sprite_tile(first,tile);
        set_sprite_prop(first,7u);
        move_sprite(first,x+8u,y+16u);
        ++first;
        tile+=2u;
        x+=8u;
    }
}

static void silhouettes(uint8_t shot, uint8_t t) {
    if (!shot) {
        wing(0,148u-(t>>2),45u+(t>>5),t,0);
        wing(2,165u-(t>>2),38u+(t>>4),t+13u,0);
    } else if (shot==1u) {
        // Pull away from the two friends, following the sound of the guitar.
        uint8_t travel=t<96u ? t>>2 : 24u+((t-96u)>>1);
        wing(0,57u-travel,42u-(t>>5),t+16u,0);
        wing(2,80u-travel,39u-(t>>5),t+4u,0);
    } else {
        wing(0,63u,19u+(t>>5),t,1);
        wing(4,34u+(t>>4),23u+(t>>5),t+15u,0);
        wing(6,113u-(t>>4),25u+(t>>6),t+8u,0);
    }
}

static void still(const uint8_t *art, uint8_t bytes) {
    DISABLE_OAM_DMA;
    memset(shadow_OAM,0,160);
    memcpy(shadow_OAM+8,art,bytes);
    ENABLE_OAM_DMA;
}

static void light(const palette_color_t *palette) {
    set_bkg_palette(0,8,palette);
    set_sprite_palette(0,8,palette+32);
}

// The pick, title and opening have separate patterns. The opening borrows
// signed backgrounds above $9000 and map $9c00. The base title is always
// waiting on $9800, including during the cuts between shots.
void ui_opening(uint16_t start, volatile uint8_t *presses) BANKED {
    if (*presses & SKIP) return;
    load_before(presses);
    while ((uint16_t)(sys_time-start)<150u && !(*presses & SKIP)) vsync();
    if (*presses & SKIP) return;

    for (uint8_t shot=0;shot<3;++shot) {
        const palette_color_t *inks;
        if (!shot) {
            still(before_pieces,sizeof(before_pieces));
            inks=before_light;
        } else if (shot==1u) {
            load_friends(presses);
            still(friends_pieces,sizeof(friends_pieces));
            inks=friends_light;
        } else {
            load_challenge(presses);
            still(challenge_pieces,sizeof(challenge_pieces));
            inks=challenge_light;
        }
        uint8_t prev=255u;
        for (uint8_t t=0;t<HOLD;++t) {
            if (*presses & SKIP) return;
            vsync();
            if (*presses & SKIP) return;
            if (!t && !shot) {
                LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG9C00|LCDCF_OBJ16|LCDCF_OBJON;
            }
            uint8_t shade=t<8u ? t>>1 : t>=HOLD-8u ? (HOLD-1u-t)>>1 : 4u;
            if (shot==2u && (t==14u || t==15u || (t>=20u && t<24u))) shade=5u;
            if (shade!=prev) {
                light(inks+(uint16_t)shade*64u);
                prev=shade;
            }
            if (!t && !shot) {
                // The pick has left OAM. Reuse its pattern range for wings.
                ui_upload_tiles(FLOCK_FIRST,sizeof(flock_tiles)/16u,flock_tiles);
            }
            silhouettes(shot,t);
            sound_story(shot,t);
        }
    }
}
