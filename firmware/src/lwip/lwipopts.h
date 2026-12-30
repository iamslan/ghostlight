/* MediaTek's lwIP settings, with room for more connections at once. */
#include_next "lwipopts.h"
#undef MEMP_NUM_NETCONN
#define MEMP_NUM_NETCONN 16
#undef MEMP_NUM_TCP_PCB
#define MEMP_NUM_TCP_PCB 14
#undef MEMP_NUM_UDP_PCB
#define MEMP_NUM_UDP_PCB 8
