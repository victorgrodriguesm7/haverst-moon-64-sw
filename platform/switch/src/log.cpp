#include "log.hpp"

#include "time.hpp"

#include <cinttypes>
#include <cstdarg>
#include <cstdio>
#include <mutex>

#if defined(__SWITCH__)
#include <switch.h>
#endif

namespace hm64sw::log {
namespace {

std::mutex g_log_mutex;
FILE* g_log_file = nullptr;

void write_log(const char* level, const char* fmt, va_list args) {
    std::lock_guard lock{g_log_mutex};
    uint64_t ms = hm64sw::time::diagnostic_uptime_ms();

    char buffer[1024];
    std::vsnprintf(buffer, sizeof(buffer), fmt, args);

    std::fprintf(stderr, "[%08" PRIu64 "ms][%s] %s\n", ms, level, buffer);
    std::fflush(stderr);

    if (g_log_file != nullptr) {
        std::fprintf(g_log_file, "[%08" PRIu64 "ms][%s] %s\n", ms, level, buffer);
        std::fflush(g_log_file);
    }
}

} // namespace

void init(const std::filesystem::path& log_file_path) {
    std::lock_guard lock{g_log_mutex};
    if (g_log_file != nullptr) {
        std::fclose(g_log_file);
        g_log_file = nullptr;
    }
    g_log_file = std::fopen(log_file_path.string().c_str(), "w");
}

void shutdown() {
    std::lock_guard lock{g_log_mutex};
    if (g_log_file != nullptr) {
        std::fflush(g_log_file);
        std::fclose(g_log_file);
        g_log_file = nullptr;
    }
}

void info(const char* fmt, ...) {
    va_list args;
    va_start(args, fmt);
    write_log("INFO", fmt, args);
    va_end(args);
}

void warn(const char* fmt, ...) {
    va_list args;
    va_start(args, fmt);
    write_log("WARN", fmt, args);
    va_end(args);
}

void error(const char* fmt, ...) {
    va_list args;
    va_start(args, fmt);
    write_log("ERROR", fmt, args);
    va_end(args);
}

} // namespace hm64sw::log

#if defined(__SWITCH__)
// libnx crash handler: writes module-relative PC/LR/SP so crashes can be
// symbolised with `aarch64-none-elf-addr2line -e hm64recomp_headless.elf <offset>`.
extern "C" {

alignas(16) u8 __nx_exception_stack[0x8000];
u64 __nx_exception_stack_size = sizeof(__nx_exception_stack);

void __libnx_exception_handler(ThreadExceptionDump* ctx) {
    MemoryInfo mem_info{};
    u32 page_info = 0;
    u64 module_base = 0;
    if (R_SUCCEEDED(svcQueryMemory(&mem_info, &page_info, reinterpret_cast<u64>(&__libnx_exception_handler)))) {
        module_base = mem_info.addr;
    }

    FILE* fp = std::fopen("sdmc:/switch/hm64recomp/logs/crash.log", "w");
    if (fp != nullptr) {
        std::fprintf(fp, "=== HM64SW CRASH REPORT ===\n");
        std::fprintf(fp, "Exception type: 0x%08" PRIx32 "\n", ctx->error_desc);
        std::fprintf(fp, "Module base:    0x%016" PRIx64 "\n", module_base);
        std::fprintf(fp, "PC:             0x%016" PRIx64 " (offset +0x%" PRIx64 ")\n",
                     ctx->pc.x, ctx->pc.x >= module_base ? (ctx->pc.x - module_base) : 0ULL);
        std::fprintf(fp, "LR:             0x%016" PRIx64 " (offset +0x%" PRIx64 ")\n",
                     ctx->lr.x, ctx->lr.x >= module_base ? (ctx->lr.x - module_base) : 0ULL);
        std::fprintf(fp, "SP:             0x%016" PRIx64 "\n", ctx->sp.x);
        std::fprintf(fp, "FAR:            0x%016" PRIx64 "\n", ctx->far.x);
        std::fprintf(fp, "ESR:            0x%08" PRIx32 "\n", ctx->esr);
        for (int i = 0; i < 29; ++i) {
            std::fprintf(fp, "X%-2d:            0x%016" PRIx64 "\n", i, ctx->cpu_gprs[i].x);
        }
        std::fprintf(fp, "FP (X29):       0x%016" PRIx64 "\n", ctx->fp.x);
        std::fflush(fp);
        std::fclose(fp);
    }
}

} // extern "C"
#endif
