#include <gb/gb.h>
#include <stdint.h>
#include "save.h"
#include "ui.h"

#define SAVE_SIGNATURE 0xE7u
#define SAVE_SIZE 7u

static volatile uint8_t *const sram = (volatile uint8_t *)0xa000u;
static uint8_t previous_slot;

static uint16_t checksum(uint32_t score) {
    return (uint16_t)score ^ ((uint16_t)(score>>16) * 109u) ^ 0x4d5eu;
}

static uint32_t read_slot(volatile uint8_t *slot) {
    if (slot[0] != SAVE_SIGNATURE) return 0;
    uint32_t value = 0;
    for (uint8_t i = 4; i; --i) value = (value<<8) | slot[i];
    uint16_t check = slot[5] | ((uint16_t)slot[6]<<8);
    return value <= SCORE_MAX && checksum(value) == check ? value : 0;
}

uint32_t load_record(void) {
    ENABLE_RAM;
    SWITCH_RAM(0);
    uint32_t a = read_slot(sram);
    uint32_t b = read_slot(sram+SAVE_SIZE);
    DISABLE_RAM;
    previous_slot = b > a;
    return previous_slot ? b : a;
}

void store_record(uint32_t score) {
    uint16_t check = checksum(score);
    previous_slot ^= 1u;
    volatile uint8_t *slot = sram+previous_slot*SAVE_SIZE;
    ENABLE_RAM;
    SWITCH_RAM(0);
    // Leave the earlier record intact until the new slot has been committed.
    slot[0] = 0;
    for (uint8_t i = 1; i <= 4; ++i) {
        slot[i] = (uint8_t)score;
        score >>= 8;
    }
    slot[5] = (uint8_t)check;
    slot[6] = (uint8_t)(check>>8);
    slot[0] = SAVE_SIGNATURE;
    DISABLE_RAM;
}
