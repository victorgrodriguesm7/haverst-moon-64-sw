#pragma once

#include "ultramodern/ultramodern.hpp"

namespace hm64sw::audio {

// M2 Null Audio Sink: discards PCM output after RSP audio tasks complete,
// while RSP audio tasks (n_aspMain) still execute normally so audio hashes
// appear identically in O1/O3 traces.
ultramodern::audio_callbacks_t null_audio_callbacks();

} // namespace hm64sw::audio
