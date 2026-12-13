#include "sound_clock.h"

const uint8_t * volatile next_row;
static const uint8_t *decoration;
volatile uint8_t music_delay, tail_delay, row_ready, row_duration;
volatile uint8_t music_block;

// Bits 0..3 select the voices. Bits 4..6 change pitch without restarting
// the envelope, pulse phase or wave. Bit 7 is the title wrist cue.
void sound_strike(const uint8_t *p) OLDCALL NONBANKED __naked {
    (void)p;
    __asm
        ldhl sp,#2
        ld a,(hl+)
        ld h,(hl)
        ld l,a
        ld a,(_music_block)
        cpl
        and (hl)
        ret z
        ld b,a
        inc hl
        bit 0,b
        jr z,00801$
        bit 4,b
        jr z,00802$
        inc hl
        inc hl
        inc hl
        jr 00803$
00802$:
        ld a,(hl+)
        ldh (0x10),a
        ld a,(hl+)
        ldh (0x11),a
        ld a,(hl+)
        ldh (0x12),a
00803$:
        ld a,(hl+)
        ldh (0x13),a
        ld a,(hl+)
        ldh (0x14),a
        jr 00804$
00801$:
        ld de,#5
        add hl,de
00804$:
        bit 1,b
        jr z,00805$
        bit 5,b
        jr z,00806$
        inc hl
        inc hl
        jr 00807$
00806$:
        ld a,(hl+)
        ldh (0x16),a
        ld a,(hl+)
        ldh (0x17),a
00807$:
        ld a,(hl+)
        ldh (0x18),a
        ld a,(hl+)
        ldh (0x19),a
        jr 00808$
00805$:
        ld de,#4
        add hl,de
00808$:
        bit 2,b
        jr z,00809$
        bit 6,b
        jr z,00810$
        inc hl
        inc hl
        jr 00811$
00810$:
        ld a,(hl+)
        ldh (0x1b),a
        ld a,(hl+)
        ldh (0x1c),a
00811$:
        ld a,(hl+)
        ldh (0x1d),a
        ld a,(hl+)
        ldh (0x1e),a
        jr 00812$
00809$:
        ld de,#4
        add hl,de
00812$:
        bit 3,b
        ret z
        ld a,(hl+)
        ldh (0x20),a
        ld a,(hl+)
        ldh (0x21),a
        ld a,(hl+)
        ldh (0x22),a
        ld a,(hl)
        ldh (0x23),a
        ret
    __endasm;
}

void sound_clock(void) NONBANKED {
    if (!music_delay) return;
    if (!--music_delay) {
        if (!row_ready) {
            music_delay=1;
            return;
        }
        music_delay=row_duration;
        const uint8_t *p=next_row;
        decoration=p+18;
        tail_delay=*decoration ? 2u : 0u;
        sound_strike(p);
        row_ready=0;
    } else if (tail_delay && !--tail_delay) sound_strike(decoration);
}
