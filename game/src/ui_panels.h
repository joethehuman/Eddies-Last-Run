#ifndef EDDIE_UI_PANELS_H
#define EDDIE_UI_PANELS_H
#include <gb/gb.h>
#include <gb/cgb.h>

struct Panel {
    uint16_t count;
    const uint8_t *tiles, *map, *attrs;
    const palette_color_t *colors;
};
void panel_tiles(const struct Panel *panel);
void panel_rows(uint8_t y,uint8_t height,const uint8_t *tiles,const uint8_t *attrs,uint8_t *map);
void panel_number(uint8_t x,uint8_t y,uint32_t value,uint8_t *map);
#endif
