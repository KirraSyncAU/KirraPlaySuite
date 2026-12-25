#!/usr/bin/env bash
# KirraPlay Suite — native installer (Debian/Ubuntu, Fedora, Arch)
#
# Concept, idea, product vision and project management — Rasel Mahmud
# (founder, KirraSyncAU); developers Ashi and Arizrah on his team.
# MIT licence. Copyright contact: KirraSyncAU@gmail.com
#
# Run from the folder you downloaded/copied:
#   sudo bash install.sh              install or repair/update (data kept)
#   sudo bash install.sh --mode cast  standalone single app (play|media|cast|suite)
#   sudo bash install.sh --port 8772  listen on a different port
#   sudo bash install.sh --uninstall  remove the app and service (data kept)
#
# Update path: re-running preserves data AND config
# (/opt/kirraplaysuite-data/kirraplaysuite.env — mode, port, OIDC/SSO
# settings). New --mode/--port values update that file; nothing else
# in it is touched.
#
# Re-running the installer is safe: it repairs missing pieces, updates the
# app files, and always preserves your data in /opt/kirraplaysuite-data.

set -euo pipefail

APP_DIR="/opt/kirraplaysuite"
DATA_DIR="/opt/kirraplaysuite-data"
SERVICE_NAME="kirraplaysuite"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
SYSTEM_USER="kirraplay"
PORT=""
MODE=""
ENV_FILE="$DATA_DIR/kirraplaysuite.env"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

say()  { printf '%s\n' "$*"; }
warn() { printf 'Warning: %s\n' "$*" >&2; }
die()  { printf 'Error: %s\n' "$*" >&2; exit 1; }

require_root() {
    if [ "$(id -u)" -ne 0 ]; then
        die "Please run this installer as root, e.g.: sudo bash install.sh"
    fi
}

detect_family() {
    if command -v apt-get >/dev/null 2>&1; then
        echo "debian"
    elif command -v dnf >/dev/null 2>&1; then
        echo "fedora"
    elif command -v pacman >/dev/null 2>&1; then
        echo "arch"
    else
        echo "unknown"
    fi
}

install_packages() {
    local family
    family="$(detect_family)"
    case "$family" in
        debian)
            say "Installing Python 3 and FFmpeg (Debian/Ubuntu)..."
            export DEBIAN_FRONTEND=noninteractive
            apt-get update -qq || warn "apt-get update had problems; continuing with what is available."
            apt-get install -y --no-install-recommends python3 ffmpeg \
                || die "Package install failed. Check your network/package sources and re-run."
            ;;
        fedora)
            say "Installing Python 3 and FFmpeg (Fedora)..."
            dnf install -y python3 ffmpeg \
                || die "Package install failed. Note: FFmpeg on Fedora may need an extra repository enabled; then re-run."
            ;;
        arch)
            say "Installing Python and FFmpeg (Arch)..."
            pacman -Sy --noconfirm --needed python ffmpeg \
                || die "Package install failed. Check pacman output above and re-run."
            ;;
        *)
            warn "Could not detect a supported package manager (apt/dnf/pacman)."
            warn "Continuing anyway — please make sure Python 3.9+ and FFmpeg are installed yourself."
            ;;
    esac
}

check_python() {
    command -v python3 >/dev/null 2>&1 || die "python3 not found after package install."
    if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
        die "KirraPlay Suite needs Python 3.9 or newer; found: $(python3 --version 2>&1)"
    fi
    if ! command -v ffmpeg >/dev/null 2>&1; then
        warn "FFmpeg not found. The suite will run, but audio conversion for"
        warn "speakers with limited format support will be unavailable."
    fi
}

create_user() {
    if id "$SYSTEM_USER" >/dev/null 2>&1; then
        say "System user '$SYSTEM_USER' already exists — keeping it."
    else
        say "Creating system user '$SYSTEM_USER'..."
        if command -v useradd >/dev/null 2>&1; then
            useradd --system --no-create-home --shell /usr/sbin/nologin "$SYSTEM_USER" \
                || useradd --system --no-create-home --shell /sbin/nologin "$SYSTEM_USER" \
                || die "Could not create system user '$SYSTEM_USER'."
        else
            die "useradd not found; cannot create system user '$SYSTEM_USER'."
        fi
    fi
}

copy_app() {
    [ -f "$SRC_DIR/app.py" ] || die "app.py not found next to install.sh ($SRC_DIR). Run the installer from the KirraPlay Suite folder you downloaded/copied."
    [ -d "$SRC_DIR/static" ] || die "static/ folder not found next to install.sh ($SRC_DIR). Run the installer from the KirraPlay Suite folder you downloaded/copied."

    say "Installing app files to $APP_DIR (your data in $DATA_DIR is preserved)..."
    mkdir -p "$APP_DIR" "$DATA_DIR"
    cp -f "$SRC_DIR/app.py" "$APP_DIR/app.py"
    rm -rf "$APP_DIR/static"
    cp -r "$SRC_DIR/static" "$APP_DIR/static"
    # Keep version/licence info alongside the installed app, if present.
    for f in VERSION LICENSE COPYRIGHT.md README.md; do
        if [ -f "$SRC_DIR/$f" ]; then
            cp -f "$SRC_DIR/$f" "$APP_DIR/$f"
        fi
    done
    chown -R "$SYSTEM_USER:$SYSTEM_USER" "$APP_DIR" "$DATA_DIR"
    chmod 755 "$APP_DIR"
    chmod 750 "$DATA_DIR"
}

write_env() {
    # Config lives with the data so updates/repairs never lose SSO or
    # mode/port choices. Existing file: only MODE/PORT lines change,
    # and only when the installer was given new values.
    mkdir -p "$DATA_DIR"
    if [ ! -f "$ENV_FILE" ]; then
        cat > "$ENV_FILE" <<EOF
# KirraPlay Suite config — kept across updates. Edit, then:
#   systemctl restart $SERVICE_NAME
KIRRAPLAY_MODE=${MODE:-suite}
KIRRAPLAY_PORT=${PORT:-8771}
# KirraNAS SSO (optional; bundle install fills these in):
#KIRRAPLAY_OIDC_ISSUER=https://<nas-host>:8768
#KIRRAPLAY_OIDC_CLIENT_ID=kirranas-kirraplaysuite
#KIRRAPLAY_OIDC_CLIENT_SECRET=
#KIRRAPLAY_OIDC_REDIRECT_URI=https://<nas-host>:8482/auth/oidc/callback
#KIRRAPLAY_OIDC_CA_FILE=/path/to/kirranas-ca.pem
EOF
        say "Wrote config $ENV_FILE"
    else
        say "Keeping existing config $ENV_FILE (data and SSO settings preserved)."
        if [ -n "$MODE" ]; then
            sed -i "s/^KIRRAPLAY_MODE=.*/KIRRAPLAY_MODE=$MODE/" "$ENV_FILE"
        fi
        if [ -n "$PORT" ]; then
            sed -i "s/^KIRRAPLAY_PORT=.*/KIRRAPLAY_PORT=$PORT/" "$ENV_FILE"
        fi
    fi
    MODE="$(grep -E '^KIRRAPLAY_MODE=' "$ENV_FILE" | tail -1 | cut -d= -f2)"
    PORT="$(grep -E '^KIRRAPLAY_PORT=' "$ENV_FILE" | tail -1 | cut -d= -f2)"
    [ -n "$MODE" ] || MODE="suite"
    [ -n "$PORT" ] || PORT="8771"
    chown "$SYSTEM_USER:$SYSTEM_USER" "$ENV_FILE"
    chmod 640 "$ENV_FILE"
}

write_service() {
    say "Writing systemd service $SERVICE_FILE..."
    cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=KirraPlay Suite (KirraPlay, KirraMedia, KirraCast)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SYSTEM_USER
Group=$SYSTEM_USER
WorkingDirectory=$APP_DIR
Environment=KIRRAPLAY_HOME=$DATA_DIR
EnvironmentFile=-$ENV_FILE
ExecStart=/usr/bin/env python3 $APP_DIR/app.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
}

start_service() {
    if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
        systemctl daemon-reload
        systemctl enable "$SERVICE_NAME" >/dev/null 2>&1 || true
        systemctl restart "$SERVICE_NAME" \
            || die "Service failed to start. Check: journalctl -u $SERVICE_NAME -n 50"
        say "Service '$SERVICE_NAME' is enabled; checking health..."
        local i
        for i in 1 2 3 4 5 6 7 8 9 10; do
            if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$PORT/api/status', timeout=3)" 2>/dev/null; then
                say "Health check passed: /api/status answers on port $PORT (mode: $MODE)."
                return 0
            fi
            sleep 1
        done
        die "Service started but /api/status did not answer on port $PORT. Check: journalctl -u $SERVICE_NAME -n 50"
    else
        warn "systemd does not appear to be running on this machine."
        warn "Start the suite manually with:"
        warn "  sudo -u $SYSTEM_USER env KIRRAPLAY_HOME=$DATA_DIR python3 $APP_DIR/app.py --port $PORT"
    fi
}

primary_ip() {
    local ip=""
    if command -v hostname >/dev/null 2>&1; then
        ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    fi
    if [ -z "$ip" ] && command -v ip >/dev/null 2>&1; then
        ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="src") print $(i+1)}')"
    fi
    if [ -z "$ip" ]; then
        ip="<your-server-ip>"
    fi
    printf '%s' "$ip"
}

do_install() {
    require_root
    say "KirraPlay Suite installer"
    say "Concept, idea, product vision and project management — Rasel Mahmud (founder, KirraSyncAU)."
    say ""
    install_packages
    check_python
    create_user
    copy_app
    write_env
    write_service
    start_service
    say ""
    say "Done. Open KirraPlay Suite in your browser:"
    say ""
    say "    http://$(primary_ip):${PORT}/"
    say ""
    say "First run: create your account, then browse-and-select your music"
    say "folders in the wizard and let the first scan finish."
    say "Your data lives in $DATA_DIR and is kept on update, repair and uninstall."
    say "Useful commands:"
    say "    systemctl status $SERVICE_NAME"
    say "    journalctl -u $SERVICE_NAME -f"
    say "    sudo bash install.sh --uninstall   (removes app, keeps data)"
}

do_uninstall() {
    require_root
    say "Uninstalling KirraPlay Suite (your data in $DATA_DIR will be kept)..."
    if command -v systemctl >/dev/null 2>&1; then
        systemctl stop "$SERVICE_NAME" >/dev/null 2>&1 || true
        systemctl disable "$SERVICE_NAME" >/dev/null 2>&1 || true
    fi
    rm -f "$SERVICE_FILE"
    if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
        systemctl daemon-reload >/dev/null 2>&1 || true
    fi
    rm -rf "$APP_DIR"
    say "Removed the app and service."
    say "Kept your data in $DATA_DIR (library, playlists, settings)."
    say "Kept the '$SYSTEM_USER' system user so your data ownership stays intact."
    say "To delete the data as well, remove that folder yourself:"
    say "    sudo rm -rf $DATA_DIR"
    say "To reinstall later, run: sudo bash install.sh"
}

ACTION="install"
while [ $# -gt 0 ]; do
    case "$1" in
        --install) ACTION="install" ;;
        --uninstall) ACTION="uninstall" ;;
        --mode)
            shift; MODE="${1:-}"
            case "$MODE" in suite|play|media|cast) ;;
                *) die "--mode must be suite, play, media or cast" ;; esac ;;
        --port)
            shift; PORT="${1:-}"
            case "$PORT" in ''|*[!0-9]*) die "--port must be a number" ;; esac ;;
        -h|--help)
            say "Usage: sudo bash install.sh [--mode suite|play|media|cast] [--port N] [--uninstall]"
            say "  (no option)   install or repair/update KirraPlay Suite (data+config kept)"
            say "  --mode        standalone single app instead of the full suite"
            say "  --uninstall   remove the app and service (data+config kept)"
            exit 0 ;;
        *) die "Unknown option: $1 (try --help)" ;;
    esac
    shift
done
if [ "$ACTION" = "uninstall" ]; then do_uninstall; else do_install; fi
