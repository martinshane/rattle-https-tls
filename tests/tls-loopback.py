#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Linux only. Test a temporary copy of the C transport with a private CA."""

import ctypes as C
import hashlib
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
SHA = "6705bba1714961b41a728dfc5debbe348d2966c117649392f8c8139efc83ff14"
GET = b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
WIRE = b"HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nabc"


def build(tmp, archive):
    raw = archive.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("wrong BearSSL archive")
    subprocess.run(["tar", "-xzf", "-", "-C", tmp], input=raw, check=True)
    d = tmp / "bearssl-0.6"

    def run(*args, **kw):
        subprocess.run(args, cwd=d, check=True, **kw)

    flags = ("-std=gnu11 -O2 -fPIC -fno-strict-aliasing -DBR_RDRAND=0 "
             "-DBR_USE_URANDOM=1 -DBR_USE_UNIX_TIME=1 "
             "-DBR_LE_UNALIGNED=0 -DBR_BE_UNALIGNED=0")
    run("make", "-s", "-j12", "CFLAGS=" + flags, "tools")

    # Keep certificate generation independent of the host's default
    # X.509 extension configuration.
    (d / "req.cnf").write_text(
        "[req]\n"
        "distinguished_name=dn\n"
        "[dn]\n"
        "CN=Common Name\n"
    )

    run("openssl", "req", "-new", "-x509", "-nodes", "-sha256", "-days", "1",
        "-config", "req.cnf",
        "-newkey", "rsa:2048", "-subj", "/CN=Local test CA",
        "-addext", "basicConstraints=critical,CA:TRUE",
        "-keyout", "ca.key", "-out", "ca.pem")

    run("openssl", "req", "-new", "-nodes", "-newkey", "rsa:2048",
        "-config", "req.cnf",
        "-subj", "/CN=localhost", "-keyout", "leaf.key", "-out", "leaf.csr")

    for name in ("localhost", "mismatch.invalid"):
        (d / "ext").write_text("subjectAltName=DNS:" + name + "\n")
        run("openssl", "x509", "-req", "-sha256", "-days", "1",
            "-in", "leaf.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
            "-set_serial", "1" if name == "localhost" else "2",
            "-extfile", "ext", "-out", name + ".pem")

    (d / "tls").mkdir()

    # The wrapper expects three entries. All name this disposable CA.
    # No generated test anchor enters the repository or Bazel graph.
    with (d / "tls/anchors.h").open("wb") as out:
        run("build/brssl", "ta", "-q",
            "ca.pem", "ca.pem", "ca.pem", stdout=out)

    run("cc", "-std=gnu11", "-O2", "-shared", "-fPIC", "-Wl,-z,defs",
        "-Iinc", "-I.", ROOT / "tls/c/https_exchange.c", "build/libbearssl.a",
        "-o", "check.so")

    fn = C.CDLL(str(d / "check.so")).https_exchange
    fn.argtypes = [C.c_char_p, C.c_size_t, C.c_uint16, C.c_char_p,
                   C.c_size_t, C.c_void_p, C.c_size_t]
    fn.restype = C.c_int64
    return d, fn


def case(d, fn, mode, capacity, expected):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    cert = "mismatch.invalid" if mode == "name" else "localhost"
    ctx.load_cert_chain(d / (cert + ".pem"), d / "leaf.key")

    names = []
    ctx.set_servername_callback(lambda sock, name, context: names.append(name))

    # One byte beyond the advertised capacity is a guard.
    buf = C.create_string_buffer(capacity + 1)
    buf[capacity] = b"\xa5"

    with socket.socket() as server, ThreadPoolExecutor(1) as pool:
        server.settimeout(8)
        server.bind(("127.0.0.1", 0))
        server.listen()

        host = b"localhost"
        future = pool.submit(fn, host, len(host), server.getsockname()[1],
                             GET, len(GET), buf, capacity)

        conn, _ = server.accept()
        with conn:
            conn.settimeout(8)
            try:
                peer = ctx.wrap_socket(conn, server_side=True)
            except (ssl.SSLError, ConnectionResetError):
                if mode != "name":
                    raise
            else:
                with peer:
                    if mode == "name":
                        raise AssertionError("wrong hostname accepted")

                    req = b""
                    while len(req) < len(GET):
                        chunk = peer.recv(4096)
                        if not chunk:
                            raise AssertionError("short request")
                        req += chunk

                    if req != GET:
                        raise AssertionError(req)

                    peer.sendall(WIRE)

                    if mode == "clean":
                        peer.unwrap().close()
                    else:
                        # Drop TCP without transmitting close_notify.
                        os.close(peer.detach())

        got = future.result(timeout=25)

    if names != ["localhost"] or got != expected or buf[capacity] != b"\xa5":
        raise AssertionError((mode, names, got, expected, buf[capacity]))

    if got >= 0 and buf.raw[:got] != WIRE:
        raise AssertionError("wrong prefix")

    print("PASS", mode, "capacity", capacity, "result", got)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: tls-loopback.py PATH-TO-bearssl-0.6.tar.gz")

    with tempfile.TemporaryDirectory() as work:
        directory, exchange = build(Path(work), Path(sys.argv[1]))
        n = len(WIRE)

        for args in [
            ("clean", n, n),
            ("clean", n + 1, n),
            ("eof", n, -6),
            ("cap", n - 1, -7),
            ("cap", 0, -7),
            ("name", n, -12),
        ]:
            case(directory, exchange, *args)
