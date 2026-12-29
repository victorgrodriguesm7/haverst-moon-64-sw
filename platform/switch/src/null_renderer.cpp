#include "null_renderer.hpp"

namespace hm64sw {

NullRendererContext::NullRendererContext() {
    setup_result = ultramodern::renderer::SetupResult::Success;
    chosen_api = ultramodern::renderer::GraphicsApi::Auto;
}

void NullRendererContext::send_dl(const OSTask* task) {
    (void)task;
    ++discarded_dl_count_;
}

void NullRendererContext::send_dummy_workload(uint32_t fb_address) {
    (void)fb_address;
}

std::unique_ptr<ultramodern::renderer::RendererContext> create_null_render_context(
    uint8_t* rdram,
    ultramodern::renderer::WindowHandle window_handle,
    bool developer_mode) {
    (void)rdram;
    (void)window_handle;
    (void)developer_mode;
    return std::make_unique<NullRendererContext>();
}

} // namespace hm64sw
