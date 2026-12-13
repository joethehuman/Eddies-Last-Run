#pragma bank 201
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
    set_bkg_tile_xy(10,11,glints_attrs[i]);
    set_bkg_tile_xy(19,11,glints_attrs[i+1u]);
    VBK_REG=0;
    set_bkg_tile_xy(10,11,glints_map[i]);
    set_bkg_tile_xy(19,11,glints_map[i+1u]);
}

void ui_results(uint32_t score,uint32_t best,uint8_t record,uint8_t reason) BANKED {
    uint8_t *map=(uint8_t *)0x9800u;
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    panel_tiles(&memorial_panel);
    panel_rows(0,18,memorial_map,memorial_attrs,map);
    panel_number(1,12,score,map);
    panel_number(11,12,best,map);
    panel_rows(14,1,reasons_map[reason],reasons_attrs[reason],map);
    if (record) {
        record_age=0;
        VBK_REG=1;
        set_tiles(10,11,10,1,map,record_attrs);
        VBK_REG=0;
        set_tiles(10,11,10,1,map,record_map);
    }
    VBK_REG=1;
    ui_upload_tiles(MEMORIAL_OBJ_FIRST,sizeof(memorial_obj_tiles)/16u,memorial_obj_tiles);
    VBK_REG=0;
    set_sprite_palette(0,8,memorial_obj_colors);
    panel_objects(memorial_objects,sizeof(memorial_objects)/4u);
    vsync();
    LCDC_REG|=LCDCF_OBJ16|LCDCF_OBJON;
    set_bkg_palette(0,8,memorial_colors);
    sound_results(record);
}
