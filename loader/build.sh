# Builds loader.bin with the same compiler and flags as loader 1.
cd "$(dirname "$0")"
B="${GHOST_GCC:?set GHOST_GCC to the GCC 4.8.3 folder}/bin/arm-none-eabi"
one() { "$B-gcc" -mcpu=cortex-m4 -mthumb -Os -g -ffreestanding -fno-common -Wall -Wextra -Werror -nostdlib -Wl,-T,loader.ld -Wl,--build-id=none -o "$2.elf" "$1" && "$B-objcopy" -O binary "$2.elf" "$2.bin" && "$B-nm" -u "$2.elf"; }
one "${1:-loader.c}" "${2:-loader}"
