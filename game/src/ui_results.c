#pragma bank 201
#include "ui.h"
#include "ui_panels.h"
#include "result_panel_data.h"

void ui_results(uint32_t score,uint32_t best,uint8_t record,uint8_t reason) BANKED {
    uint8_t *map=(uint8_t *)0x9800u;
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    panel_tiles(&memorial_panel);
    panel_rows(0,18,memorial_map,memorial_attrs,map);
    panel_number(1,11,score,map);
    panel_number(11,11,best,map);
    panel_rows(12,4,reasons_map[reason],reasons_attrs[reason],map);
    if (record) panel_rows(9,2,record_map,record_attrs,map);
    vsync();
    set_bkg_palette(0,8,memorial_colors);
}
