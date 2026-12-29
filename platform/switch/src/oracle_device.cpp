#if HM64SW_ORACLE == 1

#include "oracle_device.hpp"

#include "fs.hpp"
#include "log.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

namespace hm64sw::oracle_device {
namespace {

std::string trim(std::string s) {
    while (!s.empty() && (s.back() == '\r' || s.back() == '\n' || s.back() == ' ' || s.back() == '\t')) {
        s.pop_back();
    }
    size_t start = 0;
    while (start < s.size() && (s[start] == ' ' || s[start] == '\t')) {
        ++start;
    }
    return s.substr(start);
}

} // namespace

bool configure_from_storage() {
    // If host harness (switch-sim / run_route.py) already configured env vars, respect them.
    if (const char* env_route = std::getenv("HM64SW_ORACLE_ROUTE"); env_route != nullptr && env_route[0] != '\0') {
        hm64sw::log::info("Oracle mode configured via environment: route=%s", env_route);
        return true;
    }

    const std::filesystem::path odir = hm64sw::fs::oracle_dir();
    const std::filesystem::path settings_path = odir / "settings.json";
    if (!std::filesystem::is_regular_file(settings_path)) {
        hm64sw::log::error("Oracle settings missing: %s", settings_path.string().c_str());
        return false;
    }

    // Active route selection:
    //   1. sdmc:/switch/hm64recomp/oracle/active_route.txt (contains route id, e.g. boot_to_title)
    //   2. fallback: sdmc:/switch/hm64recomp/oracle/route.json
    std::string route_id = "boot_to_title";
    std::filesystem::path route_path = odir / "route.json";
    const std::filesystem::path active_file = odir / "active_route.txt";
    if (std::filesystem::is_regular_file(active_file)) {
        std::ifstream in(active_file);
        std::string line;
        if (std::getline(in, line)) {
            line = trim(line);
            if (!line.empty()) {
                route_id = line;
                route_path = odir / "routes" / (route_id + ".route.json");
            }
        }
    } else if (!std::filesystem::is_regular_file(route_path)) {
        route_path = odir / "routes" / (route_id + ".route.json");
    }

    if (!std::filesystem::is_regular_file(route_path)) {
        hm64sw::log::error("Oracle route missing: %s", route_path.string().c_str());
        return false;
    }

    const std::filesystem::path trace_path = odir / "traces" / (route_id + ".trace.jsonl");
    std::error_code ec;
    std::filesystem::create_directories(trace_path.parent_path(), ec);

    setenv("HM64SW_ORACLE_ROUTE", route_path.string().c_str(), 1);
    setenv("HM64SW_ORACLE_SETTINGS", settings_path.string().c_str(), 1);
    setenv("HM64SW_ORACLE_TRACE", trace_path.string().c_str(), 1);

    hm64sw::log::info("On-device oracle configured: route=%s trace=%s",
                      route_path.string().c_str(), trace_path.string().c_str());
    return true;
}

} // namespace hm64sw::oracle_device

#endif
