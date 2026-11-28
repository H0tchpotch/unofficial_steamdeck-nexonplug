#!/usr/bin/env bash
# fix-login.sh - P0 spike for Nexon Plug social login on SteamOS.
#
# Scope:
#   - Configure the Wine prefix browser association (quoted winebrowser path).
#   - Register ngm:// and nexonplug:// handlers inside the prefix.
#   - Register matching xdg handlers on the host.
#
# This script does NOT:
#   - modify Nexon client files,
#   - automate login, OTP, or the installer UI,
#   - bypass the 24-hour login restriction,
#   - read or store cookies, tokens, or credentials.
#
# Run as the deck user, not root. Default is a dry run; pass --apply to write.
set -euo pipefail

APPLY=0
HOST_HANDLERS=0
PREFIX=""
MODE="fix"
URL=""
SCRIPT_PATH="$(readlink -f "$0")"

usage() {
  cat <<'EOF'
Usage:
  fix-login.sh [--prefix PATH] [--host-handlers] [--apply]
  fix-login.sh launch
  fix-login.sh callback
  fix-login.sh url <ngm://... | nexonplug://...>

Modes:
  launch           Launch the official NexonPlug.exe in the prefix.
  callback         Read the callback URL with hidden input and pass it once.

Options:
  --prefix PATH    Compatdata directory (the parent of pfx) or the pfx directory.
  --host-handlers  Also register ngm:// and nexonplug:// handlers.
                   Default is off: use the manual callback flow instead.
  --no-host        Kept for compatibility; same as the default.
  --apply          Actually write. Without this, only prints what would change.
  -h, --help       Show this help.

Manual callback (default, lower risk):
  1. Run this script with --apply to fix the browser association.
  2. Log in normally in the host browser.
  3. When the browser reaches the ngm:// URL, copy it.
  4. Run: fix-login.sh callback
     Paste the URL at the hidden prompt.
     The URL is passed to the official NGM/NexonPlug once and is not logged.
     Do not pass the URL as a command-line argument if you can avoid it:
     arguments may end up in shell history.

Examples:
  ./fix-login.sh
  ./fix-login.sh --apply
  ./fix-login.sh --prefix ~/.local/share/nexonplug-decky/compatdata --apply
  ./fix-login.sh --host-handlers --apply
EOF
}

log() { printf '%s\n' "$*"; }
warn() { printf 'WARN: %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

while (($#)); do
  case "$1" in
    --apply) APPLY=1; shift ;;
    --host-handlers) HOST_HANDLERS=1; shift ;;
    --no-host) HOST_HANDLERS=0; shift ;;
    --prefix) PREFIX="${2:-}"; shift 2 ;;
    url)
      MODE="url"
      URL="${2:-}"
      shift 2 || true
      break
      ;;
    launch)
      MODE="launch"
      shift
      break
      ;;
    callback)
      MODE="callback"
      shift
      break
      ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

if [ "$(id -u)" -eq 0 ]; then
  die "run this as the deck user, not root"
fi

find_steam_root() {
  local root
  for root in "$HOME/.steam/steam" "$HOME/.local/share/Steam" "$HOME/.steam/root"; do
    if [ -d "$root/steamapps" ]; then
      printf '%s\n' "$root"
      return 0
    fi
  done
  return 1
}

find_proton() {
  local common="$1" name dir
  for name in "Proton 11.0" "Proton 10.0" "Proton - Experimental"; do
    dir="$common/$name"
    if [ -x "$dir/proton" ]; then
      printf '%s\n' "$dir"
      return 0
    fi
  done
  for dir in "$STEAM_ROOT"/compatibilitytools.d/*; do
    [ -d "$dir" ] || continue
    if [ -x "$dir/proton" ]; then
      printf '%s\n' "$dir"
      return 0
    fi
  done
  return 1
}

find_runtime() {
  local proton="$1" common="$2" name dir manifest appid
  local -a order=()
  case "$(basename "$proton")" in
    *"Proton 11"*)
      order=("SteamLinuxRuntime_4")
      ;;
    *"Proton 10"*)
      order=("SteamLinuxRuntime_sniper")
      ;;
    *)
      manifest="$proton/toolmanifest.vdf"
      if [ -f "$manifest" ]; then
        appid="$(sed -n 's/.*"require_tool_appid"[[:space:]]*"\([0-9]*\)".*/\1/p' "$manifest" | head -n1)"
        case "$appid" in
          1628350) order=("SteamLinuxRuntime_sniper") ;;
          4183110) order=("SteamLinuxRuntime_4") ;;
          1391110) order=("SteamLinuxRuntime_soldier") ;;
        esac
      fi
      if [ ${#order[@]} -eq 0 ]; then
        order=("SteamLinuxRuntime_sniper" "SteamLinuxRuntime_4" "SteamLinuxRuntime_soldier")
      fi
      ;;
  esac
  for name in "${order[@]}"; do
    dir="$common/$name/_v2-entry-point"
    if [ -x "$dir" ]; then
      printf '%s\n' "$dir"
      return 0
    fi
  done
  return 1
}

find_prefix() {
  local candidate
  for candidate in \
    "$HOME/.local/share/nexonplug-decky/compatdata" \
    "$HOME/Games/nexonplug" \
    "$HOME/Games/NexonPlug"; do
    if [ -f "$candidate/pfx/drive_c/Nexon/NexonPlug/NexonPlug.exe" ] ||
       [ -f "$candidate/drive_c/Nexon/NexonPlug/NexonPlug.exe" ]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  for candidate in \
    "$HOME/.steam/steam/steamapps/compatdata"/*/pfx \
    "$HOME/.local/share/Steam/steamapps/compatdata"/*/pfx; do
    [ -d "$candidate" ] || continue
    if [ -f "$candidate/drive_c/Nexon/NexonPlug/NexonPlug.exe" ]; then
      dirname "$candidate"
      return 0
    fi
  done
  return 1
}

normalize_prefix() {
  local p="$1"
  p="${p/#\~/$HOME}"
  if [ -d "$p/pfx" ]; then
    printf '%s\n' "$p"
    return 0
  fi
  if [ "$(basename "$p")" = "pfx" ]; then
    dirname "$p"
    return 0
  fi
  printf '%s\n' "$p"
}

if [ "$MODE" = "url" ] || [ "$MODE" = "callback" ]; then
  if [ "$MODE" = "callback" ]; then
    printf 'Paste the ngm:// or nexonplug:// URL (input hidden): ' >&2
    IFS= read -rs URL || true
    printf '\n' >&2
  fi
  [ -n "$URL" ] || die "missing URL"
  case "$URL" in
    [Nn][Gg][Mm]:*|[Nn][Ee][Xx][Oo][Nn][Pp][Ll][Uu][Gg]:*) ;;
    *) die "unsupported scheme" ;;
  esac
  [ "${#URL}" -le 16384 ] || die "URL too long"
  case "$URL" in
    *[[:space:]]*|*\"*|*\'*|*\\*) die "URL contains forbidden characters" ;;
  esac

  PREFIX="$(normalize_prefix "${PREFIX:-$(find_prefix)}")"
  [ -d "$PREFIX" ] || die "prefix not found"
  STEAM_ROOT="$(find_steam_root)" || die "Steam root not found"
  PROTON="$(find_proton "$STEAM_ROOT/steamapps/common")" || die "Proton not found"
  RUNTIME="$(find_runtime "$PROTON" "$STEAM_ROOT/steamapps/common")" || die "Steam Linux Runtime not found"

  run_win() {
    env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT -u LD_DEBUG WINEDEBUG=-all PROTON_LOG=0 \
        STEAM_COMPAT_CLIENT_INSTALL_PATH="$STEAM_ROOT" \
        STEAM_COMPAT_DATA_PATH="$PREFIX" \
        "$RUNTIME" --verb=waitforexitandrun -- "$PROTON/proton" waitforexitandrun "$@"
  }

  scheme="${URL%%:*}"
  log "callback received: scheme=$scheme length=${#URL}"
  case "${scheme,,}" in
    ngm)
      run_win 'C:\ProgramData\Nexon\NGM\NGM.exe' "$URL"
      ;;
    nexonplug)
      run_win 'C:\Nexon\NexonPlug\NexonPlug.exe' "$URL"
      ;;
  esac
  exit 0
fi

if [ -z "$PREFIX" ]; then
  PREFIX="$(find_prefix)" || die "Nexon Plug prefix not found. Pass --prefix."
fi
PREFIX="$(normalize_prefix "$PREFIX")"
PFX="$PREFIX/pfx"
[ -d "$PFX" ] || PFX="$PREFIX"
[ -f "$PFX/drive_c/Nexon/NexonPlug/NexonPlug.exe" ] || die "NexonPlug.exe not found in $PFX"

STEAM_ROOT="$(find_steam_root)" || die "Steam root not found"
PROTON="$(find_proton "$STEAM_ROOT/steamapps/common")" || die "Proton not found"
RUNTIME="$(find_runtime "$PROTON" "$STEAM_ROOT/steamapps/common")" || die "Steam Linux Runtime not found"

log "prefix:  $PREFIX"
log "pfx:     $PFX"
log "steam:   $STEAM_ROOT"
log "proton:  $PROTON"
log "runtime: $RUNTIME"
log "mode:    $([ "$APPLY" -eq 1 ] && echo apply || echo dry-run)"
log

run_win() {
  env STEAM_COMPAT_CLIENT_INSTALL_PATH="$STEAM_ROOT" \
      STEAM_COMPAT_DATA_PATH="$PREFIX" \
      "$RUNTIME" --verb=waitforexitandrun -- "$PROTON/proton" waitforexitandrun "$@"
}

if [ "$MODE" = "launch" ]; then
  log "launching NexonPlug.exe"
  run_win 'C:\Nexon\NexonPlug\NexonPlug.exe'
  exit 0
fi

reg_add() {
  # reg_add <key> [reg add arguments...]
  run_win 'C:\windows\system32\reg.exe' add "$@"
}

print_reg_add() {
  printf 'reg add'
  printf ' %q' "$@"
  printf '\n'
}

do_reg_add() {
  if [ "$APPLY" -eq 1 ]; then
    reg_add "$@"
  else
    print_reg_add "$@"
  fi
}

BROWSER_CMD='"C:\windows\system32\winebrowser.exe" -nohome "%1"'

log "== prefix registry =="
do_reg_add 'HKLM\Software\Classes\http\shell\open\command' /ve /d "$BROWSER_CMD" /f
do_reg_add 'HKLM\Software\Classes\https\shell\open\command' /ve /d "$BROWSER_CMD" /f

if [ "$HOST_HANDLERS" -eq 1 ]; then
  log
  log "== optional scheme handlers =="
  do_reg_add 'HKLM\Software\Classes\ngm' /ve /d 'URL:ngm protocol' /f
  do_reg_add 'HKLM\Software\Classes\ngm' /v 'URL Protocol' /d '' /f
  do_reg_add 'HKLM\Software\Classes\ngm\shell\open\command' /ve \
    /d '"C:\ProgramData\Nexon\NGM\NGM.exe" "%1"' /f

  do_reg_add 'HKLM\Software\Classes\nexonplug' /ve /d 'URL:nexonplug protocol' /f
  do_reg_add 'HKLM\Software\Classes\nexonplug' /v 'URL Protocol' /d '' /f
  do_reg_add 'HKLM\Software\Classes\nexonplug\shell\open\command' /ve \
    /d '"C:\Nexon\NexonPlug\NexonPlug.exe" "%1"' /f
fi

if [ "$HOST_HANDLERS" -eq 1 ]; then
  APPS="$HOME/.local/share/applications"
  log
  log "== host handlers =="
  if [ "$APPLY" -eq 1 ]; then
    mkdir -p "$APPS"
  fi

  write_desktop() {
    local scheme="$1" name="$2" file="$APPS/nexonplug-spike-$scheme.desktop"
    local contents
    contents="[Desktop Entry]
Type=Application
Name=$name
Exec=/usr/bin/env -u BASH_ENV -u ENV -u LD_PRELOAD -u LD_AUDIT -u LD_DEBUG \"$SCRIPT_PATH\" url %u
MimeType=x-scheme-handler/$scheme;
NoDisplay=true
Terminal=false
StartupNotify=false"
    if [ "$APPLY" -eq 1 ]; then
      printf '%s\n' "$contents" > "$file"
      if command -v xdg-mime >/dev/null 2>&1; then
        xdg-mime default "$(basename "$file")" "x-scheme-handler/$scheme"
      else
        warn "xdg-mime not found; register $scheme manually"
      fi
      log "wrote $file"
    else
      log "--- $file"
      printf '%s\n' "$contents"
    fi
  }

  write_desktop ngm "Nexon Plug (ngm)"
  write_desktop nexonplug "Nexon Plug (nexonplug)"
fi

log
log "done. Next:"
log "  1. Close Nexon Plug."
log "  2. Run this script with --apply."
if [ "$HOST_HANDLERS" -eq 1 ]; then
  log "  3. Launch Nexon Plug and try social login once."
  log "     The ngm:// handler is registered."
else
  log "  3. Launch Nexon Plug and try social login once."
  log "  4. In the browser, copy the ngm:// URL at the final page."
  log "  5. Run: $SCRIPT_PATH callback"
  log "     Paste the URL at the hidden prompt. It is not logged or saved."
fi
log "  If the screen shows 20069 or a 24-hour notice, stop. Use Nexon ID or wait."
