#pragma bank 3
#include <gb/cgb.h>
#include <string.h>
#include "ui.h"
#include "sound.h"
#include "opening_data.h"

#define SKIP (J_A | J_START)
// Each shot owns its fades. The road carries on past frame 255.
static const uint16_t holds[]={237u,222u,200u,272u};

// First eight slots pass in front of the painted details. The large silhouette
// never enters the busier rows of the portrait.
static void wing(uint8_t first, uint8_t x, uint8_t y, uint16_t clock, uint8_t near) {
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

static void silhouettes(uint8_t shot, uint16_t t) {
    if (shot==1u) {
        wing(0,99u+(t>>3),28u+(t>>5),t,0);
        wing(2,130u+(t>>4),24u+(t>>5),t+13u,0);
    } else if (shot==3u) {
        wing(0,64u,23u+(t>>5),t,1);
        wing(4,43u-(t>>4),23u+(t>>5),t+15u,0);
        wing(6,101u+(t>>4),20u+(t>>5),t+8u,0);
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

// The same entry point follows the title or guide. Cut to black before
// reusing the alternate title map, including when the strum is visible.
void ui_opening(volatile uint8_t *presses) BANKED {
    sound_stop();
    screen_off();
    if (*presses & SKIP) return;

    for (uint8_t shot=0;shot<sizeof(holds)/sizeof(holds[0]);++shot) {
        const palette_color_t *inks;
        if (!shot) {
            load_gate(presses);
            still(gate_pieces,sizeof(gate_pieces));
            inks=gate_light;
            if (*presses & SKIP) return;
            ui_upload_tiles(FLOCK_FIRST,sizeof(flock_tiles)/16u,flock_tiles);
        } else if (shot==1u) {
            load_answer(presses);
            still(answer_pieces,sizeof(answer_pieces));
            inks=answer_light;
        } else if (shot==2u) {
            load_hush(presses);
            still(hush_pieces,sizeof(hush_pieces));
            inks=hush_light;
        } else {
            load_choice(presses);
            still(choice_pieces,sizeof(choice_pieces));
            inks=choice_light;
        }
        uint8_t prev=255u;
        uint16_t duration=holds[shot];
        // Let the quiet after "Buying time" hold for another third of a second.
        uint16_t end=shot==2u ? duration-20u : duration;
        for (uint16_t t=0;t<duration;++t) {
            if (*presses & SKIP) return;
            vsync();
            if (*presses & SKIP) return;
            if (!t && !shot) {
                LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG8000|LCDCF_BG9C00|LCDCF_OBJ16|LCDCF_OBJON;
            }
            uint8_t shade=4u;
            if (t<8u) shade=t>>1;
            else if (t>=end) shade=0u;
            else if (end-t<=8u) shade=(end-1u-t)>>1;
            if (shot==3u && ((t>=15u && t<17u) || (t>=22u && t<26u) ||
                             (t>=222u && t<225u))) shade=5u;
            if (shade!=prev) {
                light(inks+(uint16_t)shade*64u);
                prev=shade;
            }
            silhouettes(shot,t);
            sound_story(shot,t);
        }
    }
}
