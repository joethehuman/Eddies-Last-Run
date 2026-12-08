#pragma bank 255
#include <gb/cgb.h>
#include "ui.h"
#include "title_data.h"

#if TITLE_BANK0_TILES > DEDICATION_FIRST_TILE
#error "Title staging would overwrite the visible dedication tiles"
#endif

// Called after VBlank while the title bank is mapped. The GBC already runs
// at double speed. Prepare each packet during drawing, then change the map
// and upload two palettes in HBlank and the following OAM search period.
static void draw_title_lines(void) __naked {
    __asm
        ld hl,#_title_raster
        ld b,#TITLE_RASTER_LINES
        ld c,#0x69              ; BG palette data port
001$:
        ldh a,(_LY_REG)
        cp #28                  ; first packet takes effect on line 29
        jr nz,001$
002$:
        ld a,(hl+)
        ld d,a                  ; vertical scroll for the next line
        ld a,(hl+)
        ld e,a                  ; LCD control including the map select bit
        ld a,(hl+)
        ldh (_BCPS_REG),a
003$:
        ldh a,(_STAT_REG)
        and #3
        cp #3
        jr nz,003$
004$:
        ldh a,(_STAT_REG)
        and #2
        jr nz,004$
        ld a,d
        ldh (_SCY_REG),a
        ld a,e
        ldh (_LCDC_REG),a
        .rept 16
            ld a,(hl+)
            ldh (c),a
        .endm
        dec b
        jr nz,002$
        ret
    __endasm;
}

void ui_title_frame(void) BANKED {
    draw_title_lines();
}

static void load_title_map(const uint8_t *rows) {
#if TITLE_MAP_ROWS > 32
    set_tiles(0,0,20,32,(uint8_t *)0x9800u,rows);
    set_tiles(0,0,20,TITLE_MAP_ROWS-32u,(uint8_t *)0x9c00u,rows+32u*20u);
#else
    set_tiles(0,0,20,TITLE_MAP_ROWS,(uint8_t *)0x9800u,rows);
#endif
}

void ui_prepare_title(uint32_t best) BANKED {
    char digits[8];
    uint8_t score_tiles[8];
    score_digits(digits,best);
    for (uint8_t i = 0; i < 8u; ++i) score_tiles[i] = digits[i] - '0';

    ui_upload_tiles(0,TITLE_BANK0_TILES,title_tiles_bank0);
    load_title_map(title_map);
    set_bkg_tiles(8,17,8,1,score_tiles);
    VBK_REG = 1;
    ui_upload_tiles(0,TITLE_BANK1_TILES,title_tiles_bank1);
    load_title_map(title_attrs);
    ui_upload_tiles(TITLE_OBJ_FIRST_TILE,TITLE_OBJ_TILE_COUNT,title_obj_tiles);
    VBK_REG = 0;
    // The dedication uses object palette 7 while the title is staged.
    set_sprite_palette(0,7,title_obj_colors);
    const uint8_t *piece = title_obj_positions;
    for (uint8_t sprite = 0; sprite < TITLE_OBJ_COUNT; ++sprite, piece += 4) {
        set_sprite_tile(sprite,TITLE_OBJ_FIRST_TILE + piece[2]);
        set_sprite_prop(sprite,S_BANK | piece[3]);
        move_sprite(sprite,piece[0],piece[1]);
    }
}

void ui_reveal_title(void) BANKED {
    ENABLE_OAM_DMA;
    vsync();
    set_sprite_palette(7,1,title_obj_colors+28);
    set_bkg_palette(0,8,title_colors);
    LCDC_REG = LCDCF_ON | LCDCF_BGON | LCDCF_BG8000 | LCDCF_OBJON | LCDCF_OBJ16;
    draw_title_lines();
}

void ui_title(uint32_t best) BANKED {
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    ui_prepare_title(best);
    ui_reveal_title();
}
