#!/usr/bin/env bash
# Install the pinned toolchain into .tools/ (gitignored) and the Python environment into .venv/.
# Downloads and unpacked runtimes are cached under $HOME/Library/Caches/irrigation-controller so
# fresh worktrees and clones finish in about a second without re-downloading.
# Requires: macOS on Apple Silicon, KiCad 10 in /Applications, uv, curl.
set -euo pipefail
cd "$(dirname "$0")/.."

ZENER_LAUNCHER=0.2.8
ZENER_SHA=7d0ac570e356df2ff57c1c0ee7d7abbaf4fd88d1a96d801c0e7dcf27ed090e8c
FREEROUTING=2.5.0
FREEROUTING_SHA=f6f51bb02245e8e717f9359bd260cc9c5c0b1bc0acc8b7cb2cd5b8ffeb5de3c7
JRE_RELEASE=jdk-25.0.5%2B8
JRE_FILE=25.0.5_8
JRE_SHA=72ebd76b502c849e88dea39afae51baf5f82f2b5b1b6389c28ea707b20451bce
KONNECT=0.13.0
KONNECT_SHA=0052ab18add3c3014bcedd327131c2bff79dbac5a1d96e45ca9f6bc2822c93c9

[ "$(uname -s)-$(uname -m)" = "Darwin-arm64" ] || { echo "setup.sh pins macOS arm64 binaries; adapt the pins for $(uname -sm)" >&2; exit 1; }

STAMP="$ZENER_LAUNCHER:$ZENER_SHA:$FREEROUTING:$FREEROUTING_SHA:$JRE_FILE:$JRE_SHA:$KONNECT:$KONNECT_SHA"

# Shared cache outside the worktree (falls back to .tools/dl if not writable, e.g. in a sandbox).
CACHE_DIR="${IRRIGATION_TOOL_CACHE:-$HOME/Library/Caches/irrigation-controller}"
if mkdir -p "$CACHE_DIR/dl" 2>/dev/null && [ -w "$CACHE_DIR/dl" ]; then
  DL_DIR="$CACHE_DIR/dl"
  USE_SHARED_CACHE=1
else
  DL_DIR=".tools/dl"
  USE_SHARED_CACHE=0
fi

# In a git worktree, the main checkout may already have verified downloads or tools.
MAIN_TOOLS=""
if git_common="$(git rev-parse --git-common-dir 2>/dev/null)"; then
  main_root="$(cd "$git_common/.." 2>/dev/null && pwd || true)"
  if [ -n "$main_root" ] && [ "$main_root" != "$(pwd)" ] && [ -d "$main_root/.tools" ]; then
    MAIN_TOOLS="$main_root/.tools"
  fi
fi

fetch() { # url sha256 cache_relpath [legacy_relpath...]
  local url="$1" sha="$2" name="$3" dest="$DL_DIR/$3"
  shift 3
  if [ -f "$dest" ] && echo "$sha  $dest" | shasum -a 256 -c - >/dev/null 2>&1; then return; fi
  # Check local .tools or main worktree before hitting the network.
  local rel candidate
  for rel in "dl/$name" "$name" "$@"; do
    for candidate in ".tools/$rel" ${MAIN_TOOLS:+"$MAIN_TOOLS/$rel"}; do
      if [ -f "$candidate" ] && echo "$sha  $candidate" | shasum -a 256 -c - >/dev/null 2>&1; then
        mkdir -p "$(dirname "$dest")"
        cp "$candidate" "$dest"
        return
      fi
    done
  done
  mkdir -p "$(dirname "$dest")"
  local tmp="$dest.part.$$"
  curl -fsSL "$url" -o "$tmp"
  echo "$sha  $tmp" | shasum -a 256 -c - >/dev/null || { echo "checksum mismatch: $url" >&2; rm -f "$tmp"; exit 1; }
  mv "$tmp" "$dest"
}

if [ ! -f .tools/.stamp ] || [ "$(cat .tools/.stamp 2>/dev/null)" != "$STAMP" ] || [ ! -x .tools/bin/pcb ] || [ ! -x .tools/bin/freerouting ]; then
  mkdir -p .tools/bin

  # Zener (`pcb`): launcher only. No shell-profile edits, no URL handler (the upstream installer does both).
  fetch "https://pcb.api.diode.computer/pcb/pcb/v$ZENER_LAUNCHER/pcb-aarch64-apple-darwin" "$ZENER_SHA" "pcb-$ZENER_LAUNCHER"
  install -m 755 "$DL_DIR/pcb-$ZENER_LAUNCHER" .tools/bin/pcb

  # Freerouting: the jar plus a private Java runtime. The native "freerouting-cli" build of 2.5.0 crashes
  # on every board (GraalVM serialization error, then hangs), so it is not used.
  fetch "https://github.com/freerouting/freerouting/releases/download/v$FREEROUTING/freerouting-$FREEROUTING.jar" "$FREEROUTING_SHA" "freerouting-$FREEROUTING.jar" "freerouting.jar"
  ln -sf "$DL_DIR/freerouting-$FREEROUTING.jar" .tools/freerouting.jar 2>/dev/null || cp "$DL_DIR/freerouting-$FREEROUTING.jar" .tools/freerouting.jar

  if [ "$USE_SHARED_CACHE" = "1" ]; then
    jre_cached="$CACHE_DIR/jre-$JRE_FILE"
    if [ ! -f "$jre_cached/.ok" ]; then
      fetch "https://github.com/adoptium/temurin25-binaries/releases/download/$JRE_RELEASE/OpenJDK25U-jre_aarch64_mac_hotspot_$JRE_FILE.tar.gz" "$JRE_SHA" "jre-$JRE_FILE.tar.gz" "dl/jre.tar.gz"
      jre_tmp="$CACHE_DIR/.jre-$JRE_FILE.$$"
      rm -rf "$jre_tmp" && mkdir -p "$jre_tmp"
      tar xzf "$DL_DIR/jre-$JRE_FILE.tar.gz" -C "$jre_tmp" --strip-components 1
      touch "$jre_tmp/.ok"
      mv "$jre_tmp" "$jre_cached" 2>/dev/null || rm -rf "$jre_tmp"
    fi
    rm -rf .tools/jre && ln -s "$jre_cached" .tools/jre
  else
    fetch "https://github.com/adoptium/temurin25-binaries/releases/download/$JRE_RELEASE/OpenJDK25U-jre_aarch64_mac_hotspot_$JRE_FILE.tar.gz" "$JRE_SHA" "jre-$JRE_FILE.tar.gz" "dl/jre.tar.gz"
    rm -rf .tools/jre && mkdir -p .tools/jre && tar xzf "$DL_DIR/jre-$JRE_FILE.tar.gz" -C .tools/jre --strip-components 1
  fi
  cat > .tools/bin/freerouting <<'WRAP'
#!/usr/bin/env bash
t="$(cd "$(dirname "$0")/.." && pwd)"
exec "$t/jre/Contents/Home/bin/java" -Djava.awt.headless=true -jar "$t/freerouting.jar" "$@"
WRAP
  chmod +x .tools/bin/freerouting

  # Konnect (KiCad MCP server): last AGPL-3.0 release before the project went closed source.
  if [ "$USE_SHARED_CACHE" = "1" ]; then
    konnect_bin="$CACHE_DIR/konnect-$KONNECT/konnect"
    if [ ! -x "$konnect_bin" ]; then
      fetch "https://github.com/mixelpixx/Konnect/releases/download/v$KONNECT/konnect-v$KONNECT-aarch64-apple-darwin.tar.gz" "$KONNECT_SHA" "konnect-$KONNECT.tar.gz"
      k_tmp="$CACHE_DIR/.konnect-$KONNECT.$$"
      rm -rf "$k_tmp" && mkdir -p "$k_tmp"
      tar xzf "$DL_DIR/konnect-$KONNECT.tar.gz" -C "$k_tmp"
      found="$(find "$k_tmp" -type f -name konnect | head -1)"
      mkdir -p "$CACHE_DIR/konnect-$KONNECT"
      install -m 755 "$found" "$konnect_bin"
      rm -rf "$k_tmp"
    fi
    install -m 755 "$konnect_bin" .tools/bin/konnect
  else
    fetch "https://github.com/mixelpixx/Konnect/releases/download/v$KONNECT/konnect-v$KONNECT-aarch64-apple-darwin.tar.gz" "$KONNECT_SHA" "konnect-$KONNECT.tar.gz"
    mkdir -p .tools/konnect && tar xzf "$DL_DIR/konnect-$KONNECT.tar.gz" -C .tools/konnect
    find .tools/konnect -type f -name konnect -exec install -m 755 {} .tools/bin/konnect \;
  fi

  printf '%s\n' "$STAMP" > .tools/.stamp
fi

LOCK_SHA="$(shasum -a 256 uv.lock | awk '{print $1}')"
if [ ! -x .venv/bin/python ] || [ "$(cat .venv/.lock-sha 2>/dev/null)" != "$LOCK_SHA" ]; then
  uv sync --quiet --offline 2>/dev/null || uv sync --quiet
  printf '%s\n' "$LOCK_SHA" > .venv/.lock-sha
fi

echo "setup: pcb $ZENER_LAUNCHER, freerouting $FREEROUTING, konnect $KONNECT, build123d $(.venv/bin/python -c 'import importlib.metadata as m; print(m.version("build123d"))')"
