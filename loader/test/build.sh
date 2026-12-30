cd "$(dirname "$0")/.."
K="C:/Program Files (x86)/Windows Kits/10"; V=10.0.22621.0; M="C:/Program Files (x86)/Microsoft Visual Studio/2019/Community/VC/Tools/MSVC/14.29.30133"
export INCLUDE="$M/include;$K/Include/$V/ucrt;$K/Include/$V/um;$K/Include/$V/shared" LIB="$M/lib/x64;$K/Lib/$V/ucrt/x64;$K/Lib/$V/um/x64"
clang -O2 -g -DHOST_TEST -D_CRT_SECURE_NO_WARNINGS -D_WINSOCK_DEPRECATED_NO_WARNINGS -Wall -Wno-unused -o test/sim.exe test/sim.c loader.c -lws2_32
