#include "time.hpp"

#include <chrono>
#include <thread>

#if defined(__SWITCH__)
#include <switch.h>
#endif

namespace hm64sw::time {

void sleep_ms(uint32_t ms) {
#if defined(__SWITCH__)
    svcSleepThread(static_cast<s64>(ms) * 1'000'000LL);
#else
    std::this_thread::sleep_for(std::chrono::milliseconds(ms));
#endif
}

uint64_t diagnostic_uptime_ms() {
#if defined(__SWITCH__)
    // drift-allow: wall-clock diagnostic log timestamp only, never used in simulation
    static const uint64_t start_tick = armGetSystemTick();
    // drift-allow: wall-clock diagnostic log timestamp only, never used in simulation
    uint64_t elapsed_ticks = armGetSystemTick() - start_tick;
    return armTicksToNs(elapsed_ticks) / 1'000'000ULL;
#else
    // drift-allow: wall-clock diagnostic log timestamp only, never used in simulation
    static const auto start = std::chrono::steady_clock::now();
    // drift-allow: wall-clock diagnostic log timestamp only, never used in simulation
    auto elapsed = std::chrono::steady_clock::now() - start;
    return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(elapsed).count());
#endif
}

} // namespace hm64sw::time
