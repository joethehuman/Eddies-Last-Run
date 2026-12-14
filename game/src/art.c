#pragma bank 3
#include <gb/gb.h>
#include <gb/cgb.h>
#include <string.h>
#include "art.h"
#include "road.h"
#include "ui.h"
#include "road_copy.h"

struct art_piece { int8_t y, x; uint8_t tile, attributes; };
struct art_cel { uint8_t start, count; };
struct pickup_pose { uint8_t dx,y,size; };
struct flight_pose { uint8_t dx,left,center,right,size; };
#include "sprite_data.h"
#include "sound.h"
#include "storm_bolt.h"

struct FallPiece { uint8_t column, y, palette; };
#include "fall_data.h"
#define FALL_TOP (128u-41u)
#define FALL_ROWS (144u-FALL_TOP)
#define SHORT_TIP (FONT_FIRST-2u)
// After the footfall is committed the incoming wave has retired. Reuse
// only its private patterns. art_init restores them on every retry.
#define FALL_FIRST (SHORT_TIP-2u*FALL_COUNT)
#define FALL_SLOTS (FALL_COUNT>9u ? FALL_COUNT : 9u)
#if (RESIDENT_PAIRS-64u)*2u > FALL_FIRST
#error "Rift fall patterns overlap resident actor tiles"
#endif
static uint8_t fall_cut[sizeof(fall_columns)][FALL_ROWS];
static uint8_t fall_storage[sizeof(fall_source)+15u], *fall_buffer;
static OAM_item_t fall_objects[FALL_SLOTS];
volatile uint8_t fall_pending;
uint8_t runner_slots;


#if (OBJ_PAIRS-64u)*2u > SHORT_TIP
#error "Sprite pairs overlap the short lightning tip."
#endif
#if WAVE_EXIT != WAVE_LAST
#error "Rebuild the flight positions after changing the wave exit"
#endif
static const palette_color_t bolt_trace[4] = {
    0, RGB8(104,24,48), RGB8(208,56,72), RGB8(248,128,104)
};
static uint8_t bolt_bright;

uint8_t roadside_slot;
static const int8_t flap_offsets[] = {0,1,2,2,1,0,-1,-2,-2,-1,0,1,1,0,-1,0};

// All shadow objects are in one aligned page. E is the destination byte
// offset, BC is the origin. Signed positions just off screen wrap to the
// hidden range. Clear Y for clipped X so those entries cost no scanlines.
static void stamp(const struct art_piece *p, OAM_item_t *out, uint8_t x,
                  uint8_t y, uint8_t count) OLDCALL __naked {
    (void)p; (void)out; (void)x; (void)y; (void)count;
    __asm
        ldhl sp,#4
        ld a,(hl+)
        ld e,a
        ld a,(hl+)
        ld d,a
        ld a,(hl+)
        ld c,a
        ld a,(hl+)
        ld b,a
        ld a,(hl)
        ldhl sp,#2
        push af
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        pop af
00981$:
        push af
        ld a,(hl+)
        add b
        ld (de),a
        ld a,(hl+)
        add c
        jr z,00982$
        cp #168
        jr c,00983$
00982$:
        xor a
        ld (de),a
00983$:
        inc e
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        ld a,(hl+)
        ld (de),a
        inc e
        pop af
        dec a
        jr nz,00981$
        ret
    __endasm;
}

static void hide_range(uint8_t slot, uint8_t count) {
    OAM_item_t *out=shadow_OAM+slot;
    while (count--) (out++)->y=0;
}

static void draw(uint8_t slot, uint8_t limit, uint8_t cel, int16_t x, int16_t y, uint8_t mirror) {
    const struct art_cel *group = &obj_cels[cel];
    uint8_t count=group->count;
    stamp((mirror ? obj_mirrored : obj_pieces)+group->start,shadow_OAM+slot,x,y,count);
    if (count<limit) hide_range(slot+count,limit-count);
}

void art_restore_runner_tiles(void) BANKED {
    set_sprite_data(0,128,obj_tiles);
    VBK_REG=1;
    set_sprite_data(0,(OBJ_PAIRS-64u)*2u,obj_tiles+2048);
    VBK_REG=0;
}

void art_init(void) BANKED {
    SPRITES_8x16;
    runner_slots=9u;
    fall_pending=0;
    fall_buffer=(uint8_t*)(((uint16_t)fall_storage+15u)&0xfff0u);
    VBK_REG=0;
    ui_upload_tiles(0,128,obj_tiles);
    VBK_REG=1;
    ui_upload_tiles(0,(OBJ_PAIRS-64u)*2u,obj_tiles+2048);
    ui_upload_tiles(SHORT_TIP,2u,short_tip);
    ui_upload_tiles(124u,4u,bolt_tiles);
    VBK_REG=0;
    set_sprite_palette(0,8,obj_palettes);
    road_save_actor_colors(obj_palettes);
    bolt_bright = 0u;
    road_bolt_color(bolt_trace);
}

void art_eddie(int16_t x, uint8_t ground, uint8_t height, uint8_t pose, uint8_t frame) BANKED {
    uint8_t step = frame & 3u;
    uint8_t cel = pose == ART_RUN ? step : pose + 3u;
    if (pose == ART_LEFT || pose == ART_RIGHT) cel = step ? 8u + step : 4u;
    if (pose == ART_JUMP && height < 15u) cel = 5u;
    if (pose==ART_SLIDE && frame) cel=12u;
    if (pose==ART_HIT && frame) cel=13u;
    draw(0,9,cel,x,ground-height,pose==ART_RIGHT);
    draw(38,2,CEL_SHADOW+(height <= 12u),x,ground+1u,0);
}

void art_start_fall(int16_t x, const Event *rift, int16_t ahead) BANKED {
    uint8_t edge[32];
    road_freeze_rift(rift,ahead,(uint8_t)(x-16),edge);
    for (uint8_t col=0;col<sizeof(fall_columns);++col) {
        uint8_t *cut=fall_cut[col];
        for (uint8_t y=0;y<FALL_ROWS;++y) cut[y]=0xffu;
        for (uint8_t j=0;j<8u;++j) {
            uint8_t boundary=edge[fall_columns[col]+j];
            uint8_t first=boundary>FALL_TOP ? boundary-FALL_TOP : 0u;
            uint8_t keep=~(0x80u>>j);
            for (uint8_t y=first;y<FALL_ROWS;++y) cut[y]&=keep;
        }
    }
}

void art_fall(int16_t x, uint8_t age) BANKED {
    fall_pending=0;
    hide_range(38,2);
    uint8_t drop=((uint16_t)age*(age+12u))>>5;
    uint8_t used=0;
    runner_slots=FALL_SLOTS;
    for (uint8_t i=0;i<FALL_COUNT;++i) {
        const struct FallPiece *p=&fall_pieces[i];
        uint8_t row=p->y+drop;
        const uint8_t *cut=fall_cut[p->column];
        const uint8_t *src=fall_source+(uint16_t)i*32u;
        uint8_t *dst=fall_buffer+(uint16_t)i*32u;
        uint8_t visible=0;
        for (uint8_t j=0;j<16u;++j,++row) {
            uint8_t mask=row<FALL_ROWS ? cut[row] : 0u;
            uint8_t lo=*src++ & mask, hi=*src++ & mask;
            *dst++=lo; *dst++=hi;
            visible|=lo|hi;
        }
        if (visible) {
            OAM_item_t *piece=&fall_objects[used++];
            piece->tile=FALL_FIRST+i*2u;
            piece->prop=S_BANK|p->palette;
            piece->x=x-16+fall_columns[p->column]+8;
            piece->y=FALL_TOP+drop+p->y+16u;
        }
    }
    while (used<FALL_SLOTS) fall_objects[used++].y=0;
}

// The clipping loop can span a refresh. Keep the last complete pose live
// until early VBlank can publish the new patterns and positions together.
void art_present_fall(void) BANKED {
    VBK_REG=1;
    road_dma(CURRENT_BANK,fall_buffer,0x8000u+FALL_FIRST*16u,2u*FALL_COUNT-1u);
    VBK_REG=0;
    memcpy((void*)shadow_OAM,fall_objects,sizeof(fall_objects));
    // A rift may also have a composed OAM page containing its colored edges.
    // Update the runner in that page before publishing the new tile patterns.
    uint8_t base=_shadow_OAM_base;
    if (base && base!=(uint8_t)((uint16_t)shadow_OAM>>8))
        memcpy((void*)((uint16_t)base<<8),fall_objects,sizeof(fall_objects));
    road_refresh_objects();
    fall_pending=0;
}

static uint8_t close_wave;
void art_roadside_begin(void) BANKED {
    roadside_slot=runner_slots;
    close_wave=0;
}

static void roadside(uint8_t cel, int16_t x, int16_t y) {
    uint8_t count = obj_cels[cel].count;
    if (roadside_slot + count > 32u) return;
    draw(roadside_slot,count,cel,x,y,0);
    roadside_slot += count;
}

// Hold the wing tips slightly longer than the passing pose. Phase each
// bird separately. The body pivot stays fixed through both half strokes.
static const uint8_t wing_phase[16]={0,0,0,0,0,1,1,1,2,2,2,2,2,1,1,1};

void art_wave(uint8_t index, uint8_t rhythm) BANKED {
    const struct flight_pose *p=flight_poses+index;
    close_wave=p->size==4u;
    uint8_t cel=CEL_SWOOP+3u*p->size;
    if (close_wave) {
        // From head height onward these wings cross IN FRONT of Eddie.
        // Reserve the first nine objects for them while OAM DMA is paused.
        // Earlier road objects have retired before a wave reaches this size.
        memcpy(shadow_OAM+9,shadow_OAM,9u*sizeof(OAM_item_t));
        roadside_slot=0;
    }
    roadside(cel+wing_phase[rhythm&15u],80-p->dx,p->left);
    roadside(cel+wing_phase[(rhythm+5u)&15u],80,p->center);
    roadside(cel+wing_phase[(rhythm+10u)&15u],80+p->dx,p->right);
    if (close_wave) roadside_slot=18u;
}

void art_pickup(uint8_t distance, uint8_t lane) BANKED {
    const struct pickup_pose *p=pickup_poses+distance;
    uint8_t x=lane==0 ? 80-p->dx : lane==1 ? 80 : 80+p->dx;
    roadside(CEL_CASSETTE+p->size,x,p->y);
}

// Add sky pieces after gameplay objects. A crowded foreground gets first choice
// of slots. All bolt tiles are resident, so no tile upload competes with the road.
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
        uint8_t y = 16u + ((bolt_style >> 5) & 1u);
        uint8_t bright = bolt_stage == BOLT_FULL;
        if (bolt_bright != bright) {
            road_bolt_color(bright ? bolt_flash : bolt_trace);
            bolt_bright = bright;
        }
        bolt_piece(124u,bolt_x,y,flip);
        if (bolt_stage != BOLT_LEADER) {
            // Keep lightning above the roofs without giving the building
            // priority over an incoming bat on the same tile.
            uint8_t tip=frontage_tone || (welcome_display && bolt_x<80u)
                || (bolt_style&18u)==16u ? SHORT_TIP : 126u;
            bolt_piece(tip,bolt_x+slope*7,y+16u,flip);
            // Join at the painted bends. A short spur can split lower
            // without touching the top of a building or the road sign.
            if (bolt_style&2u)
                bolt_piece(126u,bolt_x-slope*5,y+7u,flip^S_FLIPX);
            else if (bolt_style&8u)
                bolt_piece(SHORT_TIP,bolt_x-slope*3,y+11u,flip^S_FLIPX);
        }
    }
    hide_range(roadside_slot,32u-roadside_slot);
}

void art_bats(int16_t x, uint8_t pursuit, uint8_t flap) BANKED {
    // The big wings, pursuers and crouched runner can fill a scanline.
    // Drop the two shadow pieces together before the hardware drops one.
    if (pursuit && close_wave) hide_range(38u,2u);
    int8_t sway = flap_offsets[(flap>>2)&15u];
    uint8_t y = pursuit ? 132u : 131u;
    uint8_t wing = wing_phase[flap&15u];
    uint8_t width = pursuit ? 31u : 55u;
    uint8_t cel = CEL_CHASE+(pursuit ? 3u : 0u);
    int8_t nudge = (int8_t)(x - 80) / (pursuit ? 2 : 4);
    draw(32,3,cel+wing,80-width+nudge+sway,y+sway,0);
    draw(35,3,cel+wing_phase[(flap+7u)&15u],80+width+nudge-sway,y-22-sway,1);
}
