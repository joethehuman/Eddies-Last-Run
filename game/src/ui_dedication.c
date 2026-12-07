#pragma bank 255
#include <gb/cgb.h>
#include "ui.h"
#include "dedication_data.h"

void ui_dedication(void) BANKED {
    screen_off();
    LCDC_REG |= LCDCF_BG8000;
    set_bkg_data(0, sizeof(dedication_tiles) / 16u, dedication_tiles);
    set_bkg_tiles(0, 0, 20, 18, dedication_map);
    VBK_REG = 1;
    fill_bkg_rect(0, 0, 20, 18, 0);
    VBK_REG = 0;
    set_bkg_palette(0, 1, dedication_colors);
    DISPLAY_ON;

    uint8_t previous = joypad();
    for (uint8_t frame = 0; frame < 150u; ++frame) {
        vsync();
        uint8_t buttons = joypad();
        if ((buttons & ~previous) & (J_A | J_START)) break;
        previous = buttons;
    }
}
