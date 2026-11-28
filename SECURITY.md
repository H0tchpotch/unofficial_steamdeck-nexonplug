# Security

## Runtime model

- The plugin backend does **not** use Decky's `_root` flag.
- It does not modify Nexon client files.
- It does not collect credentials, cookies, or session tokens.
- It does not start a network service or proxy.
- It executes only the official Nexon Plug/NGM with validated `ngm://` or `nexonplug://` URLs.
- The temporary URL bridge is enabled only while the Steam launch wrapper runs and is removed on exit.
- Callback URLs are validated and never logged. The bridge log stores only the scheme and length.
- The backend strips process-injection environment variables (`BASH_ENV`, `ENV`, `LD_PRELOAD`, `LD_AUDIT`, `PYTHONPATH`, `PYTHONSTARTUP`, and related) before launching Proton.
- Files written by the backend use atomic replacement and restrictive permissions.

## Residual risks

These are inherent to the environment and cannot be fully fixed inside the plugin.

1. **Custom URL scheme hijacking.** `ngm://` and `nexonplug://` are not authenticated schemes. A malicious local app could register the same scheme and intercept a callback. The plugin limits the window (launcher lifetime, 10-minute marker), validates the URL, and cleans up, but a same-user attacker can still race it.
2. **Token in process arguments.** The callback URL is passed to the official NGM/NexonPlug as a command-line argument. A local process listing could observe it while the callback is delivered.
3. **Token in browser history.** The host browser may keep the final `ngm://` URL in history. The plugin cannot control browser history.
4. **Decky Loader trust.** Decky Loader itself runs plugins with system access. This plugin avoids root, but a compromised Decky Loader or another root plugin is outside this project's boundary.
5. **Nexon server-side controls.** The 24-hour login restriction and account protections are Nexon policies. The plugin does not bypass them.
6. **Build-time dependencies.** `npm audit --omit=dev` reports 0 runtime vulnerabilities. The full audit reports moderate issues in `glob`/`minimatch` through `@decky/rollup`; no fixed version is available. These are build-time only. Use `npm ci --ignore-scripts`, build in CI or a container, and never ship `node_modules`.

## Supply chain

- `package-lock.json` is committed.
- Build with `npm ci --ignore-scripts`.
- Release ZIPs contain only `plugin.json`, `main.py`, `bridge_cli.py`, `package.json`, `dist/index.js`, `nexonplug/`, `README.md`, and `LICENSE`.
- Release assets include `SHA256SUMS`.
- The plugin does not download or execute remote code at runtime.

Verify a release:

```bash
sha256sum -c SHA256SUMS
```

## Reporting

Do not open a public issue for a vulnerability. Use GitHub's private security advisory for the repository, or contact the repository owner directly.
