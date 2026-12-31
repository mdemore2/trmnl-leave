#pragma once

#include <stddef.h>
#include <stdint.h>

namespace frame_protocol {
constexpr size_t kWidth = 800;
constexpr size_t kHeight = 480;
constexpr size_t kFrameBytes = kWidth * kHeight / 8;  // 48,000, row-major, MSB first

inline bool acceptHeaders(int status, int contentLength) {
  return status == 200 && contentLength == static_cast<int>(kFrameBytes);
}

// Read only bytes already available, in bounded chunks. The wait callback lets
// the MCU yield between packets; expired() is checked before and after reads.
// The reader must provide available(), connected(), and readBytes().
template <typename Reader, typename Expired, typename Wait>
bool readExactly(Reader &reader, uint8_t *dest, size_t length,
                 Expired expired, Wait wait) {
  size_t offset = 0;
  while (offset < length) {
    if (expired()) return false;
    const int ready = reader.available();
    if (ready <= 0) {
      if (!reader.connected()) return false;
      wait();
      continue;
    }
    size_t count = static_cast<size_t>(ready);
    if (count > length - offset) count = length - offset;
    if (count > 256) count = 256;
    const size_t n = reader.readBytes(dest + offset, count);
    if (n == 0 || n > count || expired()) return false;
    offset += n;
  }
  return !expired();
}
}  // namespace frame_protocol
