#pragma bank 255
#include "ui.h"
#include "ui_panels.h"
#include "sound.h"
#include "title_data.h"

static uint8_t title_age;

void ui_prepare_title(uint32_t best) BANKED {
    uint8_t *rest=(uint8_t *)0x9800u;
    panel_tiles(&title_panel);
    panel_rows(0,18,title_map,title_attrs,rest);
    panel_number(8,17,best,rest);
    VBK_REG=1;
    ui_upload_tiles(TITLE_OBJ_FIRST,sizeof(title_obj_tiles)/16u,title_obj_tiles);
    VBK_REG=0;
}

void ui_prepare_strum(uint32_t best) BANKED {
    uint8_t *strum=(uint8_t *)0x9c00u;
    panel_rows(0,18,strum_map,strum_attrs,strum);
    panel_number(8,17,best,strum);
    title_age=0;
}

void ui_reveal_title(void) BANKED {
    DISABLE_OAM_DMA;
    panel_objects(title_objects,sizeof(title_objects)/4u);
    ENABLE_OAM_DMA;
    vsync();
    LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG8000|LCDCF_OBJON|LCDCF_OBJ16;
    // The first scanline uses BG palette 7. The first object starts at row 32.
    set_bkg_palette(0,8,title_colors);
    set_sprite_palette(0,8,title_obj_colors);
}

void ui_title(uint32_t best) BANKED {
    sound_stop();
    screen_off();
    ui_prepare_title(best);
    ui_prepare_strum(best);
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
    }
    if (title_age<161u) sound_title_tick(title_age++);
}
