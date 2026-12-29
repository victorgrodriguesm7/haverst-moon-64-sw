#pragma once

#include "ultramodern/error_handling.hpp"

// Headless M2 shim so upstream recomp_extension_api.cpp and recomp_data_api.cpp
// compile unmodified without desktop RecompFrontend (recompui).
namespace recompui {
    inline void message_box(const char* msg) {
        ultramodern::error_handling::message_box(msg);
    }
}
