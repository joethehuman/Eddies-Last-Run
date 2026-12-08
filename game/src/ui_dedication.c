#pragma bank 255
#include <gb/cgb.h>
#include "ui.h"
#include "dedication_data.h"

// The pick and lettering fit in OAM. A solid backdrop lets the title load
// both background maps behind them without changing a visible pixel.
void ui_dedication(void) BANKED {
    DISABLE_OAM_DMA;
    VBK_REG=0;
    set_sprite_data(DEDICATION_FIRST_TILE,sizeof(dedication_tiles)/16u,dedication_tiles);
    const uint8_t *piece=dedication_objects;
    for (uint8_t i=0; i<sizeof(dedication_objects)/3u; ++i,piece+=3) {
        set_sprite_tile(i,DEDICATION_FIRST_TILE+piece[2]);
        set_sprite_prop(i,7);
        move_sprite(i,piece[0],piece[1]);
    }
    set_sprite_palette(7,1,dedication_colors);
    ENABLE_OAM_DMA;
    vsync();
    DISABLE_OAM_DMA;
    BCPS_REG=0x80u;
    for (uint8_t i=0;i<32;++i) {
        BCPD_REG=(uint8_t)dedication_colors[0];
        BCPD_REG=(uint8_t)(dedication_colors[0]>>8);
    }
    SCX_REG=SCY_REG=0;
    LCDC_REG=LCDCF_ON | LCDCF_BG8000 | LCDCF_OBJON;
}
