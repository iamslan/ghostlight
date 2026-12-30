# Needs clang, Visual Studio's 32-bit libraries and GHOST_SDK. The bootloader code keeps addresses in 32 bits, so this is a 32-bit program.
cd "$(dirname "$0")"; mkdir -p build/shim; S="${GHOST_SDK:?set GHOST_SDK}"; B=build/shim
K="C:/Program Files (x86)/Windows Kits/10"; V=$(ls "$K/Include" | tail -1); M=$(ls -d "C:/Program Files"*/"Microsoft Visual Studio"/*/*/VC/Tools/MSVC/* | tail -1)
export INCLUDE="$M/include;$K/Include/$V/ucrt;$K/Include/$V/um;$K/Include/$V/shared" LIB="$M/lib/x86;$K/Lib/$V/ucrt/x86;$K/Lib/$V/um/x86"
# this Ghost's own flash layout, as found in its dump
printf '#define LOADER_LENGTH 0x10000\n#define N9_RAMCODE_BASE 0x10000\n#define N9_RAMCODE_LENGTH 0x69000\n#define CM4_CODE_BASE 0x79000\n#define CM4_CODE_LENGTH 0x1ED000\n#define FOTA_BASE 0x266000\n#define FOTA_LENGTH 0x18A000\n' > $B/flash_map.h
printf 'int hw_uart_printf(const char *s, ...);\n' > $B/hw_uart.h; printf '#define HAL_FLASH_MODULE_ENABLED\n#define HAL_SHA_MODULE_ENABLED\n#define HAL_WDT_MODULE_ENABLED\n' > $B/hal_feature_config.h
printf '#include <stdint.h>\n#include <stdbool.h>\n#include "hal_feature_config.h"\n' > $B/hal_platform.h; printf '#define PRINT_LEVEL_INFO 0\n#define log_create_module(a,b) extern int log_dummy\n#define LOG_I(...) ((void)0)\n#define LOG_W(...) ((void)0)\n#define LOG_E(...) ((void)0)\n' > $B/syslog.h
sed 's/(VERSION_CTL->HW_CODE)/0x7687/' "$S/middleware/third_party/lzma_decoder/src/lzma_decode_interface.c" > build/lz.c
clang -m32 -O1 -w -fms-compatibility -D_CRT_SECURE_NO_WARNINGS -DMTK_FOTA_ON_7687 -DMOD_CFG_FOTA_BL_RESERVED=1 -DMOD_CFG_FOTA_DISABLE_OS -I$B "-I$S/middleware/MTK/fota/inc/internal" "-I$S/middleware/MTK/fota/inc" "-I$S/middleware/third_party/lzma_decoder/inc" "-I$S/driver/chip/inc" "-I$S/driver/chip/mt7687/inc" \
  -o build/boot_sim.exe boot_sim.c "$S/middleware/MTK/fota/src/internal/fota_internal.c" "$S/middleware/MTK/fota/src/internal/fota_config.c" build/lz.c "$S/middleware/third_party/lzma_decoder/src/lzma_decoder.c"
