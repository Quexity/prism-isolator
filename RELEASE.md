# Prism Isolator 2.2.10-experimental

Normal uses private Wayland only, preferring KWin and retrying with available Weston. Revolution still runs on private Xwayland. If both Wayland paths fail validation, the session stops with diagnostics. Xvfb is optional and runs only when X11 is explicitly selected in Dev. Saved Dev display settings and profiles are preserved.

## Previous experimental release 2.2.9

This private test disables WebKitGTK’s DMA-BUF renderer only for the approved Revolution launcher on KWin or Weston with private Xwayland. Test whether Revolution’s window content renders correctly. Standalone X11 and other apps retain their existing settings. See [WebKit issue 280210](https://bugs.webkit.org/show_bug.cgi?id=280210).

## Previous experimental release 2.2.8

New Revolution edition profiles start with Revolution’s dark theme. Prism writes the initial setting before the first launch. Existing profiles and later changes are preserved, and deleting the settings file does not cause Prism to recreate it. A disposable official Hotfix 7 test verified the initial dark setting.

## Previous experimental release 2.2.7

Normal tries private KWin with Xwayland on supported GPU setups. It checks private geometry, DRI3, direct rendering and an actual captured GL frame. If the check fails, it tries Weston when available before standalone X11. Standalone X11 does not provide accelerated DRI3. The host desktop stays unchanged and Dev keeps its saved display choice.

The installer offers the native KWin Wayland compositor for fresh installs and updates. You review and approve any package-manager changes. No Plasma desktop metapackage is requested. APT uses `kwin-wayland` without recommended packages. Fedora and Atomic use `kwin-wayland`, and Arch uses `kwin`. Atomic layering requires booting the approved deployment manually. Both Nix paths declare `kdePackages.kwin` alongside Weston.

Download size depends on the libraries the host already has. Account for the full transaction shown by the package manager, especially on desktops that have few Qt or KDE libraries installed.

[Debian package](https://packages.debian.org/trixie/amd64/kwin-wayland) · [Ubuntu package](https://packages.ubuntu.com/resolute/kwin-wayland) · [Fedora package](https://packages.fedoraproject.org/pkgs/kwin/kwin-wayland/) · [Arch package](https://archlinux.org/packages/extra/x86_64/kwin/)

## Previous experimental release 2.2.6

Prism accepts the root-owned system alias /home → /var/home for session logs and project folder imports. It continues to refuse other symlinks and overlapping import paths. Tests cover a simulated Atomic layout. Native Bazzite testing is pending.

If you previously edited the installed Python files, the managed updater will refuse the modified installation. Preserve your session data and back up your edits separately. Restore the exact files from the installer version you changed and move any backup files out of the managed program directory before running Update. Keep the original installed manifest.

[Stable 2.2.5 release notes](https://github.com/Quexity/prism-isolator/releases/tag/v2.2.5)

## Previous stable release 2.2.5

Stable release for Linux x86-64. This brings the features from 2.2.5-experimental to stable. Before updating from 2.0.1, stop all sessions and close Prism Manager. Choose **Update** in the Revolution Bash installer to keep saved profiles, app data and settings.

### What changed since stable 2.0.1

- **Multi-account sessions.** Start multiple independent Cordial sessions from one manager. Each has its own profile and viewer. Closing a viewer leaves its session running. Use **Startup configuration** to choose whether to open Revolution and send a startup key.
- **Normal and Dev modes.** Normal simplifies setup, targets 40 FPS in Cordial and prefers GPU-backed KWin/Xwayland on compatible NVIDIA systems, with a standalone X11 fallback. Dev exposes display, input and other session controls. Normal prepares Roblox in a new session when the approved Cordial build store is empty.
- **Session memory monitoring.** The manager shows estimated memory use and, for an active memory trial, swap use when available. The opt-in soft target applies to each session when supported. It uses existing swap and can cause disk activity or stutter. One user observed around 1 GB of resident RAM with swap enabled. Results depend on the workload and system.
- **Setup and maintenance.** The Revolution installer provisions the verified Cordial bundle if needed. The manager checks for supported official Revolution releases when enabled and defers installation until sessions are stopped. The release source includes the native Nix flake and the reviewed FHS wrapper.
- **Viewer and Discord controls.** Open apps from the viewer’s icon grid and control sessions remotely with the optional bot. Direct private game-page links work through the approved Cordial integration. Modern Roblox share invites remain unsupported.

### Session client

Normal and Dev use approved Cordial. The legacy client no longer appears in the new-session dialog, viewer, or app library, and saved legacy startup entries are ignored. Existing profiles, installed apps and Revolution’s private compatibility routes are retained.

### Appearance

Dark with Ocean blue is the default; choose System, Light, or Dark and an accent colour in Settings in either mode. Existing appearance preferences are retained. The manager updates immediately. Reopen a viewer to pick up the change. Explicit Light and Dark use Adwaita. Captured content and the private desktop theme are unaffected.

### Manager tabs

The Revolution manager opens on **Sessions**, followed by **Bot**, **Settings**, and **App library**. Leaving Bot or closing the manager applies valid bot setup changes. File pickers and safety confirmations still open when needed.

After first-run Roblox setup succeeds and Cordial opens, Prism offers Quick Sign-in help. A visible viewer shows the notice once. Background sessions leave the help available on their manager card. The illustration shows the actual signed-out Roblox login in an isolated Cordial session, with Quick Sign-in highlighted.

### Discord controls in the Revolution edition

The optional bot offers **/start**, **/stop**, **/restart**, **/config**, **/status**, and **/screenshot**. Session arguments autocomplete. The bot uses Discord embeds and replies directly to commands. Action replies confirm a request, and **/status** shows the current state, available RAM and trial swap estimates, and small previews when enabled. **/screenshot** returns a fresh full-resolution PNG of the running private session, even with the viewer hidden.

1. Create a dedicated bot in the Discord Developer Portal. Invite it to servers you trust with the **bot** and **applications.commands** scopes. Leave privileged intents off.
2. In the **Bot** tab, add each authorised Discord user ID with ✓ or Enter. Enter the bot token in the masked local field and leave the Bot tab to apply. Never paste the token into chat. Clear the token and leave the tab to disconnect and forget it.
3. Only authorized users can run commands in servers the bot joins. Only the requester can use their configuration controls. Direct messages are disabled. Closing Prism Manager disconnects the bot while sessions keep running.

**Normal** posts results in the channel, allows screenshots, and saves the token in the local desktop keyring for reconnecting. Anyone who can see the channel can see posted session names, stats, and images, including sensitive text visible in a screenshot. **Dev** lets you choose private replies, disable screenshots, or use a memory-only connection. Earlier single-server setups stay disconnected until you review the disclosure and close settings with the existing masked token present.

The Bash installer requires **discord.py 2.x** in the manager's system Python for this optional feature. The Revolution Nix package declares it. Keyring reconnect requires an unlocked Secret Service and **secret-tool**. If a keyring is unavailable, use Dev's memory-only option. See the [Revolution edition manual](MANUAL.md#optional-discord-bot) for package names.

### Revolution startup readiness

When a configured session opens Revolution and sends a startup F-key, Prism waits for that process's hotkey, runtime, and frontend readiness signals. It allows a short settling delay and sends one tap to the verified private Revolution window. With Cordial selected, Prism waits for a verified game window and reports a timeout if none appears. Automatic retries remain disabled because the available signals cannot reliably distinguish an ignored keystroke from a macro that has started.
