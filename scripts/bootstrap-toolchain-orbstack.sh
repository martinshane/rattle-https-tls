#!/bin/bash
# Runs inside the OrbStack x86-64 (Rosetta) Ubuntu VM "rattle" as root.
# Builds Anthropic's Rattle toolchain from source (bootstrap.sh, 4-6h on native 12-core).
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
W=/opt/rattle-work
[[ $EUID == 0 && $(dpkg --print-architecture) == amd64 ]] || {
  echo "Expected root in an amd64 Ubuntu VM" >&2
  exit 1
}
mkdir -p "$W"
cd "$W"
exec 9>>.bootstrap.lock
flock -n 9 || {
  echo "Cannot lock $W for bootstrap" >&2
  exit 1
}
echo "[$(date -u +%FT%TZ)] apt"
apt-get update -qq
apt-get install -y -qq build-essential curl git ca-certificates python3 unzip zip pkg-config >/dev/null

tmp=$(mktemp -d "$W/.setup.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT

download_checked() {
  curl -fsSL --proto '=https' -o "$tmp/$1" "$2"
  printf '%s  %s\n' "$3" "$tmp/$1" | sha256sum -c -
  chmod 755 "$tmp/$1"
}

export PATH=/root/.cargo/bin:$PATH
if ! command -v rustup >/dev/null 2>&1; then
  echo "[$(date -u +%FT%TZ)] rustup"
  download_checked rustup-init \
    https://static.rust-lang.org/rustup/archive/1.29.3/x86_64-unknown-linux-gnu/rustup-init \
    b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55
  "$tmp/rustup-init" -y --profile minimal
fi
if [[ ! -x /usr/local/bin/bazel ]]; then
  echo "[$(date -u +%FT%TZ)] bazelisk"
  download_checked bazelisk \
    https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 \
    37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1
  install -m 755 "$tmp/bazelisk" /usr/local/bin/bazel
fi

rev=3237c1496bb7566637d2bacf51c67d8c984d4e56
if [[ ! -e rattle-src ]]; then
  echo "[$(date -u +%FT%TZ)] fetch $rev"
  git init -q "$tmp/src"
  git -C "$tmp/src" remote add origin https://github.com/anthropics/rattle
  git -C "$tmp/src" fetch -q --depth=1 origin "$rev"
  git -C "$tmp/src" checkout -q --detach "$rev"
  mv -T "$tmp/src" rattle-src
fi
cd rattle-src
head=$(git rev-parse --verify HEAD)
changes=$(git status --porcelain --untracked-files=all)
if [[ $head != "$rev" || -n $changes ]]; then
  echo "Expected a clean $PWD at $rev, found $head" >&2
  exit 1
fi
git log -1 --format='upstream commit %H %cd'
unset RUSTUP_TOOLCHAIN
(cd antt && rustup target add x86_64-unknown-linux-musl)
cd rattle
echo "[$(date -u +%FT%TZ)] bootstrap start"
rc=0
time ./bootstrap.sh || rc=$?
echo "[$(date -u +%FT%TZ)] bootstrap end rc=$rc"
exit "$rc"
