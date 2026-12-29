FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential ca-certificates clang lld cmake ninja-build \
    libsdl2-dev libgtk-3-dev libcurl4-openssl-dev libfreetype-dev \
    libvulkan-dev libx11-dev mesa-vulkan-drivers xvfb xauth python3 file libasound2-plugins
