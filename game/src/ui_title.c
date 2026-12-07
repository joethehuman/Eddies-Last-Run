#pragma bank 255
#include <gb/cgb.h>
#include "ui.h"
#include "title_data.h"

void ui_title(uint32_t best) BANKED {
    char digits[8];
    uint8_t score_tiles[8];
    score_digits(digits,best);
    for (uint8_t i = 0; i < 8u; ++i) score_tiles[i] = digits[i] - '0';

    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    set_bkg_data(0,TITLE_BANK0_TILES,title_tiles_bank0);
    set_bkg_tiles(0,0,20,18,title_map);
    set_bkg_tiles(8,17,8,1,score_tiles);
    VBK_REG = 1;
    set_bkg_data(0,TITLE_BANK1_TILES,title_tiles_bank1);
    set_bkg_tiles(0,0,20,18,title_attrs);
    set_sprite_data(TITLE_OBJ_FIRST_TILE,TITLE_OBJ_TILE_COUNT,title_obj_tiles);
    VBK_REG = 0;
    set_bkg_palette(0,8,title_colors);
    set_sprite_palette(0,2,title_obj_colors);
    SPRITES_8x8;
    const uint8_t *piece = title_obj_positions;
    for (uint8_t sprite = 0; sprite < TITLE_OBJ_COUNT; ++sprite, piece += 4) {
        set_sprite_tile(sprite,TITLE_OBJ_FIRST_TILE + piece[2]);
        set_sprite_prop(sprite,S_BANK | piece[3]);
        move_sprite(sprite,piece[0],piece[1]);
    }
    SHOW_SPRITES;
    DISPLAY_ON;
}
