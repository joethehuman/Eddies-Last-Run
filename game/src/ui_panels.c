#pragma bank 200
#include <gb/gb.h>
#include <gb/cgb.h>
#include "ui.h"
#include "art.h"
#include "road_copy.h"
#include "ui_panels.h"
#include "menu_panel_data.h"
extern const palette_color_t panel_palette[];

void ui_guide(void) BANKED { open_panel(&panels[0]); vsync(); set_bkg_palette(0,6,panel_palette); }

// The illustrated panel borrows one map rectangle and the static bank-zero
// runner tiles. The alternate map, road tiles, object lists and HUD font stay
// resident, including any partially streamed next frame.
static uint8_t saved_map[2][20u*18u], saved_lcdc;
static palette_color_t saved_colors[32];
static const palette_color_t black[32]={0};

static void darken(void) {
    HIDE_SPRITES;
    set_bkg_palette(0,8,black);
}

static void save_and_darken_colors(void) __naked {
    // Capture and black out the BG palettes within the same VBlank.
    __asm
        ld hl,#_saved_colors
        ld c,#0x68
        ld b,#0
00001$:
        ld a,b
        ldh (c),a
        inc c
        ldh a,(c)
        ld (hl+),a
        xor a
        ldh (c),a
        dec c
        inc b
        bit 6,b
        jr z,00001$
        ret
    __endasm;
}

void ui_pause(uint32_t score) BANKED {
    char digits[8];
    uint8_t ids[8];
    road_raster_pause();
    saved_lcdc=LCDC_REG | LCDCF_BG8000;
    save_and_darken_colors();
    HIDE_SPRITES;
    LCDC_REG=(saved_lcdc & ~LCDCF_OBJON) | LCDCF_BG8000;
    SCX_REG=0;
    for (uint8_t bank=0;bank<2;++bank) {
        VBK_REG=bank;
        get_bkg_tiles(0,0,20,18,saved_map[bank]);
        set_bkg_tiles(0,0,20,18,bank ? attrs1 : map1);
    }
    VBK_REG=0;
    set_bkg_data(0,sizeof(data1)/16,data1);
    score_digits(digits,score);
    for (uint8_t i=0;i<8;++i) ids[i]=FONT_FIRST+1u+digits[i]-'0';
    set_bkg_tiles(11,8,8,1,ids);
    VBK_REG=1;
    fill_bkg_rect(11,8,8,1,S_BANK);
    VBK_REG=0;
    vsync();
    set_bkg_palette(0,6,panel_palette);
}

void ui_resume(void) BANKED {
    vsync();
    darken();
    art_restore_runner_tiles();
    for (uint8_t bank=0;bank<2;++bank) {
        VBK_REG=bank;
        set_bkg_tiles(0,0,20,18,saved_map[bank]);
    }
    VBK_REG=0;
    vsync();
    set_bkg_palette(0,8,saved_colors);
    LCDC_REG=saved_lcdc;
    road_raster_resume();
}
