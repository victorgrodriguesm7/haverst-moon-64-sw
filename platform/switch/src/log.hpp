#pragma once

#include <filesystem>

namespace hm64sw::log {

void init(const std::filesystem::path& log_file_path);
void shutdown();

void info(const char* fmt, ...);
void warn(const char* fmt, ...);
void error(const char* fmt, ...);

} // namespace hm64sw::log
