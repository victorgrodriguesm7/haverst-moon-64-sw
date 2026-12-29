#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

#include "ultramodern/ultramodern.hpp"

namespace hm64sw::threads {

// Measured thread policy for Horizon OS (Switch).
// Priorities follow Horizon OS convention: lower number = higher priority (0x18..0x3B).
struct ThreadPolicy {
    int32_t priority;
    int32_t core_id; // -2 = default core, 0..2 = explicit Horizon OS user cores
    size_t stack_size;
};

constexpr ThreadPolicy kMainThreadPolicy{0x2C, 0, 256 * 1024};
constexpr ThreadPolicy kGameThreadPolicy{0x2C, 1, 256 * 1024};
constexpr ThreadPolicy kAudioThreadPolicy{0x24, 2, 128 * 1024};
constexpr ThreadPolicy kViThreadPolicy{0x20, 2, 128 * 1024};

void configure_main_thread();
std::string get_game_thread_name(const OSThread* t);

} // namespace hm64sw::threads
