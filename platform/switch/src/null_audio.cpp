#include "null_audio.hpp"

#include <atomic>
#include <cstddef>
#include <cstdint>

namespace hm64sw::audio {
namespace {

std::atomic<uint32_t> g_sample_rate{48000};

void queue_samples(int16_t* audio_data, size_t sample_count) {
    (void)audio_data;
    (void)sample_count;
}

size_t get_frames_remaining() {
    // Report 0 buffered frames so non-oracle headless mode never stalls on audio output.
    // In oracle mode (HM64SW_ORACLE=1), ultramodern::get_remaining_audio_bytes() uses
    // the deterministic virtual AI queue counter instead of this callback.
    return 0;
}

void set_frequency(uint32_t freq) {
    g_sample_rate.store(freq, std::memory_order_relaxed);
}

} // namespace

ultramodern::audio_callbacks_t null_audio_callbacks() {
    return ultramodern::audio_callbacks_t{
        .queue_samples = queue_samples,
        .get_frames_remaining = get_frames_remaining,
        .set_frequency = set_frequency,
    };
}

} // namespace hm64sw::audio
