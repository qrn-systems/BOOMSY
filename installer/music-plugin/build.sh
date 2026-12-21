#!/bin/sh
# Recompile le plugin boomsymusic.dll (installateur NSIS x86-unicode).
# Nécessite mingw-w64 32 bits : apt install gcc-mingw-w64-i686
set -e
cd "$(dirname "$0")"
i686-w64-mingw32-gcc -O2 -Wall -shared -s -static-libgcc -o ../plugins/x86-unicode/boomsymusic.dll \
  boomsymusic.c -lwinmm -luxtheme -lgdi32 -Wl,--kill-at
