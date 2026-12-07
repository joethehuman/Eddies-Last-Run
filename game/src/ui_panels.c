#pragma bank 200
#include <gb/gb.h>
#include <gb/cgb.h>
#include "ui.h"

#include "ui_panels.h"
#include "menu_panel_data.h"
void ui_guide(void) BANKED { open_panel(&panels[0]); DISPLAY_ON; }
void ui_pause(uint32_t score) BANKED {
    open_panel(&panels[1]);
    ui_panel_font();
    panel_numbers(11,8,score,0);
    DISPLAY_ON;
}
