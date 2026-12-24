#include "../OneShotPanel/frame_protocol.h"

#include <cassert>
#include <cstdint>
#include <cstring>

struct ChunkReader {
  const uint8_t *source;
  size_t remaining;
  size_t maxChunk;
  size_t available() const { return remaining < maxChunk ? remaining : maxChunk; }
  bool connected() const { return remaining > 0; }
  size_t readBytes(uint8_t *dest, size_t requested) {
    size_t n = requested < maxChunk ? requested : maxChunk;
    if (n > remaining) n = remaining;
    std::memcpy(dest, source, n);
    source += n;
    remaining -= n;
    return n;
  }
};

int main() {
  assert(frame_protocol::acceptHeaders(200, frame_protocol::kFrameBytes));
  assert(!frame_protocol::acceptHeaders(201, frame_protocol::kFrameBytes));
  assert(!frame_protocol::acceptHeaders(200, -1));
  assert(!frame_protocol::acceptHeaders(200, frame_protocol::kFrameBytes - 1));
  assert(!frame_protocol::acceptHeaders(200, frame_protocol::kFrameBytes + 1));

  const uint8_t data[] = {0x80, 0x00, 0xff, 0x55, 0x01};
  uint8_t result[sizeof data] = {};
  ChunkReader chunks{data, sizeof data, 2};
  assert(frame_protocol::readExactly(chunks, result, sizeof result, [] { return false; }, [] {}));
  assert(std::memcmp(data, result, sizeof data) == 0);

  ChunkReader shortBody{data, sizeof data - 1, 2};
  assert(!frame_protocol::readExactly(shortBody, result, sizeof result, [] { return false; }, [] {}));
  ChunkReader expired{data, sizeof data, 2};
  assert(!frame_protocol::readExactly(expired, result, sizeof result, [] { return true; }, [] {}));

  // A stream that trickles a byte at a time must not outlive the total deadline.
  ChunkReader trickle{data, sizeof data, 1};
  int checks = 0;
  assert(!frame_protocol::readExactly(trickle, result, sizeof result,
                                      [&] { return ++checks > 3; }, [] {}));

  // Even a completed final read is rejected if it crossed the deadline.
  bool deadline = false;
  struct LateReader {
    const uint8_t *source;
    bool &deadline;
    size_t available() const { return 5; }
    bool connected() const { return true; }
    size_t readBytes(uint8_t *dest, size_t count) {
      std::memcpy(dest, source, count);
      deadline = true;
      return count;
    }
  } late{data, deadline};
  assert(!frame_protocol::readExactly(late, result, sizeof result,
                                      [&] { return deadline; }, [] {}));

  struct IdleReader {
    int available() const { return 0; }
    bool connected() const { return true; }
    size_t readBytes(uint8_t *, size_t) { assert(false); return 0; }
  } idle;
  int waits = 0;
  assert(!frame_protocol::readExactly(idle, result, sizeof result,
                                      [&] { return waits >= 3; }, [&] { ++waits; }));
  assert(waits == 3);
}
