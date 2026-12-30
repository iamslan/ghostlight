/* Home Assistant support: the Ghost speaks the ESPHome device protocol (port 6053), so
 * Home Assistant finds it by itself and shows a speaker and three lights. */
#pragma once
#define ESPHOME_PORT 6053
void esphome_start(const char *version, const unsigned char mac[6]);
