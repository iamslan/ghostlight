# Runs every PC test (Windows: needs clang, the Windows SDK and ffmpeg). The Ghost is not touched.
cd "$(dirname "$0")"
K="C:/Program Files (x86)/Windows Kits/10"; V=$(ls "$K/Include" | tail -1); M=$(ls -d "C:/Program Files"*/"Microsoft Visual Studio"/*/*/VC/Tools/MSVC/* | tail -1)
export INCLUDE="$M/include;$K/Include/$V/ucrt;$K/Include/$V/um;$K/Include/$V/shared" LIB="$M/lib/x64;$K/Lib/$V/ucrt/x64;$K/Lib/$V/um/x64"
C="clang -O1 -g -fsanitize=undefined -fsanitize-trap=undefined -DHOST_TEST -D_CRT_RAND_S -D_CRT_SECURE_NO_WARNINGS -I. -I../src -Wall -Wno-pointer-sign"
$C -o update_host.exe update_host.c ../src/update.c ../src/sha256.c -lws2_32 && $C -o esphome_host.exe esphome_host.c ../src/esphome.c -lws2_32 && $C -o level_host.exe level_host.c ../src/level.c && $C -o boots_host.exe boots_host.c ../src/boots.c && $C -o chirp_host.exe chirp_host.c ../src/chirp.c && $C -o auto_host.exe auto_host.c ../src/auto.c && ./auto_host.exe && ./boots_host.exe && ./chirp_host.exe || exit 1
python run.py > ../build/t1.txt 2>&1 & a=$!; python esphome_test.py > ../build/t2.txt 2>&1 & b=$!; python level_test.py "${1:-../build/media/hello.wav}" > ../build/t3.txt 2>&1 & c=$!
f=0; wait $a || f=1; wait $b || f=1; wait $c || f=1
cat ../build/t[123].txt | tr '\r' '\n' | grep -vE '^ +[0-9]+%$|^Sent|^$'; [ $f = 0 ] && echo "ALL PC TESTS PASS" || echo "SOMETHING FAILED"; exit $f
