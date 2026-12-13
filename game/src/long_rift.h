#ifndef ENDLESS_LONG_RIFT_H
#define ENDLESS_LONG_RIFT_H

#include "road_copy.h"
#include "route.h"

#define PATCH_BASE 96u
#define SPLIT_BASE 84u
#define SPLIT_FAR (SPLIT_LENGTH+164)
#define SPLIT_LAST (-2)
#define SPLIT_VIEW 1024u

uint16_t hazard_key(uint16_t index) BANKED;
uint8_t rift_over(const Event *rift, int8_t offset, int8_t ahead) BANKED;
uint16_t split_view(uint8_t lanes, int16_t ahead) BANKED;
void split_edge(uint16_t view, uint8_t left, uint8_t *edge) BANKED;
// First background patterns in a cut can have an alternate source.
// Its OBJ pairs and the remaining static patterns follow in the same page.
extern uint8_t split_ink, split_bytes;
extern const uint8_t *split_strip;
void split_paint(uint16_t view, RoadPatch *patch, RoadPaint *paint,
                 uint8_t *map, uint8_t page, uint8_t phase) BANKED;

#endif
