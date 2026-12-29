#pragma once

#if HM64SW_ORACLE == 1

namespace hm64sw::oracle_device {

// Configures HM64SW_ORACLE_ROUTE / HM64SW_ORACLE_SETTINGS / HM64SW_ORACLE_TRACE
// when running on Switch SD storage (sdmc:/switch/hm64recomp/oracle/) if not
// already supplied via environment variables (switch-sim).
// Returns true if oracle mode is ready (or intentionally inactive).
bool configure_from_storage();

} // namespace hm64sw::oracle_device

#endif
