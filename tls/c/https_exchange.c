/* SPDX-License-Identifier: Apache-2.0 */
#include "https_exchange.h"

#include <bearssl.h>
#include "tls/anchors.h"

#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

_Static_assert(TAs_NUM == 2, "unexpected anchor count");

enum {
    TOTAL_MS = 20000,
    ATTEMPT_MS = 4000,
    MAX_REQUEST = 8192 + 1048576,
    MAX_WIRE = 1179648
};

struct session {
    br_ssl_client_context client;
    br_x509_minimal_context verifier;
    unsigned char records[BR_SSL_BUFSIZE_BIDI];
};

static int64_t now_ms(void)
{
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0 || ts.tv_sec < 0 ||
        ts.tv_sec > (INT64_MAX - TOTAL_MS - 1000) / 1000) {
        return -1;
    }
    return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

/* All deadlines are within TOTAL_MS of an earlier monotonic reading. */
static int remaining(int64_t end)
{
    int64_t now = now_ms();
    if (now < 0) return HX_LOCAL;
    if (now >= end) return HX_TIMEOUT;
    return (int)(end - now);
}

static int ready(int fd, short event, int64_t end)
{
    struct pollfd p = { .fd = fd, .events = event };
    for (;;) {
        int ms = remaining(end);
        if (ms < 0) return ms;
        int rc = poll(&p, 1, ms);
        if (rc < 0 && errno == EINTR) continue;
        if (rc < 0 || (p.revents & POLLNVAL)) return HX_IO;
        if (rc == 0) return HX_TIMEOUT;
        /* On HUP/ERR, let recv drain queued data or SO_ERROR explain. */
        return remaining(end);
    }
}

static int dial(const char *name, uint16_t port, int64_t end)
{
    struct addrinfo hints = {
        .ai_family = AF_UNSPEC,
        .ai_socktype = SOCK_STREAM,
        .ai_protocol = IPPROTO_TCP,
        .ai_flags = AI_NUMERICSERV
    };
    char service[6];
    int n = snprintf(service, sizeof service, "%u", (unsigned)port);
    if (n < 1 || (size_t)n >= sizeof service) return HX_ARGUMENT;

    /* Synchronous NSS may outlast the deadline. Charge elapsed time. */
    struct addrinfo *list = NULL;
    int rc = getaddrinfo(name, service, &hints, &list);
    int left = remaining(end);
    if (rc != 0) return left < 0 ? left : HX_DNS;
    int result = HX_CONNECT;
    for (struct addrinfo *a = list; a; a = a->ai_next) {
        left = remaining(end);
        if (left < 0) {
            result = left;
            break;
        }
        int fd = socket(a->ai_family, SOCK_STREAM | SOCK_NONBLOCK |
                        SOCK_CLOEXEC, IPPROTO_TCP);
        if (fd < 0) continue;
        int ok = connect(fd, a->ai_addr, a->ai_addrlen) == 0;
        if (!ok && errno == EINPROGRESS) {
            int64_t limit = left > ATTEMPT_MS ? end - left + ATTEMPT_MS : end;
            int wait = ready(fd, POLLOUT, limit);
            int error = 0;
            socklen_t size = sizeof error;
            ok = wait > 0 &&
                 getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &size) == 0 &&
                 error == 0;
            if (wait == HX_TIMEOUT) result = HX_TIMEOUT;
            if (wait == HX_LOCAL) {
                close(fd);
                result = HX_LOCAL;
                break;
            }
        }
        if (ok) {
            result = fd;
            break;
        }
        close(fd);
    }
    if (list) freeaddrinfo(list);
    return result;
}

static int tls_error(int error)
{
    switch (error) {
    case BR_ERR_X509_EXPIRED: return HX_DATES;
    case BR_ERR_X509_BAD_SERVER_NAME: return HX_NAME;
    case BR_ERR_X509_NOT_TRUSTED: return HX_TRUST;
    case BR_ERR_NO_RANDOM: return HX_LOCAL;
    default: return error >= 33 && error <= 63 ? HX_CERT : HX_TLS;
    }
}

static int start(struct session *s, const char *name)
{
    static const uint16_t suites[] = {
        BR_TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256,
        BR_TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256,
        BR_TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256,
        BR_TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256,
        BR_TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384,
        BR_TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384
    };
    br_ssl_engine_context *e = &s->client.eng;
    br_ssl_client_init_full(&s->client, &s->verifier, TAs, TAs_NUM);
    br_ssl_engine_set_versions(e, BR_TLS12, BR_TLS12);
    br_ssl_engine_set_suites(e, suites, sizeof suites / sizeof suites[0]);
    br_ssl_engine_add_flags(e, BR_OPT_NO_RENEGOTIATION);
    br_ssl_engine_set_hash(e, br_sha1_ID, NULL);
    br_x509_minimal_set_hash(&s->verifier, br_sha1_ID, NULL);
    br_x509_minimal_set_minrsa(&s->verifier, 256);
    br_ssl_engine_set_buffer(e, s->records, sizeof s->records, 1);
    if (!br_ssl_client_reset(&s->client, name, 0)) {
        return tls_error(br_ssl_engine_last_error(e));
    }
    return 0;
}

/* We never initiate TLS shutdown. Only the peer can start a clean close.
 * SENDREC takes priority, including the reciprocal close_notify. */
static int64_t exchange(br_ssl_engine_context *e, int fd, int64_t end,
                        const uint8_t *request, size_t request_len,
                        uint8_t *out, size_t capacity)
{
    size_t sent = 0, used = 0;
    for (;;) {
        int left = remaining(end);
        if (left < 0) return left;
        unsigned state = br_ssl_engine_current_state(e);
        if (state == BR_SSL_CLOSED) {
            int error = br_ssl_engine_last_error(e);
            if (error != BR_ERR_OK) return tls_error(error);
            if (sent != request_len) return HX_TLS;
            return (int64_t)used;
        }

        size_t len;
        unsigned char *p;
        if (!(state & BR_SSL_SENDREC)) {
            if ((state & BR_SSL_SENDAPP) && sent < request_len) {
                p = br_ssl_engine_sendapp_buf(e, &len);
                if (!p || !len) return HX_TLS;
                if (len > request_len - sent) len = request_len - sent;
                memcpy(p, request + sent, len);
                br_ssl_engine_sendapp_ack(e, len);
                sent += len;
                if (sent == request_len) br_ssl_engine_flush(e, 0);
                continue;
            }
            if (state & BR_SSL_RECVAPP) {
                p = br_ssl_engine_recvapp_buf(e, &len);
                if (!p || !len || sent != request_len) return HX_TLS;
                if (len > capacity - used) return HX_CAP;
                memcpy(out + used, p, len);
                br_ssl_engine_recvapp_ack(e, len);
                used += len;
                /* Exact capacity is OK only if no more app data arrives. */
                continue;
            }
            if (!(state & BR_SSL_RECVREC)) return HX_TLS;
        }

        int writing = (state & BR_SSL_SENDREC) != 0;
        p = writing ? br_ssl_engine_sendrec_buf(e, &len)
                    : br_ssl_engine_recvrec_buf(e, &len);
        if (!p || !len) return HX_TLS;
        int wait = ready(fd, writing ? POLLOUT : POLLIN, end);
        if (wait < 0) return wait;
        ssize_t n = writing ? send(fd, p, len, MSG_NOSIGNAL)
                            : recv(fd, p, len, 0);
        if (n < 0) {
            if (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK)
                continue;
            return HX_IO;
        }
        if (n == 0) return writing ? HX_IO : HX_EOF;
        if (writing) br_ssl_engine_sendrec_ack(e, (size_t)n);
        else br_ssl_engine_recvrec_ack(e, (size_t)n);
    }
}

int64_t https_exchange(const uint8_t *host, size_t host_len, uint16_t port,
                       const uint8_t *request, size_t request_len,
                       uint8_t *out, size_t out_len)
{
    if (!host || !host_len || host_len > 253 || !port ||
        !request || !request_len || request_len > MAX_REQUEST ||
        (!out && out_len) || memchr(host, 0, host_len)) return HX_ARGUMENT;

    char name[254];
    memcpy(name, host, host_len);
    name[host_len] = 0;

    int64_t now = now_ms();
    if (now < 0) return HX_LOCAL;
    int64_t end = now + TOTAL_MS;
    int fd = dial(name, port, end);
    if (fd < 0) return fd;

    int64_t result = HX_LOCAL;
    struct session *s = calloc(1, sizeof *s);
    if (s) {
        result = start(s, name);
        if (result == 0) {
            size_t capacity = out_len < MAX_WIRE ? out_len : MAX_WIRE;
            result = exchange(&s->client.eng, fd, end, request, request_len,
                              out, capacity);
        }
        volatile unsigned char *v = (volatile unsigned char *)s;
        for (size_t i = 0; i < sizeof *s; ++i) v[i] = 0;
        free(s);
    }
    close(fd);
    return result;
}
