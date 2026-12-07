#ifndef FOREST_HILLS_ROAD_COPY_H
#define FOREST_HILLS_ROAD_COPY_H

#include <gb/gb.h>

void copy_from_rom(uint8_t bank, const uint8_t *src, uint8_t *dst, uint16_t len) NONBANKED;
void copy_sky_strip(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED;

void restore_sky_behind_lot(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED;

#endif
