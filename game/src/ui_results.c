#pragma bank 201
#include <string.h>
#include "ui.h"
#include "sound.h"
#include "ui_panels.h"
#include "result_panel_data.h"

static uint8_t record_age;

// Three half-bar accents on the fanfare. Leave the lettering, digits,
// illustration and color RAM alone. Restore the two margins between hits.
void ui_record_frame(void) BANKED {
    if (record_age>=157u) return;
    // The first note plays on refresh one. Peak on the third attack.
    uint8_t t=(++record_age-5u)&63u;
    if ((t&3u) || !t || t>24u) return;
    uint8_t i=(t<=12u ? t : 24u-t)>>1;
    VBK_REG=1;
    set_bkg_tile_xy(0,12,glints_attrs[i]);
    set_bkg_tile_xy(9,12,glints_attrs[i+1u]);
    VBK_REG=0;
    set_bkg_tile_xy(0,12,glints_map[i]);
    set_bkg_tile_xy(9,12,glints_map[i+1u]);
}

// Compose the one dynamic row while the LCD is dark. The compact 5x7
// digits can straddle two tiles. The cream ink is pen 3 in both palettes.
static void show_details(uint8_t reason,const char *time,uint8_t *map) {
    uint8_t row[20u*16u];
    if (*time=='0') ++time;
    else reason+=4u;
    memcpy(row,detail_tiles+reason*sizeof(row),sizeof(row));
    uint8_t x=detail_start[reason];
    while (*time) {
        const uint8_t *glyph=time_glyphs+(*time++-'0')*7u;
        uint8_t *cell=row+(x>>3)*16u+2u;
        uint8_t shift=11u-(x&7u);
        for (uint8_t y=0;y<7;++y) {
            uint16_t bits=(uint16_t)glyph[y]<<shift;
            cell[0]|=bits>>8;
            cell[1]|=bits>>8;
            cell[16]|=(uint8_t)bits;
            cell[17]|=(uint8_t)bits;
            cell+=2;
        }
        x+=6u;
    }
    VBK_REG=1;
    ui_upload_tiles(detail_map[0],20u,row);
    panel_rows(14,1,detail_map,detail_attrs+reason*20u,map);
}

void ui_results(uint32_t score,uint32_t prior,uint8_t record,uint8_t reason,const char *time) BANKED {
    uint8_t *map=(uint8_t *)0x9800u;
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    panel_tiles(&memorial_panel);
    panel_rows(0,18,memorial_map,memorial_attrs,map);
    panel_number(1,12,score,map);
    panel_number(11,12,prior,map);
    show_details(reason,time,map);
    if (record) {
        record_age=0;
        panel_rows(11,1,record_map,record_attrs,map);
    }
    VBK_REG=1;
    ui_upload_tiles(MEMORIAL_OBJ_FIRST,sizeof(memorial_obj_tiles)/16u,memorial_obj_tiles);
    if (record) ui_upload_tiles(254u,2u,record_divider);
    VBK_REG=0;
    set_sprite_palette(0,8,memorial_obj_colors);
    panel_objects(memorial_objects,sizeof(memorial_objects)/4u);
    if (record) {
        const uint8_t rule=sizeof(memorial_objects)/4u;
        set_sprite_tile(rule,254u);
        set_sprite_prop(rule,S_BANK);
        move_sprite(rule,80u+8u,88u+16u);
    }
    vsync();
    LCDC_REG|=LCDCF_OBJ16|LCDCF_OBJON;
    set_bkg_palette(0,8,memorial_colors);
    sound_results(record);
}
