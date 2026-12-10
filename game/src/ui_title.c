#pragma bank 255
#include "ui.h"
#include "ui_panels.h"
#include "sound.h"
#include "title_data.h"

static uint8_t title_age;
static const palette_color_t wing_inks[]={0,RGB8(24,8,24),RGB8(160,56,80),RGB8(248,160,136)};

void ui_prepare_title(uint32_t best) BANKED {
    uint8_t *rest=(uint8_t *)0x9800u, *strum=(uint8_t *)0x9c00u;
    panel_tiles(&title_panel);
    panel_rows(0,18,title_map,title_attrs,rest);
    panel_rows(0,18,strum_map,strum_attrs,strum);
    panel_number(9,17,best,rest);
    panel_number(9,17,best,strum);
    // Bank-zero tiles 192 and above still display the cold-boot dedication.
    ui_upload_tiles(160,sizeof(title_wings)/16,title_wings);
    set_sprite_palette(0,1,wing_inks);
    for (uint8_t i=0;i<40u;++i) hide_sprite(i);
    title_age=0;
}

void ui_reveal_title(void) BANKED {
    ENABLE_OAM_DMA;
    vsync();
    LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG8000|LCDCF_OBJ16|LCDCF_OBJON;
    set_bkg_palette(0,8,title_colors);
}

void ui_title(uint32_t best) BANKED {
    screen_off();
    ui_prepare_title(best);
    ui_reveal_title();
}

void ui_title_frame(void) BANKED {
    if (title_age<120u) {
        // The first notes catch the flock heading away. It banks, then closes in.
        for (uint8_t bat=0;bat<2u;++bat) {
            int16_t time=(int16_t)title_age-(int16_t)bat*10;
            uint8_t pose=time<24 ? 0u : time<36 ? 1u : 2u+(((uint8_t)time>>3)&1u);
            int16_t x=131+bat*9+(time<24 ? time/4 : 6-(time-24)/3);
            int16_t y=40+bat*10+(time>32 ? (time-32)/10 : 0);
            for (uint8_t part=0;part<2u;++part) {
                uint8_t i=bat*2u+part;
                set_sprite_tile(i,160u+pose*4u+part*2u);
                set_sprite_prop(i,0u);
                move_sprite(i,x+part*8u+8u,y+16u);
            }
        }
        if (!(title_age&7u)) sound_title_note(title_age>>3);
        if ((title_age&7u)<3u) LCDC_REG|=LCDCF_BG9C00;
        else LCDC_REG&=~LCDCF_BG9C00;
        ++title_age;
        if (title_age==120u) {
            LCDC_REG&=~LCDCF_BG9C00;
            sound_stop();
        }
    }
}
