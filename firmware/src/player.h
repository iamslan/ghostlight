/* Plays sound from http:// addresses: MP3, AAC, Ogg Vorbis, WAV. An announcement
 * pauses the music, speaks, and the music goes on. */
#pragma once
#include <stdbool.h>
typedef enum { PLAYER_IDLE = 1, PLAYER_PLAYING, PLAYER_PAUSED, PLAYER_ANNOUNCING } player_state_t;
void player_start(void);
bool player_play(const char *url, bool announcement);   /* false: address too long, or no sound chip */
void player_stop(void);
void player_pause(bool pause);
void player_volume(unsigned percent);                   /* remembered after a restart */
void player_mute(bool mute);
bool player_muted(void);
player_state_t player_state(void);
void player_beep(unsigned hz, unsigned ms);
void player_report(void);
