#pragma once

#include "esphome/core/defines.h"
#ifdef USE_NOVALINK_WEB

#include <cstddef>
#include <cstdint>

#include "esphome/components/web_server_base/web_server_base.h"
#include "esphome/core/component.h"

namespace esphome::novalink {

class NovaLink;

/// The stove page served by the board: /novalink (simple view, and the advanced view with the memory table, a chart and
/// the log). It goes through the web server of ESPHome, so its login and origin checks apply.
///   GET  /novalink          the page
///   GET  /novalink/state    JSON: link, state, memory as last read, history, protection
///   POST /novalink/action   ?cmd=on|off|ack|setpoint|power|dump[&value=n], through the same entities as Home Assistant
class WebPage final : public AsyncWebHandler, public Component {
 public:
  WebPage(web_server_base::WebServerBase *base, NovaLink *hub) : base_(base), hub_(hub) {}
  void set_page(const uint8_t *page, size_t size) {
    this->page_ = page;
    this->page_size_ = size;
  }
  /// Addresses kept in the history (raw values, one sample a minute)
  void set_history(uint8_t room_location, uint8_t room_address, uint8_t fumes_location, uint8_t fumes_address);

  void setup() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::WIFI - 1.0f; }

  bool canHandle(AsyncWebServerRequest *request) const override;
  void handleRequest(AsyncWebServerRequest *request) override;

  /// Every value read from the stove (hub)
  void on_value(uint8_t location, uint8_t address, uint8_t value);

  static constexpr size_t HISTORY = 360;  ///< 6 h, one sample a minute

 protected:
  enum class Path : uint8_t { NONE, PAGE, STATE, ACTION };
  static Path path_of(const char *url);
  void send_state_(AsyncWebServerRequest *request);
  void run_action_(AsyncWebServerRequest *request);
  void sample_();
  int16_t known_value_(uint8_t location, uint8_t address) const;

  web_server_base::WebServerBase *base_;
  NovaLink *hub_;
  const uint8_t *page_{nullptr};
  size_t page_size_{0};

  // Memory as last read: [0] RAM, [1] EEPROM, and one bit per address that was read
  uint8_t memory_[2][256]{};
  uint32_t known_[2][8]{};

  uint8_t room_location_{0};
  uint8_t room_address_{0};
  uint8_t fumes_location_{0};
  uint8_t fumes_address_{0};
  bool history_enabled_{false};
  // Raw values, -1 when unknown, oldest first from history_head_
  int16_t room_[HISTORY]{};
  int16_t fumes_[HISTORY]{};
  size_t history_head_{0};
  size_t history_count_{0};
};

}  // namespace esphome::novalink

#endif  // USE_NOVALINK_WEB
