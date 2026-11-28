# Security

## Runtime model

- The plugin backend does **not** use Decky's `_root` flag.
- It does not modify Nexon client files.
- It does not collect credentials, cookies, or session tokens.
- It does not start a network service or proxy.
- It executes only the official Nexon Plug/NGM with validated `ngm://` or `nexonplug://` URLs.
- The temporary URL bridge is enabled only while the Steam launch wrapper runs and is removed on exit.
- Callback URLs are validated and never logged. The bridge log stores only the scheme and length.
- The temporary bridge removes its `.desktop` files, handler, marker, and matching `mimeapps.list` defaults on exit, and restores a pre-existing `ngm://`/`nexonplug://` default if one was present.
- Stale bridge files are removed on plugin load only when no active marker exists.
- The generated callback handler strips process-injection environment variables (`BASH_ENV`, `ENV`, `LD_PRELOAD`, `LD_AUDIT`, `LD_LIBRARY_PATH`, `PYTHONPATH`, `PYTHONSTARTUP`, and related) before launching Proton. The launch wrapper sanitizes the Python bridge process but preserves Steam's `LD_PRELOAD` for the Proton command so the Steam overlay keeps working.
- Files written by the backend use atomic replacement and restrictive permissions. The state file rejects symlinks, non-regular files, and oversized JSON.
- The shortcut setup is skipped when the saved config hash matches the generated launcher.
- The Decky backend exposes only status, log tail, launch preparation, shortcut state, and bridge cleanup. The unused manual callback API is removed.
- No network service, proxy, telemetry, or background scan runs.

## Residual risks

These are inherent to the environment and cannot be fully fixed inside the plugin.

1. **Custom URL scheme hijacking.** `ngm://` and `nexonplug://` are not authenticated schemes. A malicious local app could register the same scheme and intercept a callback. The plugin limits the window (launcher lifetime, 10-minute marker), validates the URL, and cleans up, but a same-user attacker can still race it.
2. **Token in process arguments.** The callback URL is passed to the official NGM/NexonPlug as a command-line argument. A local process listing could observe it while the callback is delivered.
3. **Token in browser history.** The host browser may keep the final `ngm://` URL in history. The plugin cannot control browser history.
4. **Decky Loader trust.** Decky Loader itself runs plugins with system access. This plugin avoids root, but a compromised Decky Loader or another root plugin is outside this project's boundary.
5. **Nexon server-side controls.** The 24-hour login restriction and account protections are Nexon policies. The plugin does not bypass them.
6. **Build-time dependencies.** `npm audit --omit=dev` reports 0 runtime vulnerabilities. The full audit reports moderate issues in `glob`/`minimatch` through `@decky/rollup`; no fixed version is available. These are build-time only. Use `npm ci --ignore-scripts`, build in CI or a container, and never ship `node_modules`.

## SteamOS and Decky Loader

These are platform-level risks. The plugin cannot fix them.

1. **SteamOS kernel and firmware vulnerabilities.** SteamOS updates ship Linux kernel and graphics fixes. Install SteamOS updates from Valve. The plugin does not patch or replace system libraries.
2. **Compromised certificate authorities.** The October 2026 eMudhra intermediate CA compromise required OS and browser trust-store updates. The plugin makes no TLS connections and does not manage certificates. Keep SteamOS and the browser updated.
3. **Decky Loader trust.** Decky Loader runs every plugin backend as the `deck` user. A malicious or compromised plugin has the same access. Install plugins only from sources you trust.
4. **User-writable plugin directory.** Decky installs plugins under the home directory. Any same-user process can modify plugin files. This is inherent to Decky, not specific to this plugin.
5. **No root.** This plugin does not request `_root` and does not write outside the user's home directory. It avoids `sudo`, systemd units, and system-wide MIME registration.

## Supply chain

- `package-lock.json` is committed.
- Build with `npm ci --ignore-scripts`.
- Release ZIPs contain only `plugin.json`, `main.py`, `bridge_cli.py`, `package.json`, `dist/index.js`, `nexonplug/`, `README.md`, `SECURITY.md`, and `LICENSE`.
- Release assets include `SHA256SUMS`.
- The plugin does not download or execute remote code at runtime.

Verify a release:

```bash
sha256sum -c SHA256SUMS
```

## Reporting

Do not open a public issue for a vulnerability. Use GitHub's private security advisory for the repository, or contact the repository owner directly.
