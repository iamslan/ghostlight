# Builds start.bin (needs GHOST_GCC, see firmware/README or local.env)
cd "$(dirname "$0")"; B="$GHOST_GCC/bin/arm-none-eabi"; mkdir -p build
"$B-gcc" -std=gnu99 -mcpu=cortex-m4 -mthumb -Os -ffreestanding -Wall -Wextra -Werror -nostdlib \
  -Wl,-T,start.ld -Wl,--build-id=none -Wl,-e,start -o build/start.elf start.c && "$B-objcopy" -O binary build/start.elf start.bin
