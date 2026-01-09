#!/bin/bash
# Setup development environment for Astrolabe
# Creates stub binaries for Tauri dev mode (actual backend runs via uvicorn)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BINARIES_DIR="$PROJECT_DIR/src-tauri/binaries"

# Detect target triple (same logic as build-backend.sh)
get_target_triple() {
    local os=$(uname -s)
    local arch=$(uname -m)

    case "$os" in
        Darwin)
            case "$arch" in
                x86_64) echo "x86_64-apple-darwin" ;;
                arm64) echo "aarch64-apple-darwin" ;;
                *) echo "unknown-apple-darwin" ;;
            esac
            ;;
        Linux)
            case "$arch" in
                x86_64) echo "x86_64-unknown-linux-gnu" ;;
                aarch64) echo "aarch64-unknown-linux-gnu" ;;
                *) echo "unknown-unknown-linux-gnu" ;;
            esac
            ;;
        MINGW*|MSYS*|CYGWIN*)
            case "$arch" in
                x86_64) echo "x86_64-pc-windows-msvc" ;;
                *) echo "unknown-pc-windows-msvc" ;;
            esac
            ;;
        *)
            echo "unknown-unknown-unknown"
            ;;
    esac
}

TARGET_TRIPLE=$(get_target_triple)

echo "Setting up Astrolabe development environment..."
echo "Target triple: $TARGET_TRIPLE"

# Create binaries directory
mkdir -p "$BINARIES_DIR"

# Create stub binary for development
# In dev mode, the actual backend runs via uvicorn (hot reload enabled)
# This stub satisfies Tauri's externalBin requirement during build
STUB_BINARY="$BINARIES_DIR/astrolabe-server-$TARGET_TRIPLE"

cat > "$STUB_BINARY" << 'EOF'
#!/bin/bash
# Development stub - actual backend runs via uvicorn
echo "This is a development stub. Run 'pnpm run backend' for the actual server."
exit 0
EOF

chmod +x "$STUB_BINARY"

echo "Created stub binary: $STUB_BINARY"
echo ""
echo "Development setup complete!"
echo "Run 'pnpm run dev:all' to start development."
