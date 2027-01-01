<img src="icon.png" alt="" width="80" height="80">

# Prism Isolator

Run separate Roblox accounts through Cordial on one Linux desktop. Prism gives each account its own session, saved profile and viewer, with optional Revolution automation. Close a viewer to leave its session running in the background.

## What you can do

- **Run multiple accounts side by side.** Open a separate session for each account. Sign-in data, app settings and game files are kept in each session’s profile.
- **Set a soft RAM target per session.** Some users have reported around **1 GB of resident RAM** for a session running Roblox, KWin and Revolution with swap enabled. That is a workload observation. The target lets Linux reclaim memory under pressure, so a session can exceed it. Swap uses disk space and can cause stutter or extra CPU and disk activity. GPU VRAM is separate.
- **Control sessions from Discord.** Authorised users can use `/start`, `/stop`, `/restart`, `/config`, `/status` and `/screenshot` while the manager stays open. Configure automatic Revolution startup separately for each session. The optional bot uses the desktop keyring for saved credentials. Public screenshots can reveal anything visible in a session. [Discord bot setup](MANUAL.md#optional-discord-bot)
- **Import compatible Linux apps.** The App library supports several local formats, including Flatpak bundles and AppImages. Experimental development focuses on Revolution with Cordial. Other games and macros depend on what the app can do inside the private desktop. [Supported imports](MANUAL.md#supported-imports)

![Prism manager with one running and one stopped sample session](docs/images/session-manager.png)

*The Sessions tab with sample profiles from an earlier experimental build.*

<!-- Draft review: Add the approved side-by-side account screenshot here once the original can be opened and cropped to just the two game viewers. -->

## Install the Revolution edition

Use the Bash installer on a graphical x86-64 Linux desktop. On NixOS, start with the [Nix installation guide](docs/NIX.md).

1. Download `Prism-Isolator-2.2.5-experimental-Revolution.sh` and check its SHA-256 against the release’s checksum. [Prism 2.2.5 experimental release](https://github.com/Quexity/prism-isolator/releases/tag/v2.2.5-experimental)
2. In a terminal in the download folder, run the read-only prerequisite check, then open the installer menu as your desktop user.

   ```bash
   bash Prism-Isolator-2.2.5-experimental-Revolution.sh --check
   bash Prism-Isolator-2.2.5-experimental-Revolution.sh
   ```

3. Choose **Install fresh** or **Update**. Review any native package transaction before approving it. Setup registers the pinned Cordial bundle if missing. It needs the Flatpak GNOME Platform 50 runtime and working system account policy. The manager checks for an official Revolution bundle at startup when official updates are enabled. Release checks are asynchronous and installation waits for stopped sessions. [Installer options](MANUAL.md#installer-choices)
4. In **Sessions**, create or start a session and open its viewer. Normal mode prepares Roblox when the session’s game store is empty. Follow the first-run notice to use **Quick Sign-in** from another device that is already signed into Roblox. Use **Startup configuration** on the session card if you want Revolution to open or receive your chosen startup key automatically. [First-run setup](MANUAL.md#first-run-cordial-setup)

Private KWin and Weston paths were tested on Siduction with NVIDIA. Other driver and distro combinations vary. See the Nix guide for the narrower NixOS validation record.

## Guides

- [Revolution edition manual](MANUAL.md) for setup, Discord, startup, viewer controls and troubleshooting.
- [Nix installation](docs/NIX.md) for pinned native commands, the NixOS module and the Bash compatibility route.
- [Troubleshooting](docs/TROUBLESHOOTING.md) for TUN/TAP failures and diagnostics.
- [Isolation and trust boundaries](app/Isolation.md) for filesystem, network and account policy details.
- [Build from source](BUILD.md) · [Release history](RELEASE.md) · [Draft release checklist](docs/PUBLISHING.md).
