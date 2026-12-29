#pragma once

#include <cstdint>
#include <memory>

#include "ultramodern/renderer_context.hpp"

namespace hm64sw {

// M2 Null RendererContext: consumes and discards DL/RDP tasks without
// initializing any GPU/graphics API, keeping simulation bit-exact with PC.
class NullRendererContext final : public ultramodern::renderer::RendererContext {
public:
    NullRendererContext();
    ~NullRendererContext() override = default;

    bool valid() override { return true; }

    bool update_config(const ultramodern::renderer::GraphicsConfig&,
                       const ultramodern::renderer::GraphicsConfig&) override {
        return true;
    }

    void enable_instant_present() override {}
    void send_dl(const OSTask* task) override;
    void send_dummy_workload(uint32_t fb_address) override;
    void update_screen() override {}
    void shutdown() override {}
    uint32_t get_display_framerate() const override { return 60; }
    float get_resolution_scale() const override { return 1.0f; }

    uint64_t discarded_dls() const { return discarded_dl_count_; }

private:
    uint64_t discarded_dl_count_ = 0;
};

std::unique_ptr<ultramodern::renderer::RendererContext> create_null_render_context(
    uint8_t* rdram,
    ultramodern::renderer::WindowHandle window_handle,
    bool developer_mode);

} // namespace hm64sw
