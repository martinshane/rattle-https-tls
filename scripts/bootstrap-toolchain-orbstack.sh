#!/bin/bash
# Runs inside the OrbStack x86-64 (Rosetta) Ubuntu VM "rattle" as root.
# Builds Anthropic's Rattle toolchain from source (bootstrap.sh, 4-6h on native 12-core).
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
W=/opt/rattle-work
mkdir -p $W && cd $W
echo "[$(date -u +%FT%TZ)] apt"
apt-get update -qq
apt-get install -y -qq build-essential curl git ca-certificates python3 unzip zip pkg-config >/dev/null
if ! command -v rustup >/dev/null 2>&1 && [ ! -x /root/.cargo/bin/rustup ]; then
  echo "[$(date -u +%FT%TZ)] rustup"
  curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal >/dev/null
fi
export PATH=/root/.cargo/bin:$PATH
if [ ! -x /usr/local/bin/bazel ]; then
  echo "[$(date -u +%FT%TZ)] bazelisk"
  curl -sSfL -o /usr/local/bin/bazel https://github.com/bazelbuild/bazelisk/releases/latest/download/bazelisk-linux-amd64
  chmod +x /usr/local/bin/bazel
fi
if [ ! -d rattle-src ]; then
  echo "[$(date -u +%FT%TZ)] clone"
  git clone --depth 1 -q https://github.com/anthropics/rattle rattle-src
fi
cd rattle-src
git log -1 --format='upstream commit %H %cd'
(cd antt && rustup target add x86_64-unknown-linux-musl)
cd rattle
echo "[$(date -u +%FT%TZ)] bootstrap start"
time ./bootstrap.sh
echo "[$(date -u +%FT%TZ)] bootstrap end rc=$?"
