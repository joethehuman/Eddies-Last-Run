#ifndef ENDLESS_UI_H
#define ENDLESS_UI_H
#include <gb/gb.h>

#define FONT_FIRST 78u
#define DEDICATION_FIRST_TILE 192u
#define SCORE_MAX 99999999ul
enum Screen { TITLE, GUIDE, RUNNING, PAUSED, CAUGHT, OPENING };
enum RunEnd { END_BATS, END_TURN, END_RIFT, END_QUIT };

uint8_t glyph_id(char ch);
void ui_upload_tiles(uint16_t first,uint8_t count,const uint8_t *source);
void screen_off(void);
void ui_font(void) BANKED;
void ui_dedication(void) BANKED;
void ui_prepare_title(uint32_t best) BANKED;
void ui_opening(volatile uint8_t *presses) BANKED;
void ui_reveal_title(void) BANKED;
void ui_prepare_strum(uint32_t best) BANKED;
void ui_title(uint32_t best) BANKED;
void ui_title_frame(void) BANKED;
void ui_guide(void) BANKED;
void ui_record_frame(void) BANKED;
void ui_results(uint32_t score, uint32_t best, uint8_t record, uint8_t reason) BANKED;
void ui_pause(uint32_t score, uint8_t rate) BANKED;
void ui_resume(void) BANKED;
void score_digits(char *out, uint32_t value);
void ui_tiles(uint8_t *tiles, const char *line, uint8_t first);

#endif
