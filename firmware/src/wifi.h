/* Wi-Fi client. Everything here may be called from any task. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
void wifi_start(void);                                   /* radio and network services */
void wifi_join(const char *ssid, const char *pass);      /* saves it, and waits up to 90 s */
void wifi_scan(void);                                    /* prints the networks */
bool wifi_is_up(void);
bool wifi_is_stuck(void);                                /* the Wi-Fi chip hangs; only unplugging helps */
uint32_t wifi_address(void);
int wifi_signal(void);              /* dBm, 0 = not connected */                             /* 0 = not connected; bytes in network order */
void wifi_restart(void);                                 /* leaves the network properly, then restarts */
void wifi_enter_setup(void);        /* look for GHOSTLIGHT-SETUP now, so the owner's PC can hand it new Wi-Fi */
