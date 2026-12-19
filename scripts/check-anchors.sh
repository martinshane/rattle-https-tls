#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
#
# Manual Linux verification of TLS source and trust-anchor inputs.
# Requires outbound network access.
#
# Usage: bash scripts/check-anchors.sh /root/tlsdist

set -euo pipefail
cd "$(dirname "$0")/.."

dist=${1:?supply a download directory}
mkdir -p "$dist"
dist=$(cd "$dist" && pwd)

fetch() {
    curl -q --fail --location --silent --show-error \
        --proto '=https' \
        --proto-redir '=https' \
        --retry 3 \
        --connect-timeout 15 \
        --max-time 120 \
        "$1" -o "$dist/$2"
}

fetch https://bearssl.org/bearssl-0.6.tar.gz \
    bearssl-0.6.tar.gz

fetch https://letsencrypt.org/certs/isrgrootx1.der \
    isrgrootx1.der

fetch https://letsencrypt.org/certs/isrg-root-x2.der \
    isrg-root-x2.der

fetch 'https://raw.githubusercontent.com/NetBSD/src/3cf8a36492e6dcdda09649894e1d0f8c6465579f/external/mpl/mozilla-certdata/share/certs/USERTrust_ECC_Certification_Authority.pem' \
    usertrust-ecc.pem

(
    cd "$dist"

    sha256sum --check <<'HASHES'
6705bba1714961b41a728dfc5debbe348d2966c117649392f8c8139efc83ff14  bearssl-0.6.tar.gz
96bcec06264976f37460779acf28c5a7cfe8a3c0aae11a8ffcee05c0bddf08c6  isrgrootx1.der
69729b8e15a86efc177a57afb7171dfc64add28c2fca8cf1507e34453ccb1470  isrg-root-x2.der
08fb40ba4144166f6ae80c7ab60be23e97e5083836d45fa85a33a5d0bfec10f8  usertrust-ecc.pem
HASHES

    test "$(wc -c < bearssl-0.6.tar.gz)" -eq 765094
    test "$(wc -c < usertrust-ecc.pem)" -eq 948

    test "$(grep -c '^-----BEGIN CERTIFICATE-----' usertrust-ecc.pem)" -eq 1

    openssl x509 \
        -inform PEM \
        -in usertrust-ecc.pem \
        -outform DER \
        -out usertrust-ecc.der

    sha256sum --check <<'HASHES'
4ff460d54b9c86dabfbcfc5712e0400d2bed3fbc4d4fbdaa86e06adcd2a9ad7a  usertrust-ecc.der
HASHES

    for cert in isrgrootx1.der isrg-root-x2.der usertrust-ecc.der; do
        openssl x509 -inform DER -in "$cert" \
            -noout -subject -issuer -dates -fingerprint -sha256
    done

    openssl verify -check_ss_sig \
        -CAfile usertrust-ecc.pem usertrust-ecc.pem
)

flags=(--jobs="${JOBS:-12}" --config=recheck --distdir="$dist")

bazel build "${flags[@]}" --nobuild \
    //tls:anchors \
    //tls:tls_c \
    //tls:tls \
    //tls:tls_test \
    //tls/check:probe

bazel build "${flags[@]}" \
    @bearssl//:bearssl \
    @bearssl//:brssl \
    //tls:anchors

header=bazel-bin/tls/anchors.h

test -s "$header"

grep -E 'TAs_NUM|BR_X509_TA_CA|BR_KEYTYPE_|BR_EC_secp' "$header"

grep -Eq '^#define TAs_NUM[[:space:]]+3$' "$header"

test "$(grep -c 'BR_X509_TA_CA' "$header")" -eq 3
test "$(grep -c 'BR_KEYTYPE_RSA' "$header")" -eq 1
test "$(grep -c 'BR_KEYTYPE_EC' "$header")" -eq 2
test "$(grep -c 'BR_EC_secp384r1' "$header")" -eq 2

sha256sum "$header"

bazel build "${flags[@]}" //tls:tls_c

echo 'Verified three TLS trust anchors.'
