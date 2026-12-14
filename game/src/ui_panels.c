#pragma bank 200
#include <gb/gb.h>
#include <gb/cgb.h>
#include "ui.h"
#include "art.h"
#include "road_copy.h"
#include "ui_panels.h"
#include "menu_panel_data.h"
#include "sound.h"
#include "font_data.h"

// Keep the HUD patterns with the panel art. Only the glyph lookup is
// needed in the fixed bank while the game is in motion.
void ui_font(void) BANKED {
    VBK_REG = 1;
    ui_upload_tiles(FONT_FIRST,sizeof(font_tiles)/16u,font_tiles);
    VBK_REG = 0;
}

void ui_guide(void) BANKED {
    sound_stop();
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    panel_tiles(&guide_panel);
    panel_rows(0,18,guide_map,guide_attrs,(uint8_t *)0x9800u);
    vsync();
    set_bkg_palette(0,8,guide_colors);
}

// The illustrated panel borrows one map rectangle and the resident
// actor tiles. The alternate map, road tiles, object lists and HUD font stay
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

void ui_pause(uint32_t score, uint8_t rate) BANKED {
    road_raster_pause();
    saved_lcdc=LCDC_REG | LCDCF_BG8000;
    save_and_darken_colors();
    HIDE_SPRITES;
    LCDC_REG=(saved_lcdc & ~LCDCF_OBJON) | LCDCF_BG8000;
    SCX_REG=0;
    for (uint8_t bank=0;bank<2;++bank) {
        VBK_REG=bank;
        get_bkg_tiles(0,0,20,18,saved_map[bank]);
        set_bkg_tiles(0,0,20,18,bank ? pause_attrs : pause_map);
    }
    VBK_REG=0;
    // Borrow only actor patterns. Leave the HUD and both road pages
    // intact, including any transfer interrupted by Start.
    uint8_t *map=(saved_lcdc & LCDCF_BG9C00) ? (uint8_t *)0x9c00u : (uint8_t *)0x9800u;
    set_bkg_data(0,128,pause_tiles);
    VBK_REG=1;
    set_bkg_data(0,pause_panel.count-128u,pause_tiles+2048u);
    uint8_t attr=7u, digit=rate+1u;
    set_tiles(15,13,1,1,map,&attr);
    VBK_REG=0;
    set_tiles(15,13,1,1,map,&digit);
    panel_number(1,13,score,map);
    vsync();
    set_bkg_palette(0,8,pause_colors);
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
