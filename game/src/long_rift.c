#pragma bank 1
#include "long_rift.h"
#include "long_rifts.h"
#include "road_patches.h"
#include <string.h>

// Both patch directories live alongside the panorama, leaving the camera
// bank for streaming. A zero bank selects an ordinary full road frame.
uint16_t hazard_key(uint16_t index) BANKED {
    const uint8_t *p=patch_index[index];
    return p[0] | ((uint16_t)p[1]<<8);
}

uint16_t split_view(uint8_t lanes, int16_t ahead) BANKED {
    return SPLIT_VIEW + ((uint16_t)lanes<<6) + split_pose[SPLIT_FAR-ahead];
}

static uint8_t shape(uint8_t lanes) {
    if (lanes==CENTER_LANE) return 1u;
    return lanes & CENTER_LANE ? 0u : 2u;
}

// Only the first two contact poses still have a near lip on screen.
void split_edge(uint16_t view, uint8_t left, uint8_t *edge) BANKED {
    uint8_t index=view & 63u;
    if (index>split_pose[SPLIT_FAR-SPLIT_LENGTH+2]) {
        memset(edge,144u,32u);
        return;
    }
    uint8_t lanes=(view-SPLIT_VIEW)>>6;
    const uint8_t *row=split_lips[2u*shape(lanes)+(index!=split_pose[SPLIT_FAR-SPLIT_LENGTH])];
    if (lanes & RIGHT_LANE) {
        for (uint8_t i=0;i<32u;++i) edge[i]=row[129u-left-i];
    } else memcpy(edge,row+left-30u,32u);
}

uint8_t split_ink, split_bytes;
const uint8_t *split_strip;

// Patch only the cut. Map bytes are packed in horizontal runs following
// the aligned patterns, palettes and foreground accent positions.
static void copy_cut(const RoadPatch *patch, uint8_t *map, uint8_t page, RoadPaint *paint, uint8_t phase) NONBANKED {
    uint8_t bank=CURRENT_BANK;
    SWITCH_ROM(patch->bank);
    const uint8_t *src=patch->patterns+((uint16_t)patch->count<<4);
    uint8_t header=41u+2u*src[40];
    memcpy(paint,src,header);
    src+=header;
    uint8_t moving=*src++;
    // Skip the variable patterns and round up to an even OBJ pair.
    split_ink=128u+SPLIT_BASE+((moving+1u)&0xfeu);
    uint8_t back=src[phase];
    if (back) {
        split_bytes=moving<<4;
        split_strip=patch->patterns-((uint16_t)back<<4);
    }
    copy_cut_spans(src+36u,map,page);
    SWITCH_ROM(bank);
}

void split_paint(uint16_t view, RoadPatch *patch, RoadPaint *paint,
                 uint8_t *map, uint8_t page, uint8_t phase) BANKED {
    uint8_t lanes=(view-SPLIT_VIEW)>>6;
    // Reflect only the fracture, never the uncovered road.
    uint8_t layout=shape(lanes);
    if (lanes & RIGHT_LANE) layout=lanes==RIGHT_LANE ? 4u : 3u;
    *patch=split_patch[(uint16_t)layout*SPLIT_POSES+(view&63u)];
    copy_cut(patch,map,page,paint,phase);
}
