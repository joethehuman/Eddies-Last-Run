#pragma bank 3
#include "long_rift.h"
#include "rift_support.h"

// The short chasms retain the hand-painted boot contact, including their
// jagged shoulders. Only query this table inside the 12-unit contact zone.
uint8_t rift_over(const Event *rift, int8_t offset, int8_t ahead) BANKED {
    uint8_t layout=(rift->rift_length-1u)*3u + (rift->lanes==ALL_LANES ? 0u :
                   (rift->lanes & RIGHT_LANE ? 2u : 1u));
    const RiftContact *lip=&rift_support[layout][offset+34];
    return ahead<=lip->near && ahead>=lip->far;
}
