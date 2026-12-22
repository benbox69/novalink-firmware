#include "web_page.h"

#ifdef USE_NOVALINK_WEB

#include <cmath>
#include <cstdlib>
#include <cstring>
#include <string>

#include "esphome/core/hal.h"
#include "esphome/core/log.h"
#include "novalink.h"

namespace esphome::novalink {

static const char *const TAG = "novalink.web";
static constexpr uint32_t SAMPLE_INTERVAL = 60000;

void WebPage::set_history(uint8_t room_location, uint8_t room_address, uint8_t fumes_location,
                          uint8_t fumes_address) {
  this->room_location_ = room_location;
  this->room_address_ = room_address;
  this->fumes_location_ = fumes_location;
  this->fumes_address_ = fumes_address;
  this->history_enabled_ = true;
}

void WebPage::setup() {
  this->base_->init();
  this->base_->add_handler(this);  // with the login and origin checks of the web server
  this->hub_->set_web_page(this);
  if (this->history_enabled_)
    this->set_interval(SAMPLE_INTERVAL, [this]() { this->sample_(); });
}

void WebPage::dump_config() { ESP_LOGCONFIG(TAG, "Stove page: http://<board address>/novalink"); }

// ---- Memory and history (main loop) --------------------------------------------------------------

static size_t zone_of(uint8_t location) { return location == LOCATION_EEPROM ? 1 : 0; }

void WebPage::on_value(uint8_t location, uint8_t address, uint8_t value) {
  if (location != LOCATION_RAM && location != LOCATION_EEPROM)
    return;
  const size_t zone = zone_of(location);
  this->memory_[zone][address] = value;
  this->known_[zone][address / 32] |= 1UL << (address % 32);
}

int16_t WebPage::known_value_(uint8_t location, uint8_t address) const {
  const size_t zone = zone_of(location);
  if ((this->known_[zone][address / 32] & (1UL << (address % 32))) == 0)
    return -1;
  return this->memory_[zone][address];
}

void WebPage::sample_() {
  const size_t index = (this->history_head_ + this->history_count_) % HISTORY;
  this->room_[index] = this->hub_->link_up() ? this->known_value_(this->room_location_, this->room_address_) : -1;
  this->fumes_[index] = this->hub_->link_up() ? this->known_value_(this->fumes_location_, this->fumes_address_) : -1;
  if (this->history_count_ < HISTORY) {
    this->history_count_++;
  } else {
    this->history_head_ = (this->history_head_ + 1) % HISTORY;
  }
}

// ---- Requests (web server task) ------------------------------------------------------------------

WebPage::Path WebPage::path_of(const char *url) {
  if (std::strcmp(url, "/novalink") == 0 || std::strcmp(url, "/novalink/") == 0)
    return Path::PAGE;
  if (std::strcmp(url, "/novalink/state") == 0)
    return Path::STATE;
  if (std::strcmp(url, "/novalink/action") == 0)
    return Path::ACTION;
  return Path::NONE;
}

bool WebPage::canHandle(AsyncWebServerRequest *request) const {
  char url[AsyncWebServerRequest::URL_BUF_SIZE];
  const Path path = path_of(request->url_to(url).c_str());
  if (path == Path::ACTION)
    return request->method() == HTTP_POST;
  return path != Path::NONE && request->method() == HTTP_GET;
}

void WebPage::handleRequest(AsyncWebServerRequest *request) {
  char url[AsyncWebServerRequest::URL_BUF_SIZE];
  switch (path_of(request->url_to(url).c_str())) {
    case Path::PAGE: {
      AsyncWebServerResponse *response = request->beginResponse(200, "text/html", this->page_, this->page_size_);
      response->addHeader("Content-Encoding", "gzip");
      response->addHeader("Cache-Control", "no-cache");
      request->send(response);
      break;
    }
    case Path::STATE:
      this->send_state_(request);
      break;
    case Path::ACTION:
      this->run_action_(request);
      break;
    case Path::NONE:
      request->send(404);
      break;
  }
}

static void print_memory(AsyncResponseStream *stream, const uint8_t *memory, const uint32_t *known) {
  // 2 hex digits per address, ".." when never read
  static const char HEX_DIGITS[] = "0123456789abcdef";
  char line[513];
  for (size_t i = 0; i < 256; i++) {
    const bool is_known = (known[i / 32] & (1UL << (i % 32))) != 0;
    line[2 * i] = is_known ? HEX_DIGITS[memory[i] >> 4] : '.';
    line[2 * i + 1] = is_known ? HEX_DIGITS[memory[i] & 0x0F] : '.';
  }
  line[512] = '\0';
  stream->print(line);
}

static void print_history(AsyncResponseStream *stream, const int16_t *values, size_t head, size_t count) {
  for (size_t i = 0; i < count; i++) {
    const int16_t value = values[(head + i) % WebPage::HISTORY];
    if (value < 0) {
      stream->print(i == 0 ? "null" : ",null");
    } else {
      stream->printf(i == 0 ? "%d" : ",%d", value);
    }
  }
}

#ifdef USE_NUMBER
static void print_number(AsyncResponseStream *stream, const char *key, number::Number *number) {
  stream->printf(",\"%s\":", key);
  if (number == nullptr || !number->has_state() || std::isnan(number->state)) {
    stream->print("null");
  } else {
    stream->printf("%d", static_cast<int>(std::lround(number->state)));
  }
}
#endif

void WebPage::send_state_(AsyncWebServerRequest *request) {
  AsyncResponseStream *stream = request->beginResponseStream("application/json");
  stream->addHeader("Cache-Control", "no-store");
  stream->printf("{\"uptime\":%u,\"link\":%s,\"state\":%d", static_cast<unsigned>(millis() / 1000),
                 this->hub_->link_up() ? "true" : "false", this->hub_->fresh_state());
  const Protection &protection = this->hub_->protection();
  stream->printf(",\"armed\":%s,\"alive\":%s,\"fallback\":%s,\"last_protection\":\"%s\"",
                 protection.armed ? "true" : "false", protection.alive() ? "true" : "false",
                 protection.fallback_enabled ? "true" : "false", this->hub_->last_protection_text());
  stream->printf(",\"eeprom_writes\":%u,\"dump\":%s", static_cast<unsigned>(this->hub_->eeprom_writes()),
                 this->hub_->dump_active() ? "true" : "false");
#ifdef USE_NUMBER
  print_number(stream, "setpoint", this->hub_->setpoint_number());
  print_number(stream, "power", this->hub_->power_number());
#endif
  stream->print(",\"ram\":\"");
  print_memory(stream, this->memory_[0], this->known_[0]);
  stream->print("\",\"eeprom\":\"");
  print_memory(stream, this->memory_[1], this->known_[1]);
  stream->printf("\",\"history\":{\"step\":%u,\"room\":[", static_cast<unsigned>(SAMPLE_INTERVAL / 1000));
  const size_t head = this->history_head_;
  const size_t count = this->history_count_;
  print_history(stream, this->room_, head, count);
  stream->print("],\"fumes\":[");
  print_history(stream, this->fumes_, head, count);
  stream->print("]}}");
  request->send(stream);
}

void WebPage::run_action_(AsyncWebServerRequest *request) {
  const std::string command = request->arg("cmd");
  const std::string text = request->arg("value");
  char *end = nullptr;
  const long value = std::strtol(text.c_str(), &end, 10);
  const bool has_value = !text.empty() && end != nullptr && *end == '\0';
  NovaLink *hub = this->hub_;

  // Each command goes through the entity Home Assistant uses, with the same guards. Run in the main loop.
#ifdef USE_SWITCH
  if ((command == "on" || command == "off") && hub->stove_switch() != nullptr) {
    const bool on = command == "on";
    this->defer([hub, on]() { on ? hub->stove_switch()->turn_on() : hub->stove_switch()->turn_off(); });
    ESP_LOGI(TAG, "Page: stove %s", on ? "on" : "off");
    request->send(200, "text/plain", "queued");
    return;
  }
#endif
  if (command == "ack" && hub->acknowledge_enabled()) {
    this->defer([hub]() { hub->acknowledge_alarm(); });
    ESP_LOGI(TAG, "Page: acknowledge alarm");
    request->send(200, "text/plain", "queued");
    return;
  }
#ifdef USE_NUMBER
  number::Number *number = nullptr;
  if (command == "setpoint")
    number = hub->setpoint_number();
  if (command == "power")
    number = hub->power_number();
  if (number != nullptr) {
    if (!has_value) {
      request->send(400, "text/plain", "value missing");
      return;
    }
    // The number refuses what is out of its limits
    this->defer([number, value]() { number->make_call().set_value(static_cast<float>(value)).perform(); });
    ESP_LOGI(TAG, "Page: %s %ld", command.c_str(), value);
    request->send(200, "text/plain", "queued");
    return;
  }
#endif
  if (command == "dump") {
    this->defer([hub]() { hub->start_dump(); });
    ESP_LOGI(TAG, "Page: memory dump");
    request->send(200, "text/plain", "queued");
    return;
  }
  request->send(404, "text/plain", "not available");
}

}  // namespace esphome::novalink

#endif  // USE_NOVALINK_WEB
