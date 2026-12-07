#include "road_copy.h"
#include <string.h>

BANKREF_EXTERN(fh_sky_routes)

// These copies execute in the fixed bank while the source art bank is mapped.
void copy_from_rom(uint8_t bank, const uint8_t *src, uint8_t *dst, uint16_t len) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    SWITCH_ROM(bank);
    memcpy(dst,src,len);
    SWITCH_ROM(saved);
}

void copy_sky_strip(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    uint8_t *ids=buffer;
    uint8_t *attrs=buffer+576;
    SWITCH_ROM(BANK(fh_sky_routes));
    strip+=offset;
    for(uint8_t y=0;y!=7;++y) {
        memcpy(ids,strip,20);
        memcpy(attrs,strip+280,20);
        strip+=40;
        ids+=32;
        attrs+=32;
    }
    SWITCH_ROM(saved);
}

// Sparse sky replacement lets a moving lot appear along a different street.
// The unused CGB attribute bit 4 marks cells untouched by the projected prop.
void restore_sky_behind_lot(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED {
    uint8_t saved=CURRENT_BANK;
    uint8_t *ids=buffer;
    uint8_t *attrs=buffer+576;
    SWITCH_ROM(BANK(fh_sky_routes));
    strip+=offset;
    for(uint8_t y=0;y!=7;++y) {
        for(uint8_t x=0;x!=20;++x) {
            if(attrs[x]&16) {
                ids[x]=strip[x];
                attrs[x]=strip[280+x];
            }
        }
        strip+=40;
        ids+=32;
        attrs+=32;
    }
    SWITCH_ROM(saved);
}
