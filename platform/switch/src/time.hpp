#pragma once

#include <cstdint>

namespace hm64sw::time {

// Non-simulation wall-clock sleep for UI/idle polling loops only.
// Simulation time is strictly driven by ultramodern VI/count semantics.
void sleep_ms(uint32_t ms);

// Monotonic elapsed milliseconds for diagnostic log timestamps only (never simulation).
uint64_t diagnostic_uptime_ms();

} // namespace hm64sw::time
