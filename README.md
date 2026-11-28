# unofficial_steamdeck-nexonplug

Unofficial SteamOS helper for running Nexon Plug on a Steam Deck.

Status: P1 diagnostics, automatic Steam shortcut, and temporary login callback bridge. This is not affiliated with Nexon.

## Scope

- Launch the official Nexon Plug client.
- Show read-only diagnostics: prefix, Proton, runtime, browser, logs.
- Fix the Wine prefix browser association in the P0 spike.
- Pass the official login callback URL to the official launcher on request.

## Not supported

- Client modification or patching.
- Anti-cheat or security bypass.
- Login, OTP, or installer automation.
- Cookie, token, or credential storage.
- The 24-hour Nexon login restriction bypass.

## Build

Requires Node.js and npm.

```bash
npm install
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

## P1 diagnostics and manual callback

The plugin reads:

- Nexon Plug prefix and `NexonPlug.exe`.
- Steam root, Proton, and required Steam Linux Runtime.
- Host browser (`xdg-open`, Firefox, Chromium, Chrome, Brave).
- Optional host URL handlers.
- Recent log lines with callback URLs and tokens redacted.

When the plugin frontend loads, it creates or reuses the Steam non-Steam shortcut automatically. It stores the managed appid, reuses it on later loads, and removes duplicate `NexonPlug` tiles. The shortcut uses `launch.sh` as a `%command%` wrapper so Steam keeps its Proton/runtime and the dedicated prefix, and applies a `1600x1000` resolution override so the launcher window fits the Deck screen. If automatic creation fails, the "바로가기 정리/다시 만들기" button retries.

The "자동 로그인 콜백" button registers a temporary `ngm://`/`nexonplug://` host bridge for 10 minutes. The browser returns to the official launcher automatically, so no text input is needed. The bridge validates the scheme, passes the URL to the official NGM/NexonPlug once, and removes itself after the callback, on unload, or after the 10-minute expiry. No token is stored or logged. No client file is modified.

A manual `ngm://` URL field remains as a fallback. It validates the scheme and passes the URL to the official launcher once.

It does not install the launcher, automate login, or bypass the 24-hour restriction.

## P0 login spike

See `scripts/spike/README.md`.

```bash
chmod +x scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh --apply
```

Default flow is a manual callback: fix the browser association, log in in the host browser, then pass the `ngm://` URL through the hidden `callback` prompt. Global URL handlers are opt-in only.

## Security

- No `_root` flag; the backend runs as the deck user.
- No client files are modified.
- No credentials or cookies are collected.
- Callback URLs are validated and never logged.
- Host URL handlers are opt-in.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT. See `LICENSE`.
