/* The VS1053-type audio chip and the speaker amplifier behind it. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
bool sound_init(void);                              /* false: the chip does not answer */
void sound_volume(unsigned percent);
void sound_play(const uint8_t *data, uint32_t n);   /* MP3, WAV, Ogg, AAC... in pieces of any size */
void sound_finish(void);                            /* after the last piece */
void sound_beep(unsigned hz, unsigned ms);
void sound_chirp(int which);                         /* one of the Ghost's own tunes, always at half volume */
uint32_t sound_sent(void);                          /* bytes given to the chip since sound_begin() */
void sound_begin(void);
void sound_report(void);                            /* prints what the chip says */
