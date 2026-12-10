#pragma bank 3
#include <gb/gb.h>
#include <gb/cgb.h>
#include "art.h"
#include "ui.h"
#include "road_copy.h"

struct art_piece { int8_t x, y; uint8_t pair, attributes; };
struct art_cel { uint8_t start, count; };
#include "sprite_data.h"
#include "sound.h"
#include "storm_bolt.h"

#if (OBJ_PAIRS-64u)*2u > FONT_FIRST
#error "Sprite pairs overlap the gameplay HUD."
#endif
#if OBJ_PAIRS > 126u
#error "The storm needs the last two sprite pairs of VRAM bank 1."
#endif
static const palette_color_t bolt_palette[][4] = {
    {0, RGB8(88,32,56), RGB8(168,48,72), RGB8(216,80,88)},
    {0, RGB8(152,40,64), RGB8(240,64,80), RGB8(248,168,136)},
};
static uint8_t bolt_bright;

uint8_t roadside_slot;
static const int8_t flap_offsets[] = {0,1,2,2,1,0,-1,-2,-2,-1,0,1,1,0,-1,0};

static void hide_range(uint8_t slot, uint8_t count) {
    while (count--) hide_sprite(slot++);
}

static void draw(uint8_t slot, uint8_t limit, uint8_t cel, int16_t x, int16_t y, uint8_t mirror) {
    const struct art_cel *group = &obj_cels[cel];
    const struct art_piece *p = &obj_pieces[group->start];
    for (uint8_t i = 0; i < group->count; ++i, ++p, ++slot) {
        int16_t sx = x + (mirror ? -p->x-8 : p->x) + 8;
        int16_t sy = y + p->y + 16;
        if (sx <= 0 || sx >= 168 || sy <= 0 || sy >= 160) {
            hide_sprite(slot);
        } else {
            set_sprite_tile(slot, (p->pair & 63u) << 1);
            set_sprite_prop(slot, (p->attributes ^ (mirror ? S_FLIPX : 0)) |
                                  (p->pair >= 64u ? S_BANK : 0));
            move_sprite(slot,(uint8_t)sx,(uint8_t)sy);
        }
    }
    hide_range(slot,limit-group->count);
}

void art_restore_runner_tiles(void) BANKED {
    set_sprite_data(0,128,obj_tiles);
}

void art_init(void) BANKED {
    SPRITES_8x16;
    VBK_REG=0;
    ui_upload_tiles(0,128,obj_tiles);
    VBK_REG=1;
    ui_upload_tiles(0,(OBJ_PAIRS-64u)*2u,obj_tiles+2048);
    ui_upload_tiles(124u,4u,bolt_tiles);
    VBK_REG=0;
    set_sprite_palette(0,8,obj_palettes);
    road_save_actor_colors(obj_palettes);
    bolt_bright = 0u;
    road_bolt_color(bolt_palette[0]);
}

void art_eddie(int16_t x, uint8_t ground, uint8_t height, uint8_t pose, uint8_t frame) BANKED {
    uint8_t step = frame & 3u;
    uint8_t cel = pose == ART_RUN ? step : pose + 3u;
    if (pose == ART_LEFT || pose == ART_RIGHT) cel = step ? 8u + step : 4u;
    if (pose == ART_JUMP && height < 15u) cel = 5u;
    draw(0,9,cel,x,ground-height,pose==ART_RIGHT);
    draw(38,2,CEL_SHADOW+(height <= 12u),x,ground+1u,0);
}

void art_roadside_begin(void) BANKED { roadside_slot = 9; }

static void roadside(uint8_t cel, int16_t x, int16_t y) {
    uint8_t count = obj_cels[cel].count;
    if (roadside_slot + count > 32u) return;
    draw(roadside_slot,count,cel,x,y,0);
    roadside_slot += count;
}

void art_swoop(int16_t x, int16_t y, uint8_t size, uint8_t flap) BANKED {
    roadside(CEL_SWOOP+2u*size+(flap&1u),x,y);
}
void art_cassette(int16_t x, int16_t y, uint8_t size) BANKED { roadside(CEL_CASSETTE+size,x,y); }
// Add sky pieces after gameplay objects. A crowded foreground gets first choice
// of slots. Both bolt tiles are resident, so no tile upload competes with the road.
static void bolt_piece(uint8_t tile, uint8_t x, uint8_t y, uint8_t flip) {
    if (roadside_slot >= 32u) return;
    set_sprite_tile(roadside_slot,tile);
    set_sprite_prop(roadside_slot,4u | S_BANK | flip);
    move_sprite(roadside_slot++,x+8u,y+16u);
}

void art_roadside_end(void) BANKED {
    if (bolt_stage) {
        uint8_t flip = (bolt_style & 1u) ? S_FLIPX : 0u;
        int8_t slope = flip ? 1 : -1;
        uint8_t y = 16u + ((bolt_style >> 5) & 3u);
        uint8_t bright = bolt_stage == BOLT_FULL;
        if (bolt_bright != bright) {
            road_bolt_color(bolt_palette[bright]);
            bolt_bright = bright;
        }
        bolt_piece(124u,bolt_x,y,flip);
        if (bolt_stage != BOLT_LEADER) {
            bolt_piece(126u,bolt_x+slope*7,y+16u,flip);
            if (bolt_style & 2u) {
                bolt_piece(126u,bolt_x-slope*5,y+6u,flip ^ S_FLIPX);
            }
        }
    }
    hide_range(roadside_slot,32u-roadside_slot);
}

void art_bats(int16_t x, uint8_t pursuit, uint8_t flap) BANKED {
    int8_t sway = flap_offsets[(flap>>2)&15u];
    uint8_t y = pursuit ? 132u : 131u;
    uint8_t wing = (flap>>2)&1u;
    uint8_t width = pursuit ? 31u : 55u;
    uint8_t cel = CEL_CHASE+(pursuit ? 2u : 0u);
    int8_t nudge = (int8_t)(x - 80) / (pursuit ? 2 : 4);
    draw(32,3,cel+wing,80-width+nudge+sway,y+sway,0);
    draw(35,3,cel+(wing^1u),80+width+nudge-sway,y-22-sway,1);
}
