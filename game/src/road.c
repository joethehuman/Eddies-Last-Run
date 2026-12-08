#pragma bank 2
#include <gb/gb.h>
#include <gb/cgb.h>
#include <stdint.h>
#include <string.h>
#include "road.h"
#include "road_copy.h"
#include "ui.h"
#include "sound.h"

typedef struct {
    uint8_t bank;
    const uint8_t *bytes;
    uint16_t tile_bytes;
} RoadFrame;
#include "road_frames.h"
#include "road_palettes.h"

#define HUD_FAR 20
#define MAP_SIZE 576u
#define ROAD_MAP_SIZE 352u
#define FRAME_CHUNK 1152u
#define FRONT_VIEW 44u
#define NOTICE_PALETTE 3u
#define NOTICE_INK 3u

static uint8_t dma_storage[FRAME_CHUNK+15u];
static uint8_t *buffer;
static uint8_t page, stage, transfer, scene, sky_shift, mirror, last_scene;
static uint16_t view, visible, offset, target, count;
static uint8_t hud[2][HUD_FAR], hud_alert, visible_hud_alert, hud_dirty;

uint8_t road_turn_length(void) BANKED { return TURN_ARC_LENGTH; }

static void dma(uint16_t dst, uint16_t length) {
    HDMA1_REG = (uint16_t)buffer >> 8;
    HDMA2_REG = (uint8_t)(uint16_t)buffer;
    HDMA3_REG = dst >> 8;
    HDMA4_REG = (uint8_t)dst;
    HDMA5_REG = (length >> 4)-1u;
}

static uint8_t uses_vine_palette(uint16_t frame) {
    return (frame >= ROAD_VINE && frame < ROAD_PARTIAL_RIFT) ||
           (frame >= ROAD_PARTIAL_VINE && frame < ROAD_LANDMARK);
}

static const palette_color_t *roadside_colors(uint16_t frame) {
    if (frame < ROAD_LANDMARK) return uses_vine_palette(frame) ? vine_colors : road_colors+24;
    return frame < ROAD_LANDMARK+LANDMARK_FRAMES ? welcome_colors : brick_colors;
}

static const palette_color_t *road_edge_colors(uint16_t frame) {
    if (frame >= ROAD_LANDMARK) return building_colors;
    return uses_vine_palette(frame) ? vine_curb_colors : road_colors+8;
}

// Only sky palette 0 changes. The HUD, road, characters and hazard palettes
// keep their ordinary values through the strike and its two-stage decay.
static const palette_color_t storm_sky[4][4] = {
    {RGB8(15,12,28),RGB8(52,25,47),RGB8(120,41,66),RGB8(158,65,81)},
    {RGB8(20,13,31),RGB8(65,28,49),RGB8(143,49,73),RGB8(201,87,98)},
    {RGB8(33,14,31),RGB8(108,31,55),RGB8(186,53,77),RGB8(242,107,119)},
    {RGB8(46,16,35),RGB8(134,34,56),RGB8(210,66,82),RGB8(255,143,130)}
};
static uint8_t shown_light;
void road_present(void) BANKED {
    if (storm_light != shown_light) {
        shown_light = storm_light;
        set_bkg_palette(0,1,shown_light ? storm_sky[shown_light-1] : road_colors);
    }
    if (transfer == 1u) {
        VBK_REG = page^1u;
        dma(target,count);
    } else if (transfer == 2u) {
        const palette_color_t *next_roadside = roadside_colors(view);
        VBK_REG = 0;
        dma(target,MAP_SIZE);
        // The attribute map is the second half of the aligned staging buffer.
        buffer += MAP_SIZE;
        VBK_REG = 1;
        dma(target,MAP_SIZE);
        buffer -= MAP_SIZE;
        const palette_color_t *next_edge = road_edge_colors(view);
        if (road_edge_colors(visible) != next_edge)
            set_bkg_palette(2,1,next_edge);
        if (roadside_colors(visible) != next_roadside)
            set_bkg_palette(6,1,next_roadside);
        if (visible_hud_alert != hud_alert) {
            palette_color_t ink = hud_alert ? notice_alert_color : road_colors[NOTICE_PALETTE*4u+NOTICE_INK];
            set_bkg_palette_entry(NOTICE_PALETTE,NOTICE_INK,ink);
            visible_hud_alert = hud_alert;
        }
        visible = view;
        page ^= 1u;
        if (page) LCDC_REG |= LCDCF_BG9C00;
        else LCDC_REG &= ~LCDCF_BG9C00;
    }
    VBK_REG = 0;
    transfer = 0;
}

static void maps(const RoadFrame *f, uint8_t page_bank) {
    const uint8_t *strip = fh_sky_routes + (uint16_t)scene*560u;
    const uint8_t *ground = f->bytes + f->tile_bytes;
    if (view >= ROAD_LANDMARK) {
        copy_from_rom(f->bank,ground,buffer,MAP_SIZE);
        copy_from_rom(f->bank,ground+(page_bank ? 2u : 1u)*MAP_SIZE,
                      buffer+MAP_SIZE,MAP_SIZE);
        restore_sky_behind_lot(strip,sky_shift,buffer);
    } else {
        if (mirror) ground += 3u*ROAD_MAP_SIZE;
        copy_sky_strip(strip,sky_shift,buffer);
        copy_from_rom(f->bank,ground,buffer+224u,ROAD_MAP_SIZE);
        copy_from_rom(f->bank,ground+(page_bank ? 2u : 1u)*ROAD_MAP_SIZE,
                      buffer+800u,ROAD_MAP_SIZE);
    }
    memcpy(buffer,hud[0],HUD_FAR);
    memcpy(buffer+32u,hud[1],HUD_FAR);
    memset(buffer+MAP_SIZE,7,HUD_FAR);
    memset(buffer+MAP_SIZE+32u,NOTICE_PALETTE,HUD_FAR);
    hud_dirty=0;
}

void road_hud(const char *score, const char *notice, uint8_t alert) BANKED {
    ui_tiles(hud[0],score,FONT_FIRST);
    ui_tiles(hud[1],notice,FONT_FIRST);
    hud_alert = alert;
    hud_dirty=1;
}

void road_init(uint8_t district, int8_t direction) BANKED {
    buffer=(uint8_t*)(((uint16_t)dma_storage+15u)&0xfff0u);
    page=stage=transfer=view=visible=mirror=0;
    scene = last_scene = district*2u+(direction>0);
    sky_shift = direction>0 ? 0u : 20u;
    LCDC_REG &= ~(LCDCF_BG8000|LCDCF_BG9C00);
    shown_light=0;
    set_bkg_palette(0,8,road_colors);
    visible_hud_alert=0;
    VBK_REG=0;
    copy_from_rom(BANK(fh_panorama),fh_panorama,(uint8_t*)0x9100u,896u);
    VBK_REG=1;
    copy_from_rom(BANK(fh_panorama),fh_panorama+896u,(uint8_t*)0x9100u,1792u);
    VBK_REG=0;
    copy_from_rom(frames[0].bank,frames[0].bytes,(uint8_t*)0x8800u,frames[0].tile_bytes);
    maps(&frames[0],0);
    memcpy((uint8_t*)0x9800u,buffer,MAP_SIZE);
    VBK_REG=1;
    memcpy((uint8_t*)0x9800u,buffer+MAP_SIZE,MAP_SIZE);
    VBK_REG=0;
    ui_font();
}

void road_draw(uint8_t district, int8_t direction, int16_t turn_ahead,
               uint8_t in_turn, uint8_t phase, const Event *hazard, int16_t ahead,
               uint8_t landmark, uint8_t landmark_age) BANKED {
    const RoadFrame *f;
    if (transfer) return;
    if (!stage) {
        uint16_t choice = phase;
        uint8_t flip = 0;
        uint8_t next_scene = district*2u+(direction>0);
        uint8_t angle = 0;
        if (in_turn) {
            choice = ROAD_TURN + in_turn-1u;
            flip = direction > 0;
            angle = ((uint8_t)(in_turn*5u) + 2u) >> 2;
        } else if (hazard && ahead <= 156 && ahead >= -20) {
            uint8_t delta = (uint8_t)(156-ahead);
            if (hazard->lanes==ALL_LANES) {
                uint16_t base = hazard->kind==TEAR ? ROAD_RIFT :
                                (hazard->kind==ROOT ? ROAD_VINE : ROAD_CREEPER);
                choice = base + delta/4u;
            } else {
                flip = (hazard->lanes&RIGHT_LANE)!=0;
                uint8_t mask = flip ? ((hazard->lanes&CENTER_LANE)|LEFT_LANE) : hazard->lanes;
                if (hazard->kind==TEAR) {
                    uint8_t layout = (hazard->rift_length-1u)*3u+mask-1u;
                    choice = ROAD_PARTIAL_RIFT + (uint16_t)layout*PARTIAL_POSES;
                } else {
                    choice = ROAD_PARTIAL_VINE;
                    if (hazard->kind==CREEPER) choice+=PARTIAL_POSES;
                }
                choice+=partial_pose[delta];
            }
        } else if (turn_ahead <= TURN_LEAD && turn_ahead >= 0) {
            choice = ROAD_APPROACH + FRONT_VIEW - (uint8_t)turn_ahead/5u;
            flip = direction > 0;
        } else if (landmark != NO_LANDMARK) {
            choice = ROAD_LANDMARK + LANDMARK_FRAMES*landmark + landmark_age/LANDMARK_STEP;
        }
        if (choice == visible && flip == mirror && next_scene == last_scene && !hud_dirty) return;
        view=choice;
        mirror=flip;
        scene=last_scene=next_scene;
        sky_shift = direction > 0 ? angle : 20u-angle;
        offset=0;
        stage=1;
    }
    f=&frames[view];
    if (stage==1u) {
        count=f->tile_bytes-offset;
        if (count>FRAME_CHUNK) count=FRAME_CHUNK;
        copy_from_rom(f->bank,f->bytes+offset,buffer,count);
        target=0x8800u+offset;
        offset+=count;
        if (offset==f->tile_bytes) stage=2;
        transfer=1;
    } else {
        maps(f,page^1u);
        target=page ? 0x9800u : 0x9c00u;
        stage=0;
        transfer=2;
    }
}
