#pragma bank 255
#include "ui.h"
#include "ui_panels.h"
#include "sound.h"
#include "title_data.h"

static uint8_t title_age;
static const palette_color_t wing_inks[] = {0, RGB8(24,8,24), RGB8(160,56,80), RGB8(248,160,136)};

// The game is in double-speed mode. Sync each burst to the actual end of pixel
// transfer so the moving bats can extend mode 3 without moving a color edge.
static void title_raster(void) __naked {
    __asm
        ld hl,#0xff69
        ld c,#0x41
#include "title_raster.inc"
        ret
00020$:
        ld e,a
00021$:
        ldh a,(0x44)
        cp e
        jr nz,00021$
00022$:
        ldh a,(c)
        and #3
        cp #3
        jr nz,00022$
00023$:
        ldh a,(c)
        rra
        jr c,00023$
        ret
    __endasm;
}

void ui_prepare_title(uint32_t best) BANKED {
    uint8_t *rest=(uint8_t *)0x9800u, *strum=(uint8_t *)0x9c00u;
    panel_tiles(&title_panel);
    panel_rows(0,18,title_map,title_attrs,rest);
    panel_rows(0,18,strum_map,strum_attrs,strum);
    panel_number(9,17,best,rest);
    panel_number(9,17,best,strum);
    VBK_REG=1;
    ui_upload_tiles(TITLE_OBJ_FIRST,sizeof(title_obj_tiles)/16u,title_obj_tiles);
    VBK_REG=0;
    // The cold-boot dedication still uses OBJ palette seven and bank-zero tiles.
    set_sprite_palette(0,7,title_obj_colors);
    for (uint8_t i=0;i<40u;++i) hide_sprite(i);
    for (uint8_t i=0;i<TITLE_PIECES;++i) {
        const uint8_t *piece=title_objects+3u*i;
        set_sprite_tile(i,TITLE_OBJ_FIRST+i);
        set_sprite_prop(i,S_BANK|piece[2]);
        move_sprite(i,piece[0],piece[1]);
    }
    title_age=0;
}

void ui_reveal_title(void) BANKED {
    ENABLE_OAM_DMA;
    vsync();
    LCDC_REG=LCDCF_ON|LCDCF_BGON|LCDCF_BG8000|LCDCF_OBJON;
    set_sprite_palette(7,1,wing_inks);
    set_bkg_palette(0,8,title_colors);
    title_raster();
}

void ui_title(uint32_t best) BANKED {
    screen_off();
    ui_prepare_title(best);
    ui_reveal_title();
}

void ui_title_frame(void) BANKED {
    set_bkg_palette(0,8,title_colors);
    if (title_age<120u) {
        // Switch the strum map in VBlank. Only the shadow OAM for the next
        // refresh needs to move while this frame starts scanning out.
        if ((title_age&7u)<3u) LCDC_REG|=LCDCF_BG9C00;
        else LCDC_REG&=~LCDCF_BG9C00;
        for (uint8_t bat=0;bat<2u;++bat) {
            int16_t time=(int16_t)title_age-(int16_t)bat*10;
            uint8_t pose=time<24 ? 0u : time<36 ? 1u : 2u+(((uint8_t)time>>3)&1u);
            int16_t x=131+bat*9+(time<24 ? time/4 : 6-(time-24)/3);
            int16_t y=40+bat*10+(time>32 ? (time-32)/10 : 0);
            for (uint8_t part=0;part<2u;++part) {
                uint8_t i=TITLE_PIECES+bat*2u+part;
                set_sprite_tile(i,TITLE_OBJ_FIRST+TITLE_PIECES+pose*2u+part);
                set_sprite_prop(i,S_BANK|7u);
                move_sprite(i,x+part*8u+8u,y+3u+16u);
            }
        }
        if (!(title_age&7u)) sound_title_note(title_age>>3);
        if (++title_age==120u) {
            LCDC_REG&=~LCDCF_BG9C00;
            sound_stop();
        }
    }
    title_raster();
}
