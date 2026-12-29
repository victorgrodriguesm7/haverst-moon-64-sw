#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "fs.hpp"
#include "log.hpp"
#include "null_audio.hpp"
#include "null_renderer.hpp"
#include "threads.hpp"

#if HM64SW_ORACLE == 1
#include "oracle_device.hpp"
#endif

#include "harvestmoon64_game.h"
#include "ovl_patches.hpp"
#include "recomp_data.h"
#include "librecomp/game.hpp"
#include "librecomp/helpers.hpp"
#include "librecomp/mods.hpp"
#include "librecomp/overlays.hpp"
#include "ultramodern/config.hpp"
#include "ultramodern/error_handling.hpp"
#include "ultramodern/renderer_context.hpp"
#include "ultramodern/ultramodern.hpp"

#if defined(__SWITCH__)
#include <switch.h>
#endif

extern RspUcodeFunc n_aspMain;
extern "C" void recomp_entrypoint(uint8_t* rdram, recomp_context* ctx);
gpr get_entrypoint_address();

extern "C" {
void recomp_get_window_resolution(uint8_t* rdram, recomp_context* ctx);
void recomp_get_target_aspect_ratio(uint8_t* rdram, recomp_context* ctx);
void recomp_get_target_framerate(uint8_t* rdram, recomp_context* ctx);
void recomp_get_music_volume(uint8_t* rdram, recomp_context* ctx);
void recomp_get_ambience_volume(uint8_t* rdram, recomp_context* ctx);
void recomp_run_ui_callbacks(uint8_t* rdram, recomp_context* ctx);
}

namespace {

const std::string kVersionString = "1.2.3";

RspUcodeFunc* get_rsp_microcode(const OSTask* task) {
    switch (task->t.type) {
        case M_AUDTASK:
            return n_aspMain;
        default:
            hm64sw::log::error("Unknown RSP task type: %" PRIu32, task->t.type);
            return nullptr;
    }
}

ultramodern::gfx_callbacks_t::gfx_data_t create_gfx() {
    return {};
}

ultramodern::renderer::WindowHandle create_window(ultramodern::gfx_callbacks_t::gfx_data_t) {
    // Non-null sentinel handle so librecomp::start() considers the window created.
    static int dummy_window_sentinel = 1;
    return reinterpret_cast<ultramodern::renderer::WindowHandle>(&dummy_window_sentinel);
}

void update_gfx(void*) {
#if defined(__SWITCH__)
    if (!appletMainLoop()) {
        ultramodern::quit();
    }
#endif
}

void poll_input() {}

bool get_input(int controller_num, uint16_t* buttons, float* x, float* y) {
    (void)controller_num;
    if (buttons != nullptr) {
        *buttons = 0;
    }
    if (x != nullptr) {
        *x = 0.0f;
    }
    if (y != nullptr) {
        *y = 0.0f;
    }
    return false;
}

void set_rumble(int controller_num, bool rumble) {
    (void)controller_num;
    (void)rumble;
}

ultramodern::input::connected_device_info_t get_connected_device_info(int controller_num) {
    if (controller_num == 0) {
        return ultramodern::input::connected_device_info_t{
            .connected_device = ultramodern::input::Device::Controller,
            .connected_pak = ultramodern::input::Pak::RumblePak,
        };
    }
    return ultramodern::input::connected_device_info_t{
        .connected_device = ultramodern::input::Device::None,
        .connected_pak = ultramodern::input::Pak::None,
    };
}

void message_box_log(const char* msg) {
    hm64sw::log::error("MessageBox: %s", msg != nullptr ? msg : "(null)");
}

} // namespace

#define REGISTER_FUNC(name) recomp::overlays::register_base_export(#name, name)

int main(int argc, char** argv) {
#if defined(__SWITCH__)
    consoleInit(nullptr);
    std::printf("HM64SW M2 Headless (%s)\n",
#if HM64SW_ORACLE == 1
                "ORACLE"
#else
                "RELEASE"
#endif
    );
    consoleUpdate(nullptr);
#endif

    hm64sw::threads::configure_main_thread();

    if (!hm64sw::fs::ensure_layout()) {
        std::fprintf(stderr, "Failed to initialize storage layout at %s\n",
                     hm64sw::fs::app_root().string().c_str());
#if defined(__SWITCH__)
        consoleExit(nullptr);
#endif
        return EXIT_FAILURE;
    }

    hm64sw::log::init(hm64sw::fs::logs_dir() / "hm64recomp.log");
    hm64sw::log::info("Starting HM64SW M2 headless (root=%s)", hm64sw::fs::app_root().string().c_str());

#if HM64SW_ORACLE == 1
    if (!hm64sw::oracle_device::configure_from_storage()) {
        hm64sw::log::error("Oracle configuration failed; aborting.");
        hm64sw::log::shutdown();
#if defined(__SWITCH__)
        consoleUpdate(nullptr);
        consoleExit(nullptr);
#endif
        return EXIT_FAILURE;
    }
#endif

    recomp::Version project_version{};
    if (!recomp::Version::from_string(kVersionString, project_version)) {
        hm64sw::log::error("Invalid version string: %s", kVersionString.c_str());
        hm64sw::log::shutdown();
#if defined(__SWITCH__)
        consoleExit(nullptr);
#endif
        return EXIT_FAILURE;
    }

    recomp::register_config_path(hm64sw::fs::app_root());

    const recomp::GameEntry game_entry{
        .discovery_url = "",
        .rom_hash = 0x68b2c3755c527305ULL,
        .internal_name = "Harvest Moon 64",
        .display_name = "Harvest Moon 64",
        .game_id = u8"harvest_moon_64",
        .mod_game_id = "hm64",
        .save_type = recomp::SaveType::AllowAll,
        .is_enabled = true,
        .decompression_routine = nullptr,
        .has_compressed_code = false,
        .entrypoint_address = get_entrypoint_address(),
        .entrypoint = recomp_entrypoint,
        .on_init_callback = harvestmoon64::game_on_init,
    };
    recomp::register_game(game_entry);

    REGISTER_FUNC(recomp_get_window_resolution);
    REGISTER_FUNC(recomp_get_target_aspect_ratio);
    REGISTER_FUNC(recomp_get_target_framerate);
    REGISTER_FUNC(recomp_get_music_volume);
    REGISTER_FUNC(recomp_get_ambience_volume);
    REGISTER_FUNC(recomp_run_ui_callbacks);
    recomputil::register_data_api_exports();

    harvestmoon64::register_overlays();
    harvestmoon64::register_patches();
    recomputil::init_extended_object_data(2);

    // Ensure --game hm64 is passed when launched without CLI args (e.g. from hbmenu on Switch).
    std::vector<std::string> owned_args;
    std::vector<char*> effective_argv;
    bool has_game_arg = false;
    for (int i = 0; i < argc; ++i) {
        if (argv[i] != nullptr && std::strcmp(argv[i], "--game") == 0) {
            has_game_arg = true;
        }
        owned_args.emplace_back(argv[i] != nullptr ? argv[i] : "");
    }
    if (owned_args.empty()) {
        owned_args.emplace_back("hm64recomp_headless");
    }
    if (!has_game_arg) {
        owned_args.emplace_back("--game");
        owned_args.emplace_back("hm64");
    }
    effective_argv.reserve(owned_args.size());
    for (auto& s : owned_args) {
        effective_argv.push_back(s.data());
    }

    recomp::rsp::callbacks_t rsp_callbacks{
        .get_rsp_microcode = get_rsp_microcode,
    };
    ultramodern::renderer::callbacks_t renderer_callbacks{
        .create_render_context = hm64sw::create_null_render_context,
    };
    ultramodern::gfx_callbacks_t gfx_callbacks{
        .create_gfx = create_gfx,
        .create_window = create_window,
        .update_gfx = update_gfx,
    };
    ultramodern::audio_callbacks_t audio_callbacks = hm64sw::audio::null_audio_callbacks();
    ultramodern::input::callbacks_t input_callbacks{
        .poll_input = poll_input,
        .get_input = get_input,
        .set_rumble = set_rumble,
        .get_connected_device_info = get_connected_device_info,
    };
    ultramodern::events::callbacks_t events_callbacks{
        .vi_callback = nullptr,
        .gfx_init_callback = nullptr,
    };
    ultramodern::error_handling::callbacks_t error_handling_callbacks{
        .message_box = message_box_log,
    };
    ultramodern::threads::callbacks_t threads_callbacks{
        .get_game_thread_name = hm64sw::threads::get_game_thread_name,
    };

    recomp::start({
        .argc = static_cast<int>(effective_argv.size()),
        .argv = effective_argv.data(),
        .project_version = project_version,
        .window_handle = {},
        .rsp_callbacks = rsp_callbacks,
        .renderer_callbacks = renderer_callbacks,
        .audio_callbacks = audio_callbacks,
        .input_callbacks = input_callbacks,
        .gfx_callbacks = gfx_callbacks,
        .events_callbacks = events_callbacks,
        .error_handling_callbacks = error_handling_callbacks,
        .threads_callbacks = threads_callbacks,
    });

    hm64sw::log::info("HM64SW M2 headless exited cleanly.");
    hm64sw::log::shutdown();

#if defined(__SWITCH__)
    consoleExit(nullptr);
#endif
    return EXIT_SUCCESS;
}
