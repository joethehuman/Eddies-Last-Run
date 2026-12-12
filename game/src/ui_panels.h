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

// Panels use native 8x16 objects for the colors that cross tile boundaries.
static inline void panel_objects(const uint8_t *p, uint8_t count) {
    uint8_t i=0;
    for (;i<count;++i,p+=4) {
        set_sprite_tile(i,p[2]);
        set_sprite_prop(i,S_BANK|p[3]);
        move_sprite(i,p[0],p[1]);
    }
    for (;i<40u;++i) hide_sprite(i);
}
#endif
