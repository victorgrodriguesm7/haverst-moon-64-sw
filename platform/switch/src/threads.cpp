#include "threads.hpp"

#include "log.hpp"

#if defined(__SWITCH__)
#include <switch.h>
#endif

namespace hm64sw::threads {

void configure_main_thread() {
#if defined(__SWITCH__)
    Result rc = svcSetThreadPriority(CUR_THREAD_HANDLE, kMainThreadPolicy.priority);
    if (R_FAILED(rc)) {
        hm64sw::log::warn("svcSetThreadPriority(main) failed: 0x%x", rc);
    }
#endif
}

std::string get_game_thread_name(const OSThread* t) {
    std::string name = "[Game] ";
    switch (t->id) {
        case 0:
            if (t->priority == 150) {
                name += "PIMGR";
            } else if (t->priority == 80) {
                name += "VIMGR";
            } else {
                name += std::to_string(t->id);
            }
            break;
        case 1:
            name += "IDLE";
            break;
        case 2:
            name += "CRASH";
            break;
        case 3:
            if (t->priority == 10) {
                name += "MAIN";
            } else if (t->priority == 70) {
                name += "AUDIO";
            } else {
                name += std::to_string(t->id);
            }
            break;
        case 4:
            name += "GFX";
            break;
        case 5:
            name += "TASKMGR";
            break;
        case 17:
            name += "NUGFX";
            break;
        case 18:
            name += "NUAUDIO";
            break;
        case 19:
            name += "NUSCHED";
            break;
        default:
            name += std::to_string(t->id);
            break;
    }
    return name;
}

} // namespace hm64sw::threads
