# unofficial_steamdeck-nexonplug

Unofficial SteamOS helper for running Nexon Plug on a Steam Deck.

Status: P0 spike. This is not affiliated with Nexon.

## Scope

- Launch the official Nexon Plug client.
- Configure the Wine prefix so the official browser login can work.
- Optionally pass the official login callback URL to the official launcher.

## Not supported

- Client modification or patching.
- Anti-cheat or security bypass.
- Login, OTP, or installer automation.
- Cookie, token, or credential storage.

## P0 spike

See `scripts/spike/README.md`.

```bash
chmod +x scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh
./scripts/spike/fix-login.sh --apply
```

The default flow is a manual callback: fix the browser association, log in in the host browser, then pass the `ngm://` URL through the hidden `callback` prompt. Global URL handlers are opt-in only.

## License

MIT. See `LICENSE` when added.
