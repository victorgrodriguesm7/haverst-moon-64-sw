# devkitA64 CMake toolchain wrapper for Harvest Moon 64 Switch (M2+).
# Uses the digest-pinned devkitpro/devkita64 container's Switch.cmake.

if(NOT DEFINED ENV{DEVKITPRO})
    set(ENV{DEVKITPRO} "/opt/devkitpro")
endif()

include("$ENV{DEVKITPRO}/cmake/Switch.cmake")
