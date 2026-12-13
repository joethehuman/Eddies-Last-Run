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
#include "frontages.h"
#include "long_rift.h"
#if PATCH_BASE != 96
#error "Hazard tile addresses must match patch_hazard"
#endif
#include "road_palettes.h"
#include "turn_overlay.h"
#include "welcome_overlay.h"
#include "welcome_colors.h"

BANKREF_EXTERN(rift_near_edges)
extern const uint8_t rift_near_edges[];

#define HUD_FAR 20
#define MAP_SIZE 576u
#define ROAD_MAP_SIZE 352u
#define SKY_MAP_SIZE (MAP_SIZE-ROAD_MAP_SIZE)
#define MAP_PAIR (2u*MAP_SIZE)
#define LOT_END (12u*32u)  // Frontages end before scanline 96.
#if FRONTAGE_TICKS != LANDMARK_DURATION
#error "Frontage schedule must match the baked travel distance"
#endif
#if WELCOME_FRAMES * WELCOME_STEP != WELCOME_TRAVEL
#error "Opening sign and road schedule must share the same travel distance"
#endif
#if TURN_LEAD != APPROACH_LENGTH
#error "Junction cue and camera distances must agree"
#endif
#define SCORE_PALETTE 7u
#define NOTICE_PALETTE 3u
#define NOTICE_INK 3u

// A 32-byte boundary keeps each visible map row on one 256-byte page.
static uint8_t dma_storage[MAP_PAIR+64u+31u];
static uint8_t *buffer;
static const uint8_t *ground_ids, *ground_attrs;
static uint8_t cached_scene, cached_origin, cached_width;
static uint8_t next_origin;
// Each hidden page keeps its own panorama. Reuse the unchanged rows.
static uint8_t page_scene[2], page_shift[2], page_roof[2];
static uint16_t map_start;
uint16_t camera_tick;
static uint8_t page, stage, scene, sky_shift, mirror, last_scene;
static uint16_t view, visible, visible_since, offset, frozen_rift;
// The next map and its frontage patterns become visible in the same VBlank.
static uint8_t lot_bank, lot_count, lot_tone;
uint8_t frontage_tone;
static const uint8_t *lot_patterns;
static uint16_t lot_pose, floor_view;
static RoadPatch patch;
#define CUT_TILES (PAGE_TILE_BYTES/16u-SPLIT_BASE)
static uint8_t cut_overflow, frozen_floor;
static uint8_t ink_tile[2];
#define READY 5u
static uint8_t *hud;
static uint8_t hud_alert, hud_dirty;

uint8_t road_turn_length(void) BANKED { return TURN_ARC_LENGTH; }
uint8_t road_turn_exit_phase(void) BANKED { return TURN_EXIT_PHASE; }

static RoadPaint hazard_paint[2];

static uint8_t is_hazard(uint16_t frame) {
    return (frame>=ROAD_RIFT && frame<ROAD_LANDMARK) || frame>=SPLIT_VIEW;
}

// Keep all actors in their original relative OAM order. Native ink that a
// mixed BG tile cannot hold goes last, with zero transparent outside the mask.
static uint8_t oam_storage[4u*256u-1u];
static OAM_item_t *ink_oam[2], *spare_oam;
static const uint8_t *accents[2];
static uint8_t welcome_page[2], flip_pieces[2];
// Sign pieces stay in place for the life of a road page. Convert their
// packed positions just once, then copy native OAM entries with the actors.
static OAM_item_t sign_pieces[2][WELCOME_MAX_PIECES];

// Walk the free OAM entries once. The page and mirror flags stay fixed
// across the whole contour, including the nearest broken road edges.
static void append_ink(OAM_item_t *out, const uint8_t *pos, uint8_t count,
                       uint8_t tile, uint8_t flags) {
    while (count--) {
        uint8_t x=*pos++;
        out->y=*pos++;
        out->x=(flags&S_FLIPX) ? 168u-x : x;
        out->tile=tile;
        out->prop=flags;
        tile+=2u;
        ++out;
    }
}

static void compose_ink(uint8_t bank) {
    const uint8_t *pos=accents[bank];
    if (!pos || !*pos) return;
    OAM_item_t *out=spare_oam;
    uint8_t used=roadside_slot;
    memcpy(out,(const void*)shadow_OAM,used*4u);
    memcpy(out+used,(const void*)(shadow_OAM+32u),32u);
    used+=8u;
    uint8_t count=*pos++;
    if (count>40u-used) {
        // Far bats and the runner reserve entries for their largest poses.
        // Reclaim hidden entries before adding the fine inks of a close vine.
        // A falling runner needs its leading slots for the VBlank pose update.
        uint8_t live=frozen_rift ? runner_slots : 0u;
        for (uint8_t i=live;i<used;++i) {
            if (!out[i].y) continue;
            if (live!=i) out[live]=out[i];
            ++live;
        }
        used=live;
        if (count>40u-used) count=40u-used;
    }
    if (welcome_page[bank]) {
        memcpy(out+used,sign_pieces[bank],count*4u);
        used+=count;
    } else {
        append_ink(out+used,pos,count,ink_tile[bank],4u|(bank<<3)|flip_pieces[bank]);
        used+=count;
    }
    if (used<40u) memset(out+used,0,(40u-used)*4u);
    // VBlank may arrive during any of these copies. Publish a complete
    // object list in one byte, keeping the last complete list usable until then.
    spare_oam=ink_oam[bank];
    ink_oam[bank]=out;
    if (page==bank && (road_ink || welcome_display)) SET_SHADOW_OAM_ADDRESS(out);
}

static void prepare_ink(uint8_t bank) {
    ink_tile[bank]=view>=SPLIT_VIEW ? split_ink : patch.count ? 128u+PATCH_BASE : 128u;
    accents[bank]=0;
    flip_pieces[bank]=0;
    welcome_page[bank]=(view>=ROAD_LANDMARK && view<ROAD_LANDMARK+WELCOME_FRAMES);
    if (welcome_page[bank]) {
        const uint8_t *pos=welcome_positions+welcome_offsets[view-ROAD_LANDMARK];
        accents[bank]=pos;
        uint8_t count=*pos++;
        uint8_t tile=ink_tile[bank];
        OAM_item_t *out=sign_pieces[bank];
        while (count--) {
            out->x=*pos++;
            out->y=*pos++;
            out->tile=tile;
            out->prop=*pos++|(bank<<3);
            ++out;
            tile+=2u;
        }
        compose_ink(bank);
    } else if (view>=ROAD_APPROACH && view<ROAD_RIFT) {
        accents[bank]=turn_positions+turn_offsets[view-ROAD_APPROACH];
        flip_pieces[bank]=mirror ? S_FLIPX : 0u;
        compose_ink(bank);
    } else if (is_hazard(view)) {
        if (!patch.count) {
            const RoadFrame *f=&frames[view];
            const uint8_t *tail=f->bytes+f->tile_bytes+3u*ROAD_MAP_SIZE;
            copy_from_rom(f->bank,tail,(uint8_t*)&hazard_paint[bank],sizeof(RoadPaint));
        }
        accents[bank]=&hazard_paint[bank].count;
        compose_ink(bank);
    }
}

static const palette_color_t *roadside_colors(uint16_t frame) {
    return frame < ROAD_LANDMARK ? road_colors+24 : welcome_colors;
}

static const palette_color_t *road_edge_colors(uint16_t frame) {
    if (frame >= ROAD_APPROACH && frame < ROAD_RIFT) return pavement_sign_colors;
    if (frame >= ROAD_LANDMARK) return welcome_mix_2;
    return road_colors+8;
}

// Only sky palette 0 changes. The HUD, road, characters and hazard palettes
// keep their ordinary values through the strike and its two-stage decay.
static const palette_color_t storm_sky[4][4] = {
    {RGB8(16,16,32),RGB8( 80,16,40),RGB8(144,32,56),RGB8(208, 64, 80)},
    {RGB8(24,16,32),RGB8( 96,24,48),RGB8(160,40,64),RGB8(224, 80, 88)},
    {RGB8(32,16,40),RGB8(112,32,56),RGB8(184,56,72),RGB8(240,104,104)},
    {RGB8(40,24,48),RGB8(136,40,64),RGB8(200,64,80),RGB8(248,128,112)}
};
static uint8_t shown_light;
// Fill the invisible tile bank and both invisible maps. DMA runs in bounded
// bursts during blanking, leaving visible tiles and the front map intact.
// Offset persists across refreshes on a large or late view.
static void stream(uint8_t vblank) {
    const RoadFrame *f = &frames[floor_view];
    while (stage && stage < READY) {
        uint8_t line = LY_REG;
        uint8_t budget, blocks;
        uint16_t size, target;
        const uint8_t *src;
        uint8_t bank=f->bank;
        if (vblank) {
            if (line < 144u || line >= 152u) return;
            budget = (152u-line)*12u;
        } else {
            if (line >= 144u) {
                while (LY_REG >= 144u) {}
            }
            line = LY_REG;
            if (line >= 142u) return;
            // Leave both LYC edges clear. Some CGB cores deliver pending
            // interrupts only after a multi-block HBlank request completes.
            if ((line>=12u && line<=16u) || (line>=48u && line<=56u) ||
                (welcome_display && ((line>=94u && line<=100u) || line>=134u))) {
                while (LY_REG==line) {}
                continue;
            }
            budget = (line<12u ? 12u : line<48u ? 48u : welcome_display ? (line<94u ? 94u : 134u) : 142u)-line;
            if (budget > 128u) budget=128u;
        }
        if (stage == 1u) {
            VBK_REG = page^1u;
            src = f->bytes+offset;
            target = 0x8800u;
            size = f->tile_bytes>PAGE_TILE_BYTES ? PAGE_TILE_BYTES : f->tile_bytes;
            blocks = (size-offset)>>4;
        } else if (stage==2u) {
            VBK_REG = page^1u;
            bank=patch.bank;
            src=patch.patterns+offset;
            target=0x8800u+(view>=SPLIT_VIEW ? SPLIT_BASE : PATCH_BASE)*16u;
            size=(uint16_t)patch.count<<4;
            // The rolling foreground and the dry pixels in mixed tiles
            // must advance together. Only the source of the first blocks
            // changes, never their number or the VBlank spill region.
            if (offset<split_bytes) {
                src=split_strip+offset;
                blocks=(split_bytes-offset)>>4;
            } else blocks=(size-offset)>>4;
        } else {
            VBK_REG = stage-3u;
            target = page ? 0x9800u : 0x9c00u;
            size = MAP_SIZE;
            // Read the HUD, sky and any patched rows from WRAM. Stream
            // the remaining ground rows straight from their ROM bank.
            uint16_t boundary=view>=SPLIT_VIEW ? MAP_SIZE :
                              (lot_count || patch.count) ? LOT_END : SKY_MAP_SIZE;
            if (offset<boundary) {
                src = (stage==3u ? buffer : buffer+MAP_SIZE)+offset;
                blocks = (boundary-offset)>>4;
            } else {
                src = (stage==3u ? ground_ids : ground_attrs)+(offset-SKY_MAP_SIZE);
                blocks = (size-offset)>>4;
            }
        }
        if (blocks > budget) blocks=budget;
        road_dma(bank,src,target+offset,(blocks-1u) | (vblank ? 0u : 0x80u));
        offset += (uint16_t)blocks<<4;
        if (offset == size) {
            offset=0;
            ++stage;
            if (stage==2u && !patch.count) ++stage;
            if (stage==3u || stage==4u) offset=map_start;
        }
    }
}

void road_present(void) BANKED {
    if (stage && stage < READY) stream(1);
    if (stage == READY) {
        uint8_t line=LY_REG;
        const RoadFrame *ready=&frames[floor_view];
        // Both maps share the optional building and overflow tiles.
        // Reserve six whole lines for those patterns, the HUD and OAM.
        // A stream that used up the start of VBlank can wait one refresh.
        if (line<144u || line>147u) return;
        // A cached skyline skips the score rows. Refresh those IDs before
        // exposing the page, even when the score held over from last tick.
        VBK_REG=0;
        road_dma(CURRENT_BANK,hud,page ? 0x9800u : 0x9c00u,3u);
        hud_dirty=0;
        if (lot_count) {
            road_dma(lot_bank,lot_patterns,0x9600u,lot_count-1u);
        }
        if (cut_overflow) {
            VBK_REG=1;
            road_dma(patch.bank,patch.patterns+CUT_TILES*16u,0x96e0u,cut_overflow-1u);
        } else if (ready->tile_bytes>PAGE_TILE_BYTES) {
            VBK_REG=1;
            road_dma(ready->bank,ready->bytes+PAGE_TILE_BYTES,0x96e0u,
                     ((ready->tile_bytes-PAGE_TILE_BYTES)>>4)-1u);
        }
        // First publish the map and any matching actor page. No deferred
        // palette work can push the OAM transfer into the visible area.
        // The sky/verge colors below are not needed until after the HUD.
        uint8_t old_objects=_shadow_OAM_base;
        page ^= 1u;
        if (page) LCDC_REG |= LCDCF_BG9C00;
        else LCDC_REG &= ~LCDCF_BG9C00;
        if (accents[page] && *accents[page])
            SET_SHADOW_OAM_ADDRESS(ink_oam[page]);
        else ENABLE_OAM_DMA;
        if (_shadow_OAM_base!=old_objects) road_refresh_objects();
        uint8_t next_hazard=is_hazard(view);
        if (!next_hazard) {
            const palette_color_t *edge=road_edge_colors(view), *side=roadside_colors(view);
            if (road_ink==INK_HAZARD || road_edge_colors(visible)!=edge) set_bkg_palette(2,1,edge);
            if (road_ink==INK_HAZARD || roadside_colors(visible)!=side) set_bkg_palette(6,1,side);
        }
        uint8_t next_welcome=welcome_page[page];
        if (lot_tone!=frontage_tone) {
            set_bkg_palette(1,1,lot_tone==2u ? brick_colors : lot_tone ? building_colors : road_colors+4);
            frontage_tone=lot_tone;
        }
        if (welcome_display!=next_welcome) road_welcome_palette(next_welcome);
        road_ink=INK_NONE;
        if (next_hazard) {
            active_road_paint=&hazard_paint[page];
            road_ink=INK_HAZARD;
        } else if (view>=ROAD_APPROACH && view<ROAD_RIFT && *accents[page]) road_ink=INK_TURN;
        pan_origin=next_origin;
        // A lot can move while the player is standing on a rift. Repainting
        // the same lip does not restart its continuous exposure on the LCD.
        if (visible!=view) visible_since=sys_time;
        visible=view;
        stage=0;
    }
    VBK_REG=0;
    if (hud_dirty && LY_REG >= 144u && LY_REG < 152u) {
        road_dma(CURRENT_BANK,hud,page ? 0x9c00u : 0x9800u,3u);
        hud_dirty=0;
    }
    // Latch the ink with the glyphs. A VBlank spent streaming the
    // next page must never light up TURN AHEAD one frame before TAP.
    if (!hud_dirty && notice_alert != hud_alert) {
        palette_color_t ink=hud_alert==NOTICE_WAIT ? road_colors[SCORE_PALETTE*4u+NOTICE_INK] :
            hud_alert==NOTICE_ACTION ? notice_alert_color : road_colors[NOTICE_PALETTE*4u+NOTICE_INK];
        set_bkg_palette_entry(NOTICE_PALETTE,NOTICE_INK,ink);
        notice_alert=hud_alert;
    }
    if (storm_light != shown_light) {
        shown_light=storm_light;
        set_bkg_palette(0,1,shown_light ? storm_sky[shown_light-1] : road_colors);
    }
}

static void maps(const RoadFrame *f, uint8_t page_bank) {
    const uint8_t *strip = fh_sky_routes + (uint16_t)scene*560u;
    const uint8_t *ground = f->bytes + f->tile_bytes;
    next_origin=255u;
    uint8_t welcome=view>=ROAD_LANDMARK && view<SPLIT_VIEW;
    if (welcome) {
        const uint8_t *attrs=ground+(page_bank ? 2u : 1u)*MAP_SIZE;
        ground_ids=ground+SKY_MAP_SIZE;
        ground_attrs=attrs+SKY_MAP_SIZE;
        // The arch never crosses line 40. Only the bottom two rows need
        // the district-specific cutout mask, even on the first sign pose.
        if (scene!=cached_scene || sky_shift!=cached_origin || cached_width!=20u)
            copy_sky_strip(strip,sky_shift,20u,buffer,5u);
        copy_from_rom(f->bank,ground+160u,buffer+160u,64u);
        copy_from_rom(f->bank,attrs+160u,buffer+MAP_SIZE+160u,64u);
        cached_scene=255u;
        restore_sky_behind_lot(strip+200u,sky_shift,buffer+160u);
    } else {
        if (mirror) ground += 3u*ROAD_MAP_SIZE;
        uint8_t origin=sky_shift;
        uint8_t width=20u;
        if (view>=ROAD_APPROACH && view<ROAD_RIFT) {
            // Leave most of the spare 12 columns ahead of the turn. The
            // previous page covers the approach while this page streams.
            origin=(scene&1u) ? sky_shift : (sky_shift>12u ? sky_shift-12u : 0u);
            if (origin>8u) origin=8u;
            next_origin=origin*8u;
            width=32u;
        }
        if (scene!=cached_scene || origin!=cached_origin || width!=cached_width) {
            copy_sky_strip(strip,origin,width,buffer,7u);
            cached_scene=scene;
            cached_origin=origin;
            cached_width=width;
        } else if (lot_count) {
            // Only the bottom two sky rows can carry the previous roof.
            copy_sky_strip(strip+5u*40u,origin,width,buffer+5u*32u,2u);
        }
        ground_ids=ground;
        ground_attrs=ground+(page_bank ? 2u : 1u)*ROAD_MAP_SIZE;
    }
    uint8_t roof=lot_pose || welcome;
    if (scene!=page_scene[page_bank] || next_origin!=page_shift[page_bank]) {
        map_start=0;
        memcpy(buffer,hud,HUD_FAR);
        memcpy(buffer+32u,hud+32u,HUD_FAR);
        memset(buffer+MAP_SIZE,SCORE_PALETTE|8u,HUD_FAR);
        memset(buffer+MAP_SIZE+32u,NOTICE_PALETTE|8u,HUD_FAR);
    } else {
        map_start=(roof || page_roof[page_bank]) ? 160u : SKY_MAP_SIZE;
    }
    page_scene[page_bank]=scene;
    page_shift[page_bank]=next_origin;
    page_roof[page_bank]=roof;
}

uint8_t tape_progress;

void road_hud(const char *score, const char *notice, uint8_t alert) BANKED {
    static uint8_t tape;
    // Keep the score and multiplier anchored in the same two fields.
    if (!hud) {
        buffer=(uint8_t*)(((uint16_t)dma_storage+31u)&0xffe0u);
        hud=buffer+MAP_PAIR;
        ui_tiles(hud,score,FONT_FIRST);
        tape=FONT_FIRST+glyph_id('@');
    } else {
        for (uint8_t i=6;i<14;++i) hud[i]=score[i]-'0'+FONT_FIRST+1u;
        hud[19]=score[19]-'0'+FONT_FIRST+1u;
    }
    // Fill the existing gap. A full line briefly turns all three gold,
    // including at x5. The action prompt keeps its own row.
    uint8_t count=line_flash ? 3u : tape_progress;
    hud[15]=count ? tape : FONT_FIRST;
    hud[16]=count>=2u ? tape : FONT_FIRST;
    hud[17]=count==3u ? tape : FONT_FIRST;
    hud_alert=alert;
    hud_dirty=1;
    if (!notice) return;
    uint8_t *line=hud+32u;
    for (uint8_t i=0;i<20u;++i) {
        char ch=*notice;
        if (!ch) { memset(line,FONT_FIRST,20u-i); break; }
        ++notice;
        uint8_t glyph=0;
        if (ch>='A' && ch<='Z') glyph=ch-'A'+11u;
        else if (ch>='0' && ch<='9') glyph=ch-'0'+1u;
        else if (ch!=' ') glyph=glyph_id(ch);
        *line++=FONT_FIRST+glyph;
    }
}

// The packed road tile blocks begin on 16-byte boundaries.
static void upload_road_tiles(uint8_t bank,const uint8_t *src,uint8_t *dst,uint16_t size) {
    while (size) {
        uint16_t count=size>2048u ? 2048u : size;
        road_dma(bank,src,(uint16_t)dst,0x80u | ((count>>4)-1u));
        src+=count;
        dst+=count;
        size-=count;
    }
}

// The sky and shared pavement patterns sit above unsigned title tiles.
void road_preload(void) BANKED {
    VBK_REG=0;
    upload_road_tiles(BANK(fh_ground_cache),fh_ground_cache,(uint8_t*)0x9480u,SHARED_GROUND_COUNT*16u);
    upload_road_tiles(BANK(fh_panorama),fh_panorama,(uint8_t*)0x9100u,896u);
    VBK_REG=1;
    upload_road_tiles(BANK(fh_panorama),fh_panorama+896u,(uint8_t*)0x9100u,1792u);
    VBK_REG=0;
}

void road_init(uint8_t district, int8_t direction) BANKED {
    buffer=(uint8_t*)(((uint16_t)dma_storage+31u)&0xffe0u);
    ink_oam[0]=(OAM_item_t*)(((uint16_t)oam_storage+255u)&0xff00u);
    ink_oam[1]=ink_oam[0]+64;
    spare_oam=ink_oam[1]+64;
    accents[0]=accents[1]=0;
    page=stage=view=visible=mirror=0;
    floor_view=patch.count=lot_pose=lot_count=lot_tone=frontage_tone=0;
    cached_scene=page_scene[0]=page_scene[1]=255u;
    frozen_rift=0;
    scene = last_scene = district*2u+(direction>0);
    sky_shift = direction>0 ? 0u : 20u;
    LCDC_REG &= ~(LCDCF_BG8000|LCDCF_BG9C00);
    shown_light=0;

    notice_alert=NOTICE_NORMAL;
    VBK_REG=0;
    upload_road_tiles(frames[0].bank,frames[0].bytes,(uint8_t*)0x8800u,frames[0].tile_bytes);
    maps(&frames[0],0);
    road_dma(CURRENT_BANK,buffer,0x9800u,0x80u | (SKY_MAP_SIZE/16u-1u));
    road_dma(frames[0].bank,ground_ids,0x9800u+SKY_MAP_SIZE,0x80u | (ROAD_MAP_SIZE/16u-1u));
    VBK_REG=1;
    road_dma(CURRENT_BANK,buffer+MAP_SIZE,0x9800u,0x80u | (SKY_MAP_SIZE/16u-1u));
    road_dma(frames[0].bank,ground_attrs,0x9800u+SKY_MAP_SIZE,0x80u | (ROAD_MAP_SIZE/16u-1u));
    VBK_REG=0;
    ui_font();
}

void road_reveal(void) BANKED {
    vsync();
    set_bkg_palette(0,8,road_colors);
    road_raster_on();
    SHOW_SPRITES;
}

static uint16_t rift_frame(const Event *rift, uint8_t delta) {
    uint8_t length=rift->rift_length;
    if (rift->lanes==ALL_LANES) {
        uint16_t first=length==1u ? ROAD_RIFT : ROAD_LONG_RIFT+(length-2u)*FULL_RIFT_POSES;
        return first+full_pose[delta];
    }
    uint8_t layout=(length-1u)*2u + (rift->lanes & RIGHT_LANE ? 1u : 0u);
    return ROAD_PARTIAL_RIFT+(uint16_t)layout*PARTIAL_POSES+partial_pose[delta];
}

uint8_t road_lip_shown(const Event *rift, int16_t snapped, uint8_t frames) BANKED {
    uint16_t lip=rift->kind==SPLIT ? split_view(rift->lanes,snapped) :
                 rift_frame(rift,(uint8_t)(156-snapped));
    return visible==lip &&
           (uint16_t)(sys_time-visible_since)>=frames;
}

void road_freeze_rift(const Event *rift, int16_t ahead, uint8_t left, uint8_t *edge) BANKED {
    if (rift->kind==SPLIT) {
        frozen_rift=split_view(rift->lanes,ahead);
        frozen_floor=(144u-(uint8_t)ahead)%36u;
        split_edge(frozen_rift,left,edge);
        return;
    }
    // Contact is inside a lip, at most twelve units either side of center.
    // Round once so the picture and its clipping mask select the same native pose.
    uint8_t row=(uint8_t)(ahead+14)>>2;
    uint8_t delta=168u-row*4u;
    uint8_t width=rift->lanes==ALL_LANES ? 0u : (rift->lanes & RIGHT_LANE ? 2u : 1u);
    uint8_t shape=(rift->rift_length-1u)*3u+width;
    uint16_t start=((uint16_t)shape*7u+row)*160u+left;
    frozen_rift=rift_frame(rift,delta);
    copy_from_rom(BANK(rift_near_edges),rift_near_edges+start,edge,32u);
}

uint8_t road_fall_ready(void) BANKED { return visible==frozen_rift; }

// The junction begins 21 travel units before the origin of the baked
// straight, with a road repeat of 36. Enter on the nearest matching stripe
// and ease the residual out before the turn. Never shift the input clock.
static uint8_t approach_pose(uint8_t ahead, uint8_t phase) {
    if (ahead>24u) {
        uint16_t delta=8u*36u+18u-21u-ahead-phase;
        if (delta>=144u) delta-=144u;
        if (delta>=72u) delta-=72u;
        if (delta>=36u) delta-=36u;
        int16_t error=(int16_t)delta-18;
        if (ahead<120u) error=error*(ahead-24)/96;
        ahead+=error;
        if (ahead>TURN_LEAD) ahead=TURN_LEAD;
    }
    return APPROACH_LAST-((uint16_t)ahead*2u+2u)/5u;
}

void road_draw(uint8_t district, int8_t direction, int16_t turn_ahead,
               uint8_t arc_step, uint8_t phase, const Event *hazard, int16_t ahead,
               uint8_t landmark, uint8_t landmark_age) BANKED {
    const RoadFrame *f;
    // A falling pose takes the early VBlank transfer. Once the HUD has been
    // scanned, update its two tile rows during four HBlanks on the frozen map.
    if (frozen_rift && visible==frozen_rift) {
        // A jump can end on the lip already on screen. Keep that exact
        // page, even if a later floor or frontage was waiting to swap.
        // Compose its actors again so stale tapes cannot follow the fall.
        stage=0;
        if (hud_dirty && LY_REG>=16u && LY_REG<140u) {
            VBK_REG=0;
            road_dma(CURRENT_BANK,hud,page ? 0x9c00u : 0x9800u,0x83u);
            hud_dirty=0;
        }
        compose_ink(page);
        return;
    }
    if (stage) compose_ink(page^1u);
    if (!stage) {
        uint16_t choice = phase;
        uint8_t flip = 0;
        uint8_t next_scene = district*2u+(direction>0);
        uint8_t angle = 0;
        if (frozen_rift) {
            choice=frozen_rift;
            if (choice>=SPLIT_VIEW) phase=frozen_floor;
        } else if (arc_step) {
            uint8_t travel=arc_step-1u;
            choice = ROAD_TURN + travel;
            flip = direction > 0;
            angle = ((uint16_t)travel*20u + TURN_ARC_LENGTH/2u) / TURN_ARC_LENGTH;
        } else if (hazard && hazard->kind==SPLIT) {
            if (ahead<=SPLIT_FAR && ahead>=SPLIT_LAST)
                choice=split_view(hazard->lanes,ahead);
        } else if (hazard && ahead <= 156 && ahead >= -20) {
            uint8_t delta = (uint8_t)(156-ahead);
            if (hazard->kind==TEAR) {
                choice=rift_frame(hazard,delta);
            } else if (hazard->lanes==ALL_LANES) {
                choice=(hazard->kind==ROOT ? ROAD_VINE : ROAD_CREEPER)+full_pose[delta];
            } else {
                // Only low vines can leave an outside lane clear.
                choice=ROAD_PARTIAL_VINE+partial_pose[delta];
                if (hazard->lanes & RIGHT_LANE) choice+=PARTIAL_POSES;
            }
        } else if (turn_ahead <= TURN_LEAD && turn_ahead >= 0) {
            choice = ROAD_APPROACH + approach_pose(turn_ahead,phase);
            flip = direction > 0;
        } else if (landmark==WELCOME_LOT) {
            choice=ROAD_LANDMARK+landmark_age/WELCOME_STEP;
        }
        uint16_t pose=0;
        if (landmark!=NO_LANDMARK && landmark!=WELCOME_LOT)
            pose=1u+(landmark-1u)*(FRONTAGE_TICKS/FRONTAGE_STEP)+landmark_age/FRONTAGE_STEP;
        // Distant obstacles have a sparse drawing cadence. Their floor
        // changes every step even while the obstacle holds the same size.
        uint16_t key=choice>=ROAD_RIFT && choice<ROAD_LANDMARK ? hazard_key(choice-ROAD_RIFT) : 0;
        patch.bank=(uint8_t)key;
        uint16_t next_floor=patch.bank || choice>=SPLIT_VIEW ? phase : choice;
        if (choice==visible && next_floor==floor_view && flip==mirror &&
            next_scene==last_scene && pose==lot_pose) {
            compose_ink(page);
            return;
        }
        floor_view=next_floor;
        lot_pose=pose;
        view=choice;
        mirror=flip;
        scene=last_scene=next_scene;
        sky_shift = direction > 0 ? angle : 20u-angle;
        f=&frames[floor_view];
        // Take a single two-refresh snapshot. Schedule the longest
        // contiguous transfer first, then build the maps while it is queued.
        page_load.sent=0;
        if (sys_time==camera_tick) {
            page_load.src=f->bytes;
            page_load.bank=f->bank;
            page_load.dest=page^1u;
            page_load.blocks=f->tile_bytes>>4;
            page_load.pending=1;
        }
        maps(f,page^1u);
        patch.count=split_bytes=cut_overflow=lot_count=lot_tone=0;
        if (pose || patch.bank || view>=SPLIT_VIEW) {
            uint8_t rows=view>=SPLIT_VIEW ? ROAD_MAP_SIZE/32u : (LOT_END-SKY_MAP_SIZE)/32u;
            copy_ground_rows(f->bank,ground_ids,buffer+SKY_MAP_SIZE,rows);
            copy_ground_rows(f->bank,ground_attrs,buffer+MAP_SIZE+SKY_MAP_SIZE,rows);
        }
        if (view>=SPLIT_VIEW) {
            split_paint(view,&patch,&hazard_paint[page^1u],buffer+SKY_MAP_SIZE,(page^1u)<<3,phase);
            // The largest cuts share the same bank-one overflow strip as
            // close obstacles. Publish those tiles only at the map flip.
            if (patch.count>CUT_TILES) {
                cut_overflow=patch.count-CUT_TILES;
                patch.count=CUT_TILES;
            }
        } else if (patch.bank) {
            patch_hazard(&patch,(key>>8)*36u+phase,buffer+SKY_MAP_SIZE,
                         &hazard_paint[page^1u],(page^1u)<<3);
        }
        if (pose) {
            --pose;
            lot_bank=frontage_banks[pose];
            lot_tone=1u+warm_lots[landmark];
            lot_count=patch_frontage(lot_bank,pose & FRONTAGE_MASK,buffer,district,&lot_patterns);
        }
        prepare_ink(page^1u);
        while (page_load.pending) {}
        offset=(uint16_t)page_load.sent<<4;
        stage=1;
        if (offset==f->tile_bytes) {
            stage=patch.count ? 2u : 3u;
            offset=patch.count ? 0 : map_start;
        }
    }
    stream(0);
    VBK_REG=0;
}
