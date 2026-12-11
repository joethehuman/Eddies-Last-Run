#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "ui.h"
#include "font_data.h"
#include "road_copy.h"

static const uint32_t decades[8] = {10000000ul,1000000ul,100000ul,
    10000ul,1000ul,100ul,10ul,1ul};

uint8_t glyph_id(char ch) {
    if (ch >= 'A' && ch <= 'Z') return 11u + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 1u + (ch - '0');
    for (uint8_t i = 37u; i < FONT_COUNT; ++i) {
        if (glyphs[i] == ch) return i;
    }
    return 0;
}

void ui_tiles(uint8_t *tiles, const char *line, uint8_t first) {
    uint8_t col = 0;
    while (*line && col < 20u) tiles[col++] = first + glyph_id(*line++);
    while (col < 20u) tiles[col++] = first;
}

void score_digits(char *out, uint32_t value) {
    for (uint8_t i = 0; i < 8u; ++i) {
        char digit = '0';
        uint32_t place = decades[i];
        while (value >= place) {
            value -= place;
            ++digit;
        }
        out[i] = digit;
    }
}

// General-purpose DMA requires aligned source and destination blocks. Panel
// art can start anywhere in ROM, so stage a group of tiles in aligned WRAM.
void ui_upload_tiles(uint8_t first,uint8_t count,const uint8_t *source) {
    static uint8_t storage[256u+15u];
    uint8_t *block=(uint8_t *)(((uint16_t)storage+15u)&0xfff0u);
    uint16_t dest=0x8000u+(uint16_t)first*16u;
    while (count) {
        uint8_t tiles=count>16u ? 16u : count;
        uint16_t size=(uint16_t)tiles*16u;
        memcpy(block,source,size);
        HDMA1_REG=(uint16_t)block>>8;
        HDMA2_REG=(uint8_t)(uint16_t)block;
        HDMA3_REG=dest>>8;
        HDMA4_REG=(uint8_t)dest;
        HDMA5_REG=0x80u | (tiles-1u);
        while (!(HDMA5_REG & 0x80u)) {}
        source+=size;
        dest+=size;
        count-=tiles;
    }
}

void screen_off(void) {
    static const palette_color_t black[32]={0};
    if (LCDC_REG & LCDCF_ON) vsync();
    road_raster_off();
    set_bkg_palette(0,8,black);
    HIDE_SPRITES;
    SCX_REG = SCY_REG = 0;
    VBK_REG = 0;
    LCDC_REG = LCDCF_ON | LCDCF_BGON;
    for (uint8_t i = 0; i < 40u; ++i) hide_sprite(i);
}

void ui_font(void) BANKED {
    VBK_REG = 1;
    ui_upload_tiles(FONT_FIRST,FONT_COUNT,font_tiles);
    VBK_REG = 0;
}


#include "ui_panels.h"

// Each map cell names a pattern in one of the two CGB VRAM banks.
void panel_tiles(const struct Panel *panel) {
    uint16_t count=panel->count;
    VBK_REG=0;
    ui_upload_tiles(0,count>160u ? 160u : (uint8_t)count,panel->tiles);
    if (count>160u) {
        VBK_REG=1;
        ui_upload_tiles(0,(uint8_t)(count-160u),panel->tiles+160u*16u);
        VBK_REG=0;
    }
}

void panel_rows(uint8_t y,uint8_t height,const uint8_t *tiles,const uint8_t *attrs,uint8_t *map) {
    VBK_REG=1;
    set_tiles(0,y,20,height,map,attrs);
    VBK_REG=0;
    set_tiles(0,y,20,height,map,tiles);
}

void panel_number(uint8_t x,uint8_t y,uint32_t value,uint8_t *map) {
    static const uint8_t attrs[8]={7,7,7,7,7,7,7,7};
    char digits[8];
    uint8_t ids[8];
    score_digits(digits,value);
    for (uint8_t i=0;i<8u;++i) ids[i]=1u+digits[i]-'0';
    VBK_REG=1;
    set_tiles(x,y,8,1,map,attrs);
    VBK_REG=0;
    set_tiles(x,y,8,1,map,ids);
}
