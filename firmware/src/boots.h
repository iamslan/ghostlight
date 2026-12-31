/* Counts quick power-ons. The slide switch cuts the power, so nothing in RAM survives it:
 * the count lives in one spare flash sector, which is blank whenever the Ghost ran a while. */
#pragma once
#include <stdbool.h>
#define BOOTS_FOR_SETUP 3       /* slide off and on three times */
#define BOOTS_FOR_KEY   6       /* six times: the owner lost the key */
#define BOOTS_CALM_MS   8000    /* a start that lasts this long is not part of the gesture */
unsigned boots_count(void);     /* once, at the start: how many quick starts in a row, this one included */
void boots_calm(void);          /* once, after BOOTS_CALM_MS */
