#include "road_copy.h"
#include "art.h"
#include "sound.h"
#include <string.h>
#include "road_detail_colors.h"
#include "welcome_colors.h"

BANKREF_EXTERN(fh_sky_routes)

// These copies execute in the fixed bank while the source art bank is mapped.
void copy_from_rom(uint8_t bank, const uint8_t *src, uint8_t *dst, uint16_t len) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM(bank);
    memcpy(dst,src,len);
    SWITCH_ROM(saved);
}

// A straight shows 20 of each 32-tile map row. The other twelve are
// offscreen, even with a shifted sky. Skip them on both map planes
// while the next floor's patterns are waiting for VBlank. Both planes are
// aligned to 32 bytes. Advance only E within a row, carrying into D
// in the 12-byte skip. The cut spans below also stay inside one row.
static void copy_rows(const uint8_t *src, uint8_t *dst, uint8_t rows) OLDCALL __naked {
    (void)src; (void)dst; (void)rows;
    __asm
        ldhl sp,#2
        ld a,(hl+)
        ld c,a
        ld a,(hl+)
        ld b,a
        ld a,(hl+)
        ld e,a
        ld a,(hl+)
        ld d,a
        ld a,(hl)
        ld h,b
        ld l,c
        ld b,a
00761$:
        .rept 20
            ld a,(hl+)
            ld (de),a
            inc e
        .endm
        ld a,e
        add #12
        ld e,a
        jr nc,.+3
        inc d
        ld a,l
        add #12
        ld l,a
        jr nc,.+3
        inc h
        dec b
        jr nz,00761$
        ret
    __endasm;
}

void copy_ground_rows(uint8_t bank, const uint8_t *src, uint8_t *dst, uint8_t rows) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM(bank);
    copy_rows(src,dst,rows);
    SWITCH_ROM(saved);
}

// The long-cut stream holds (count, 16-bit map offset) then ID/attr
// pairs. Keep both the bank bit and the run length in registers so the
// closest poses can stream alongside a building in two refreshes.
void copy_cut_spans(const uint8_t *src, uint8_t *map, uint8_t page) OLDCALL __naked {
    (void)src; (void)map; (void)page;
    __asm
        ldhl sp,#6
        ld b,(hl)
        ldhl sp,#2
        ld a,(hl+)
        ld h,(hl)
        ld l,a
00765$:
        ld a,(hl+)
        cp #255
        ret z
        ld c,a
        ld a,(hl+)
        ld e,a
        ld a,(hl+)
        ld d,a
        push hl
        ldhl sp,#6
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        add hl,de
        ld d,h
        ld e,l
        pop hl
00766$:
        ld a,(hl+)
        ld (de),a
        ld a,(hl+)
        or b
        push hl
        ld hl,#576
        add hl,de
        ld (hl),a
        pop hl
        inc e
        dec c
        jr nz,00766$
        jr 00765$
    __endasm;
}

// Resolve one floor-specific patch while its bank is mapped. The directory
// and graphics live together. Only the mixed cells and object inks change.
void patch_hazard(RoadPatch *patch, uint16_t index, uint8_t *map,
                  RoadPaint *paint, uint8_t page) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM(patch->bank);
    const uint8_t *data=((const uint8_t *const *)0x4000u)[index];
    uint8_t pieces=data[40];
    uint8_t header=41u+pieces*2u;
    memcpy(paint,data,header);
    const uint8_t *cells=data+header;
    uint8_t count=*cells++;
    patch->patterns=data+*cells++;
    patch->count=count+pieces*2u;
    uint8_t id=224u+pieces*2u;
    while (count--) {
        uint8_t offset=*cells++;
        map[offset]=id++;
        map[576u+offset]=page | *cells++;
    }
    SWITCH_ROM(saved);
}

// The map and attribute planes are 576 bytes apart. Keep the cell
// cursor in HL and the tile ID and remaining count in B and C. Bats
// fly in front of roofs. Below the skyline never cover a hazard.
static void place_frontage(const uint16_t *cells, uint8_t *map, uint8_t n) OLDCALL __naked {
    (void)cells; (void)map; (void)n;
    __asm
        ldhl sp,#6
        ld c,(hl)
        ld b,#96
        ldhl sp,#2
        ld a,(hl+)
        ld h,(hl)
        ld l,a
00762$:
        ld a,(hl+)
        ld e,a
        ld a,(hl+)
        ld d,a
        push hl
        ldhl sp,#6
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        add hl,de
        ld a,d
        or a
        jr nz,00763$
        ld a,e
        cp #224
        jr nc,00763$
        ld (hl),b
        ld de,#576
        add hl,de
        ld (hl),#1
        jr 00764$
00763$:
        ld d,h
        ld e,l
        ld hl,#576
        add hl,de
        ld a,(hl)
        and #6
        cp #4
        jr nz,00764$
        ld (hl),#1
        ld a,b
        ld (de),a
00764$:
        pop hl
        inc b
        dec c
        jr nz,00762$
        ret
    __endasm;
}

// Only the pixels around the roof depend on the local skyline. Choose
// the precomposited pattern strip once, before the next page swap.
uint8_t patch_frontage(uint8_t bank, uint8_t slot, uint8_t *buffer,
                       uint8_t district, const uint8_t **patterns) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM(bank);
    const uint8_t *data=((const uint8_t *const *)0x4000u)[slot];
    uint8_t count=data[0];
    *patterns=data+((uint16_t)data[1u+district]<<4);
    const uint16_t *cells=(const uint16_t*)(data+9u);
    if (count) place_frontage(cells,buffer,count);
    SWITCH_ROM(saved);
    return count;
}

// All transfers finish before restoring the ROM bank.
// All frame records and the two WRAM maps are 16-byte aligned.
void road_dma(uint8_t bank, const uint8_t *source, uint16_t target, uint8_t control) NONBANKED {
    uint8_t saved = CURRENT_BANK;
    SWITCH_ROM(bank);
    HDMA1_REG = (uint16_t)source >> 8;
    HDMA2_REG = (uint8_t)(uint16_t)source;
    HDMA3_REG = target >> 8;
    HDMA4_REG = (uint8_t)target;
    if (control & 0x80u) {
        // Starting mid-HBlank copies the first block immediately. Gate
        // FF55 on mode 2 after setting the addresses. Even a last-cycle
        // match leaves the entire pixel transfer before the next HBlank.
        // Let interrupts run between attempts, never inside the check.
        uint8_t retry;
        do {
            __critical {
                retry=(STAT_REG & 3u)^STATF_OAM;
                if (!retry) HDMA5_REG=control;
            }
        } while (retry);
    } else HDMA5_REG=control;
    while (!(HDMA5_REG & 0x80u)) {}
    SWITCH_ROM(saved);
}

void copy_sky_strip(const uint8_t *strip, uint8_t offset, uint8_t width, uint8_t *buffer, uint8_t rows) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    uint8_t *ids=buffer;
    uint8_t *attrs=buffer+576;
    SWITCH_ROM(BANK(fh_sky_routes));
    strip+=offset;
    for(uint8_t y=0;y!=rows;++y) {
        memcpy(ids,strip,width);
        memcpy(attrs,strip+280,width);
        strip+=40;
        ids+=32;
        attrs+=32;
    }
    SWITCH_ROM(saved);
}

// Copy marked cells in the two 20-tile roof rows. The original attributes determine
// which cells belong to the sky on both passes. Keep all three cursors in
// registers so sampling the mask does not compete with the road streamer.
static void copy_marked_sky(const uint8_t *source, uint8_t *dest,
                            const uint8_t *mask) OLDCALL __naked {
    (void)source; (void)dest; (void)mask;
    __asm
        ldhl sp,#2
        ld a,(hl+)
        ld c,a
        ld a,(hl+)
        ld b,a
        ld a,(hl+)
        ld e,a
        ld a,(hl+)
        ld d,a
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        ld a,#2
00742$:
        push af
        .rept 20
            bit 4,(hl)
            jr z,.+4
            ld a,(bc)
            ld (de),a
            inc bc
            inc de
            inc hl
        .endm
        // Advance from column 20 to the next 40-column source row or
        // 32-column destination/mask row.
        ld a,c
        add #20
        ld c,a
        jr nc,.+3
        inc b
        ld a,e
        add #12
        ld e,a
        jr nc,.+3
        inc d
        ld a,l
        add #12
        ld l,a
        jr nc,.+3
        inc h
        pop af
        dec a
        jp nz,00742$
        ret
    __endasm;
}

// Restore IDs before attributes so bit 4 is still intact on both passes.
void restore_sky_behind_lot(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    uint8_t *attrs=buffer+576;
    SWITCH_ROM(BANK(fh_sky_routes));
    strip+=offset;
    copy_marked_sky(strip,buffer,attrs);
    copy_marked_sky(strip+280,attrs,attrs);
    SWITCH_ROM(saved);
}

// The first two rows use unsigned tiles in the unused OBJ-bank interval
// between Eddie's art and the lightning. The rest of the frame uses signed
// tiles. The skyline alone scrolls within a 32-column section of the panorama.
volatile uint8_t pan_origin, pan_target;
static volatile uint16_t pan_step;
static volatile uint8_t pan_fraction;
static int8_t pan_direction;

void road_start_pan(int8_t direction, uint16_t pace, uint8_t length) {
    uint16_t step=pace*10u/length;  // 160 panorama pixels, in sixteenths.
    __critical {
        pan_direction=direction;
        pan_target=direction>0 ? 0u : 160u;
        pan_fraction=0;
        pan_step=step;
    }
}

const RoadPaint *active_road_paint;
volatile uint8_t road_ink, welcome_display, arrow_green;
volatile uint8_t line_flash;
static uint8_t gold;
static palette_color_t chase_colors[4], shadow_colors[4];

void road_save_actor_colors(const palette_color_t *colors) NONBANKED {
    memcpy(chase_colors,colors+12,sizeof(chase_colors));
    memcpy(shadow_colors,colors+20,sizeof(shadow_colors));
}

static void welcome_object_colors(uint8_t active) {
    set_sprite_palette(3,1,active ? welcome_obj_3 : chase_colors);
    set_sprite_palette(5,1,active ? welcome_obj_5 : shadow_colors);
}

void road_welcome_palette(uint8_t active) NONBANKED {
    welcome_display=active;
    welcome_object_colors(active);
}

static palette_color_t bolt_colors[4];
void road_bolt_color(const palette_color_t *colors) NONBANKED {
    memcpy(bolt_colors,colors,sizeof(bolt_colors));
    if (!road_ink) set_sprite_palette(4,1,colors);
}

// The public refresh_OAM() always copies the standard shadow. The VBlank
// HRAM entry honors SET_SHADOW_OAM_ADDRESS and finishes DMA before returning.
void road_refresh_objects(void) __naked {
    __asm
        .globl .refresh_OAM
        jp .refresh_OAM
    __endasm;
}

// VBlank only. Restore the HUD before spending any time on optional road
// transfers. Unrolling the eight-byte copies keeps both the palettes and
// the OAM upload in VBlank even when a large frontage meets a tall vine.
static void restore_hud_inks(void) {
    __asm
        // Auto-increment BG palettes 7 and 3, then OBJ palette 4.
        ld a,#0xb8
        ldh (0x68),a
        ld hl,#_hud_score_colors
        ld c,#0x69
        call 00753$
        ld a,#0x98
        ldh (0x68),a
        ld hl,#_hud_rate_colors
        call 00753$
        ld a,#0xa0
        ldh (0x6a),a
        ld hl,#_bolt_colors
        ld c,#0x6b
        call 00753$
        jr 00754$
00753$:
        .rept 8
            ld a,(hl+)
            ldh (c),a
        .endm
        ret
00754$:
    __endasm;
}

static uint8_t raster_installed, raster_active;
static volatile uint8_t pan_frozen;

PageLoad page_load;

static void hud_vblank(void) {
    if (raster_active) {
        LCDC_REG |= LCDCF_BG8000;
        SCX_REG=0;
        LYC_REG=15;
        if (road_ink) restore_hud_inks();
        // Tint the existing score briefly for a complete line. During a
        // hazard or sign, the raster reuses this slot below the HUD.
        if (line_flash || gold) {
            gold=line_flash;
            palette_color_t ink=gold ? RGB8(255,203,87) : hud_score_colors[3];
            BCPS_REG=0xbeu;
            BCPD_REG=(uint8_t)ink;
            BCPD_REG=ink>>8;
        }
        // In the middle refresh only, feed the inactive tile bank while
        // the main thread prepares its maps. No active graphics are shared.
        if (page_load.pending) {
            uint8_t line=LY_REG;
            uint8_t sent=0;
            if (line>=144u && line<152u) {
                // The early path can send 15 more blocks. Even at the end
                // of LY 146, 6,384 double-speed clocks remain. Its 87 blocks
                // use 5,568 clocks, leaving 816 for setup and margin.
                sent=(152u-line)*12u;
                if (line<147u) sent+=15u;
                if (sent>page_load.blocks) sent=page_load.blocks;
                VBK_REG=page_load.dest;
                road_dma(page_load.bank,page_load.src,0x8800u,sent-1u);
                VBK_REG=0;
            }
            page_load.sent=sent;
            page_load.pending=0;
        }
        if (fall_pending) art_present_fall();
        if (pan_step && !pan_frozen) {
            uint16_t travel=pan_fraction+pan_step;
            uint8_t pixels=travel>>4;
            pan_fraction=travel&15u;
            uint8_t left=pan_direction>0 ? 160u-pan_target : pan_target;
            if (pixels>=left) {
                pixels=left;
                pan_step=0;
            }
            pan_target=pan_direction>0 ? pan_target+pixels : pan_target-pixels;
        }
    }
}

// Latch the same ink for the sparse OBJ accents and the board itself.
static uint8_t board_green;
static void raster_edge(void) {
    uint8_t edge=LYC_REG;
    if (!raster_active || LY_REG>=144u) return;
    // Change registers after the final pixel of the preceding scanline.
    while ((STAT_REG & 3u)==2u) {}
    while ((STAT_REG & 3u)==3u) {}
    if (edge==15u) {
        uint8_t x=0;
        if (pan_origin!=255u && pan_target>pan_origin) {
            x=pan_target-pan_origin;
            if (x>96u) x=96u;
        }
        LCDC_REG &= ~LCDCF_BG8000;
        SCX_REG=x;
        // The last lightning pixel is above line 51. Set the road detail
        // palette before the first road pixel on line 56.
        LYC_REG=road_ink ? 51u : 55u;
        if (road_ink==INK_HAZARD) {
            set_bkg_palette(2,2,active_road_paint->bg);
            set_bkg_palette(6,2,active_road_paint->bg+8);
        } else if (road_ink==INK_TURN) {
            // The arrow spans both verge and asphalt palettes. Change
            // both before the road begins, even if its map hasn't moved.
            board_green=arrow_green;
            palette_color_t arrow=board_green ? turn_green[3] : turn_obj[3];
            set_bkg_palette_entry(2,3,arrow);
            set_bkg_palette_entry(6,3,arrow);
        } else if (welcome_display) {
            set_bkg_palette(3,1,welcome_mix_3);
            set_bkg_palette(7,1,welcome_mix_7);
        }
    } else if (edge==51u) {
        // Change the sprite ink after the lightning, but keep all 40 sky
        // lines on the same scroll offset. An early SCX reset duplicated
        // the bottom four roof lines 96 pixels away on left approaches.
        LYC_REG=55u;
        set_sprite_palette(4,1,road_ink==INK_TURN ? (board_green ? turn_green : turn_obj) : active_road_paint->obj);
    } else if (edge==98u) {
        // The last OBJ accent is on line 92. The BG posts continue lower.
        welcome_object_colors(0);
        LYC_REG=138u;
    } else if (edge==138u) {
        // Prepare the next frame below the posts and all chase/shadow pixels.
        set_bkg_palette(3,1,hud_rate_colors);
        set_bkg_palette(7,1,hud_score_colors);
        welcome_object_colors(1);
        LYC_REG=15;
    } else {
        SCX_REG=0;
        LYC_REG=welcome_display ? 98u : 15u;
        // This edge runs once per scan, after restoring SCX. The next
        // deadline is at least 43 lines away. Leave VBlank to the road.
        sound_clock();
    }
}

// Suspending for the illustrated panel keeps the current map, pan and OAM source.
void road_raster_pause(void) {
    pan_frozen=1;
    vsync();
    raster_active=0;
    IE_REG &= ~LCD_IFLAG;
}

void road_raster_resume(void) {
    SCX_REG=0;
    LYC_REG=15;
    if (road_ink || welcome_display) restore_hud_inks();
    if (welcome_display) welcome_object_colors(1);
    raster_active=1;
    IF_REG &= ~LCD_IFLAG;
    IE_REG |= LCD_IFLAG;
}

void road_pan_unfreeze(void) { pan_frozen=0; }

void road_raster_off(void) {
    pan_frozen=0;
    raster_active=0;
    road_ink=0;
    if (welcome_display) road_welcome_palette(0);
    ENABLE_OAM_DMA;
    IE_REG &= ~LCD_IFLAG;
    STAT_REG &= ~STATF_LYC;
}

void road_raster_on(void) {
    __critical {
        if (!raster_installed) {
            add_VBL(hud_vblank);
            add_LCD(raster_edge);
            raster_installed=1;
        }
        pan_origin=255u;
        raster_active=1;
        LCDC_REG |= LCDCF_BG8000;
        LYC_REG=15;
        STAT_REG |= STATF_LYC;
        IF_REG &= ~LCD_IFLAG;
        IE_REG |= LCD_IFLAG;
    }
}
