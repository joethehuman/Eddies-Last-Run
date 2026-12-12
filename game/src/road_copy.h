#ifndef FOREST_HILLS_ROAD_COPY_H
#define FOREST_HILLS_ROAD_COPY_H

#include <gb/gb.h>
#include <gb/cgb.h>

enum NoticeInk { NOTICE_NORMAL, NOTICE_ACTION, NOTICE_WAIT };
enum RoadInk { INK_NONE, INK_HAZARD, INK_TURN };
typedef struct {
    palette_color_t bg[16], obj[4];
    uint8_t count, positions[46];
} RoadPaint;
typedef struct {
    const uint8_t *patterns;
    uint8_t bank, count;
} RoadPatch;
void patch_hazard(RoadPatch *patch, uint16_t index, uint8_t *map,
                  RoadPaint *paint, uint8_t page) NONBANKED;
extern const RoadPaint *active_road_paint;
extern volatile uint8_t road_ink, welcome_display, notice_alert;
#define LINE_GLOW 19u
extern volatile uint8_t line_flash;
void road_save_actor_colors(const palette_color_t *colors) NONBANKED;
void road_welcome_palette(uint8_t active) NONBANKED;
extern uint8_t roadside_slot, runner_slots;
void road_bolt_color(const palette_color_t *colors) NONBANKED;
void road_refresh_objects(void);
// Publish the request last. The VBlank handler clears it after the copy.
typedef struct {
    const uint8_t *src;
    uint8_t bank, dest, blocks;
    volatile uint8_t pending, sent;
} PageLoad;
extern PageLoad page_load;
void road_raster_on(void);
void road_raster_off(void);
void road_raster_pause(void);
void road_raster_resume(void);
void road_pan_unfreeze(void);
extern volatile uint8_t pan_origin, pan_target;
void road_start_pan(int8_t direction, uint16_t pace, uint8_t length);
void copy_cut_spans(const uint8_t *src, uint8_t *map, uint8_t page) OLDCALL;
void copy_ground_rows(uint8_t bank, const uint8_t *src, uint8_t *dst, uint8_t rows) NONBANKED;
void copy_from_rom(uint8_t bank, const uint8_t *src, uint8_t *dst, uint16_t len) NONBANKED;
void road_dma(uint8_t bank, const uint8_t *source, uint16_t target, uint8_t control) NONBANKED;
void copy_sky_strip(const uint8_t *strip, uint8_t offset, uint8_t width, uint8_t *buffer, uint8_t rows) NONBANKED;

uint8_t patch_frontage(uint8_t bank, uint8_t slot, uint8_t *buffer,
                       uint8_t district, const uint8_t **patterns) NONBANKED;
void restore_sky_behind_lot(const uint8_t *strip, uint8_t offset, uint8_t *buffer) NONBANKED;

#endif
