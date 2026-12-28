# devkitPro 20260219 OCI index, with linux/amd64 and linux/arm64 images.
# https://hub.docker.com/r/devkitpro/devkita64/tags?name=20260219
FROM devkitpro/devkita64:20260219@sha256:1fc388c3a0d34bd2045a6dadcb1020e069d5f876a187fd705de14b4440c00282

# The base already contains switch-dev and switch-portlibs.
RUN dkp-pacman -Q \
    devkitA64 \
    devkita64-gcc \
    devkita64-newlib \
    libnx \
    switch-sdl2 \
    switch-freetype \
    switch-zlib \
    switch-mesa \
    switch-libdrm_nouveau \
    switch-bzip2 \
    switch-libpng \
    switch-curl

WORKDIR /workspace
