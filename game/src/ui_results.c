#pragma bank 201
#include <gb/gb.h>
#include <gb/cgb.h>
#include "ui.h"

#include "ui_panels.h"
#include "result_panel_data.h"
void ui_results(uint32_t score,uint32_t best,uint8_t record,uint8_t reason) BANKED {
    open_panel(&panels[0]);

    ui_panel_font();
    panel_numbers(11,10,score,0);
    panel_numbers(11,12,best,1);
    static const char * const outcomes[] = {
        "CAUGHT BY BATS", "MISSED THE TURN", "FELL IN THE RIFT", "RUN ENDED"
    };
    uint8_t reason_tiles[20];
    ui_tiles(reason_tiles,outcomes[reason],192);
    VBK_REG=1; fill_bkg_rect(1,13,18,1,S_BANK); VBK_REG=0;
    set_bkg_tiles(1,13,18,1,reason_tiles);
    if (record) {
        uint8_t ids[20];
        ui_tiles(ids,"NEW HIGH SCORE!",192);
        VBK_REG=1; fill_bkg_rect(3,14,15,1,1 | S_BANK); VBK_REG=0;
        set_bkg_tiles(3,14,15,1,ids);
    }
    extern const palette_color_t panel_palette[];
    vsync();
    set_bkg_palette(0,4,panel_palette);
    set_bkg_palette(4,4,memorial_colors);
}
