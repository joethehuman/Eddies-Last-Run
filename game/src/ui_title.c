#pragma bank 255
#include "ui.h"
#include "ui_panels.h"
#include "sound.h"
#include "title_data.h"

static uint8_t title_age;

void ui_prepare_title(uint32_t best) BANKED {
    uint8_t *rest=(uint8_t *)0x9800u, *strum=(uint8_t *)0x9c00u;
    panel_tiles(&title_panel);
    panel_rows(0,18,title_map,title_attrs,rest);
    panel_rows(0,18,strum_map,strum_attrs,strum);
    panel_number(8,17,best,rest);
    panel_number(8,17,best,strum);
    VBK_REG=1;
    ui_upload_tiles(TITLE_OBJ_FIRST,sizeof(title_obj_tiles)/16u,title_obj_tiles);
    VBK_REG=0;
    // The pick still owns OBJ palette seven and tiles 192+ in bank zero.
    set_sprite_palette(0,7,title_obj_colors);
    panel_objects(title_objects,sizeof(title_objects)/4u);
    title_age=0;
}

void ui_reveal_title(void) BANKED {
    ENABLE_OAM_DMA;
    vsync();
    LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG8000|LCDCF_OBJON|LCDCF_OBJ16;
    set_sprite_palette(7,1,title_obj_colors+28);
    set_bkg_palette(0,8,title_colors);
}

void ui_title(uint32_t best) BANKED {
    screen_off();
    ui_prepare_title(best);
    ui_reveal_title();
}

void ui_title_frame(void) BANKED {
    if (title_age<120u) {
        // OAM is copied at the start of the next VBlank. Stage the hand
        // one tick ahead so the background and knuckles move together.
        uint8_t beat=title_age&7u;
        if (beat==1u) LCDC_REG|=LCDCF_BG9C00;
        if (beat==4u) LCDC_REG&=~LCDCF_BG9C00;
        if (beat==0u || beat==3u) {
            const uint8_t *p=title_strokes;
            for (uint8_t i=0;i<sizeof(title_strokes)/3u;++i,p+=3) {
                set_sprite_tile(*p,p[beat ? 1 : 2]);
            }
        }
        if (!beat) sound_title_note(title_age>>3);
        if (++title_age==120u) sound_stop();
    }
}
