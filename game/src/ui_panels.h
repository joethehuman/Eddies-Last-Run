#include <gb/gb.h>
struct Panel { uint8_t count; const uint8_t *tiles, *map, *attrs; };
void open_panel(const struct Panel *panel);
void panel_numbers(uint8_t x,uint8_t y,uint32_t score,uint8_t palette);
