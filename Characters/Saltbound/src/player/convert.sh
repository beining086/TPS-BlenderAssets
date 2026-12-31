#!/bin/sh
# Package viewport mips. The 4096x4096 UE source maps are left untouched.
set -eu
mkdir -p work/player
for pass in BaseColor Normal ORM; do
    case "$pass" in
        BaseColor) res=3072; quality=95;;
        Normal) res=2048; quality=96;;
        ORM) res=2048; quality=91;;
    esac
    src="UE5/Textures/T_Saltbound_${pass}.png"
    out="work/player/${pass}.webp"
    if [ ! -s "$out" ] || [ "$src" -nt "$out" ]; then
        ffmpeg -loglevel error -threads 1 -i "$src" -filter_threads 1 -vf "scale=$res:$res:flags=lanczos" -c:v libwebp -threads 1 -quality "$quality" -compression_level 5 -y "$out"
    fi
done
