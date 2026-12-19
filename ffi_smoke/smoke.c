// SPDX-License-Identifier: Apache-2.0

#include <stddef.h>
#include <stdint.h>

int64_t smoke_exchange(const uint8_t *host, size_t host_len, uint16_t port,
                       uint8_t *out, size_t out_len) {
    if (host_len == 0 || host_len > 253 || port == 0) {
        return -1;
    }
    const size_t n = host_len + 2;
    if (out_len < n) {
        return -1;
    }
    out[0] = (uint8_t)(port >> 8);
    out[1] = (uint8_t)port;
    for (size_t i = 0; i < host_len; ++i) {
        out[i + 2] = host[i];
    }
    return (int64_t)n;
}
