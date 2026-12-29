#include "fs.hpp"

#include <cstdio>
#include <cstdlib>

#if !defined(_WIN32)
#include <unistd.h>
#endif

namespace hm64sw::fs {

std::filesystem::path app_root() {
#if defined(__SWITCH__)
    return std::filesystem::path("sdmc:/switch/hm64recomp");
#else
    if (const char* env_root = std::getenv("APP_FOLDER_PATH"); env_root != nullptr && env_root[0] != '\0') {
        return std::filesystem::path(env_root);
    }
    std::error_code ec;
    auto cwd = std::filesystem::current_path(ec);
    return ec ? std::filesystem::path(".") : cwd;
#endif
}

std::filesystem::path logs_dir() {
    return app_root() / "logs";
}

std::filesystem::path saves_dir() {
    return app_root() / "saves";
}

std::filesystem::path oracle_dir() {
    return app_root() / "oracle";
}

bool ensure_layout() {
    std::error_code ec;
    std::filesystem::create_directories(app_root(), ec);
    if (ec) {
        return false;
    }
    std::filesystem::create_directories(logs_dir(), ec);
    if (ec) {
        return false;
    }
    std::filesystem::create_directories(saves_dir(), ec);
    if (ec) {
        return false;
    }
#if HM64SW_ORACLE == 1
    std::filesystem::create_directories(oracle_dir(), ec);
    if (ec) {
        return false;
    }
    std::filesystem::create_directories(oracle_dir() / "traces", ec);
    if (ec) {
        return false;
    }
#endif
    return true;
}

bool write_file_atomic(const std::filesystem::path& path, const void* data, size_t size) {
    std::error_code ec;
    if (path.has_parent_path()) {
        std::filesystem::create_directories(path.parent_path(), ec);
        if (ec) {
            return false;
        }
    }

    std::filesystem::path tmp_path = path;
    tmp_path += ".tmp";

    FILE* fp = std::fopen(tmp_path.string().c_str(), "wb");
    if (fp == nullptr) {
        return false;
    }

    bool ok = (size == 0) || (std::fwrite(data, 1, size, fp) == size);
    if (ok) {
        ok = (std::fflush(fp) == 0);
    }
#if !defined(_WIN32)
    if (ok) {
        int fd = fileno(fp);
        if (fd >= 0) {
            (void)fsync(fd);
        }
    }
#endif
    if (std::fclose(fp) != 0) {
        ok = false;
    }
    if (!ok) {
        std::filesystem::remove(tmp_path, ec);
        return false;
    }

    std::filesystem::rename(tmp_path, path, ec);
    if (ec) {
        std::filesystem::remove(tmp_path, ec);
        return false;
    }
    return true;
}

} // namespace hm64sw::fs
