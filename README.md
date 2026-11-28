# unofficial_steamdeck-nexonplug

Unofficial SteamOS helper for running Nexon Plug on a Steam Deck.

Status: P1 diagnostics, automatic Steam shortcut, and temporary login callback bridge. This is not affiliated with Nexon.

## Scope

- Launch the official Nexon Plug client.
- Show read-only diagnostics: prefix, Proton, runtime, browser, logs.
- Fix the Wine prefix browser association in the P0 spike.
- Pass the official login callback URL to the official launcher automatically while Nexon Plug runs.
- Cache the generated launcher hash so repeat plugin loads skip Steam shortcut setup.

## Not supported

- Client modification or patching.
- Anti-cheat or security bypass.
- Login, OTP, or installer automation.
- Cookie, token, or credential storage.
- The 24-hour Nexon login restriction bypass.

## Build

Requires Node.js and npm.

```bash
npm ci --ignore-scripts
npm run build
```

Package a Decky install ZIP:

```powershell
pwsh -File scripts/package.ps1
```

The ZIP is written to `release/NexonPlug.zip`.

## Install (Decky)

1. Open Decky Loader settings.
2. Enable Developer mode.
3. Install `NexonPlug.zip` from the developer ZIP installer.
4. Open the plugin from the Quick Access Menu.

## P1 diagnostics and login callback

The plugin reads:

- Nexon Plug prefix and `NexonPlug.exe`.
- Steam root, Proton, and required Steam Linux Runtime.
- Host browser (`xdg-open`, Firefox, Chromium, Chrome, Brave).
- Optional host URL handlers.
- Recent log lines with callback URLs and tokens redacted.

When the plugin frontend loads, it creates or reuses the Steam non-Steam shortcut automatically. It stores the managed appid, reuses it on later loads, and removes duplicate `NexonPlug` tiles, keeping only the managed one. If a duplicate survives a cold Steam store, the plugin re-checks once after the store loads, or you can press "바로가기 정리/다시 만들기". The shortcut uses `launch.sh` as a `%command%` wrapper so Steam keeps its Proton/runtime and the dedicated prefix, and applies a `1600x1000` resolution override so the launcher window fits the Deck screen.

The launch wrapper enables a temporary `ngm://`/`nexonplug://` host bridge when Nexon Plug starts and removes it when the launcher exits. The browser returns to the official launcher automatically, so no text input is needed. The bridge validates the scheme, passes the URL to the official NGM/NexonPlug once, cleans up on success or failure, and expires after 10 minutes if nothing arrives. No token is stored or logged. No client file is modified.

If GE-Proton 11 or newer is installed under `compatibilitytools.d`, the plugin prefers it. GE-Proton 11-3 contains Wine-Wayland/Steam Input double-input fixes that matter for Nexon launchers on SteamOS.

If an external login page fails or the browser is stuck, close the browser and use the "로그인 취소/브리지 정리" button, then restart Nexon Plug. If the 24-hour restriction or 20069 appears, do not retry; use Nexon ID or wait.

It does not install the launcher, automate login, or bypass the 24-hour restriction.

## P0 login spike

See `scripts/spike/README.md`.

```bash
chmod +x scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh --apply
```

Default flow is a manual callback: fix the browser association, log in in the host browser, then pass the `ngm://` URL through the hidden `callback` prompt. The spike is a fallback for debugging only; the Decky plugin uses the automatic bridge. Global URL handlers are opt-in only.

## Security

- No `_root` flag; the backend runs as the deck user.
- No client files are modified.
- No credentials or cookies are collected.
- Callback URLs are validated and never logged.
- The URL bridge exists only while the launcher runs and removes its `mimeapps.list` entries on exit.
- A pre-existing `ngm://`/`nexonplug://` handler is restored after the bridge stops.
- State and launcher files use atomic writes; the state file rejects symlinks, non-regular files, and oversized JSON.
- Stale bridge files are removed on plugin load when no active marker exists.
- No network service, telemetry, background scan, or polling runs.
- Runtime dependencies: `npm audit --omit=dev` reports 0 vulnerabilities.
- Build with `npm ci --ignore-scripts` and verify release `SHA256SUMS`.

See `SECURITY.md` for the threat model and residual risks.

## Tests

```bash
python3 -m unittest discover -s tests -v
npx tsc --noEmit
npm run build
```

## License

MIT. See `LICENSE`.
