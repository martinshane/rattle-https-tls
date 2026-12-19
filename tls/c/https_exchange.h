/* SPDX-License-Identifier: Apache-2.0 */
#ifndef RATTLE_HTTPS_EXCHANGE_H
#define RATTLE_HTTPS_EXCHANGE_H

#include <stddef.h>
#include <stdint.h>

/* Negative results invalidate the entire response. */
enum {
    HX_ARGUMENT = -1,
    HX_DNS = -2,
    HX_CONNECT = -3,
    HX_TIMEOUT = -4,
    HX_IO = -5,
    HX_EOF = -6,
    HX_CAP = -7,
    HX_TLS = -8,
    HX_LOCAL = -9,
    HX_CERT = -10,
    HX_DATES = -11,
    HX_NAME = -12,
    HX_TRUST = -13
};

/* One request. A nonnegative count means peer close_notify received.
 * The two inputs are borrowed. Only out[0..out_len) is writable.
 * No pointers survive the call. */
int64_t https_exchange(const uint8_t *host, size_t host_len, uint16_t port,
                       const uint8_t *request, size_t request_len,
                       uint8_t *out, size_t out_len);

#endif
