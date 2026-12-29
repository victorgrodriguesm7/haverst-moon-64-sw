#pragma once

#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <string>

namespace hm64sw::fs {

// Base data directory:
//   - On Switch: sdmc:/switch/hm64recomp
//   - On switch-sim (host): APP_FOLDER_PATH env var, or current working directory
std::filesystem::path app_root();
std::filesystem::path logs_dir();
std::filesystem::path saves_dir();
std::filesystem::path oracle_dir();

// Ensures the directory tree exists. Returns true on success.
bool ensure_layout();

// Atomic file write: writes to <path>.tmp, flushes/fsyncs, and renames over <path>.
bool write_file_atomic(const std::filesystem::path& path, const void* data, size_t size);

} // namespace hm64sw::fs
