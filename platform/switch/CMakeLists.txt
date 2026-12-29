cmake_minimum_required(VERSION 3.20)

project(HarvestMoon64SwitchHeadless LANGUAGES C CXX)

set(CMAKE_C_STANDARD 17)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(CMAKE_SYSTEM_NAME STREQUAL "NintendoSwitch")
    # Expose POSIX extensions (posix_memalign, fileno, setenv) in devkitA64 newlib.
    add_compile_definitions(_GNU_SOURCE)
endif()

get_filename_component(HM64SW_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
set(HM64SW_WORKTREE "${HM64SW_REPO_ROOT}/build/worktree" CACHE PATH "Path to patched HarvestMoon64Recomp worktree")
set(HM64SW_GENERATED_DIR "${HM64SW_WORKTREE}" CACHE PATH "Path containing RecompiledFuncs/, RecompiledPatches/, and rsp/n_aspMain.cpp")
set(HM64SW_ORACLE "0" CACHE STRING "Enable compile-time oracle mode (0 or 1)")
option(HM64SW_SWITCH_SIM "Build host Linux AArch64 switch-sim using the same headless platform layer" OFF)

if(NOT HM64SW_ORACLE MATCHES "^[01]$")
    message(FATAL_ERROR "HM64SW_ORACLE must be 0 or 1")
endif()

include("${CMAKE_CURRENT_SOURCE_DIR}/cmake/flags.cmake")

# Verify generated sources exist before configuring targets.
file(GLOB FUNC_C_SOURCES CONFIGURE_DEPENDS "${HM64SW_GENERATED_DIR}/RecompiledFuncs/*.c")
file(GLOB FUNC_CXX_SOURCES CONFIGURE_DEPENDS "${HM64SW_GENERATED_DIR}/RecompiledFuncs/*.cpp")
list(SORT FUNC_C_SOURCES)
list(SORT FUNC_CXX_SOURCES)
if(NOT FUNC_C_SOURCES AND NOT FUNC_CXX_SOURCES)
    message(FATAL_ERROR "No generated files found in ${HM64SW_GENERATED_DIR}/RecompiledFuncs/")
endif()

set(PATCHES_C "${HM64SW_GENERATED_DIR}/RecompiledPatches/patches.c")
set(PATCHES_BIN_C "${HM64SW_GENERATED_DIR}/RecompiledPatches/patches_bin.c")
set(RSP_ASPMAIN_CPP "${HM64SW_GENERATED_DIR}/rsp/n_aspMain.cpp")
foreach(req_file IN LISTS PATCHES_C PATCHES_BIN_C RSP_ASPMAIN_CPP)
    if(NOT EXISTS "${req_file}")
        message(FATAL_ERROR "Missing generated file: ${req_file}")
    endif()
endforeach()

# Disable LiveRecomp JIT on Switch and switch-sim (Horizon OS has no RWX mod JIT in M2).
set(HM64SW_DISABLE_LIVE_RECOMP ON CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF)

add_subdirectory("${HM64SW_WORKTREE}/lib/N64ModernRuntime" "${CMAKE_CURRENT_BINARY_DIR}/N64ModernRuntime")

# Apply mandatory anti-drift and reproducibility flags to runtime targets.
hm64sw_apply_repro_flags(ultramodern "${HM64SW_WORKTREE}" "${HM64SW_REPO_ROOT}" "${CMAKE_BINARY_DIR}")
hm64sw_apply_repro_flags(librecomp "${HM64SW_WORKTREE}" "${HM64SW_REPO_ROOT}" "${CMAKE_BINARY_DIR}")

# RecompiledFuncs - primary N64Recomp output (unmodified generated C/C++)
add_library(RecompiledFuncs STATIC ${FUNC_C_SOURCES} ${FUNC_CXX_SOURCES})
hm64sw_apply_repro_flags(RecompiledFuncs "${HM64SW_WORKTREE}" "${HM64SW_REPO_ROOT}" "${CMAKE_BINARY_DIR}")
target_compile_options(RecompiledFuncs PRIVATE
    -Wno-unused-variable
    -Wno-implicit-function-declaration
)
target_include_directories(RecompiledFuncs PRIVATE
    "${HM64SW_WORKTREE}/include"
    "${HM64SW_GENERATED_DIR}/RecompiledFuncs"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/ultramodern/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/librecomp/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/N64Recomp/include"
)

# PatchesLib - recompiled upstream game patches
add_library(PatchesLib STATIC "${PATCHES_C}" "${PATCHES_BIN_C}")
hm64sw_apply_repro_flags(PatchesLib "${HM64SW_WORKTREE}" "${HM64SW_REPO_ROOT}" "${CMAKE_BINARY_DIR}")
target_compile_options(PatchesLib PRIVATE
    -Wno-unused-variable
    -Wno-implicit-function-declaration
)
target_include_directories(PatchesLib PRIVATE
    "${HM64SW_WORKTREE}/include"
    "${HM64SW_GENERATED_DIR}/RecompiledPatches"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/ultramodern/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/librecomp/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/N64Recomp/include"
)

# Main headless executable
set(HEADLESS_SOURCES
    "${CMAKE_CURRENT_SOURCE_DIR}/src/main.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/threads.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/time.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/fs.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/log.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/null_renderer.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/null_audio.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/headless_recomp_api.cpp"

    "${HM64SW_WORKTREE}/src/main/register_overlays.cpp"
    "${HM64SW_WORKTREE}/src/main/register_patches.cpp"
    "${HM64SW_WORKTREE}/src/game/recomp_extension_api.cpp"
    "${HM64SW_WORKTREE}/src/game/recomp_data_api.cpp"
    "${HM64SW_WORKTREE}/src/game/rom_decompression.cpp"
    "${HM64SW_WORKTREE}/src/game/unknown_symbols.cpp"
    "${RSP_ASPMAIN_CPP}"
)

if(HM64SW_ORACLE STREQUAL "1")
    list(APPEND HEADLESS_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/oracle_device.cpp")
endif()

add_executable(hm64recomp_headless ${HEADLESS_SOURCES})
hm64sw_apply_repro_flags(hm64recomp_headless "${HM64SW_WORKTREE}" "${HM64SW_REPO_ROOT}" "${CMAKE_BINARY_DIR}")
target_compile_options(hm64recomp_headless PRIVATE -fms-extensions)
target_compile_definitions(hm64recomp_headless PRIVATE HM64SW_ORACLE=${HM64SW_ORACLE})

if(HM64SW_SWITCH_SIM)
    target_compile_definitions(hm64recomp_headless PRIVATE HM64SW_SWITCH_SIM=1)
endif()

target_include_directories(hm64recomp_headless PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/src"
    "${CMAKE_CURRENT_SOURCE_DIR}/include"
    "${HM64SW_WORKTREE}/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/N64Recomp/include"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/thirdparty"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/thirdparty/sse2neon"
    "${HM64SW_WORKTREE}/lib/N64ModernRuntime/thirdparty/xxHash"
    "${HM64SW_WORKTREE}/lib/SlotMap"
)

target_link_libraries(hm64recomp_headless PRIVATE
    PatchesLib
    RecompiledFuncs
    librecomp
    ultramodern
)

if(CMAKE_SYSTEM_NAME STREQUAL "NintendoSwitch")
    # Deterministic linker output + allow PatchesLib (linked first) to override
    # RecompiledFuncs symbols under GCC (where RECOMP_FUNC uses noipa without weak).
    target_link_options(hm64recomp_headless PRIVATE
        -Wl,--build-id=none
        -Wl,--allow-multiple-definition
    )
    set(HM64SW_NRO_NAME "hm64recomp_headless")
    if(HM64SW_ORACLE STREQUAL "1")
        set(HM64SW_NRO_TITLE "HM64SW Oracle (M2)")
    else()
        set(HM64SW_NRO_TITLE "HM64SW Headless (M2)")
    endif()

    nx_generate_nacp(hm64recomp_headless.nacp
        NAME "${HM64SW_NRO_TITLE}"
        AUTHOR "HM64SW"
        VERSION "0.2.0"
    )
    nx_create_nro(hm64recomp_headless
        NACP hm64recomp_headless.nacp
    )
else()
    set(CMAKE_THREAD_PREFER_PTHREAD TRUE)
    set(THREADS_PREFER_PTHREAD_FLAG TRUE)
    find_package(Threads REQUIRED)
    target_link_libraries(hm64recomp_headless PRIVATE Threads::Threads ${CMAKE_DL_LIBS} -latomic)
endif()
