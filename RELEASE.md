# Prism Isolator 2.0.5-experimental

Private Linux x86_64 test build. It includes stable 2.0.1, the square prism icon, removal of private audio and the native Nix flake contributed by @rbn0000. Experimental enables multiple sessions. Back up profiles, stop sessions and close the manager before switching builds. Each edition shares its existing storage with stable.

## Session ownership

Both editions keep a session reservation during private sandbox teardown after a viewer crash. Starting the same profile and replacing the installation stay blocked while it is reserved. Close any older builds and their sessions before updating. An older orphan has no new reservation. If unsure, save your work and restart the computer before upgrading. Never delete a client lock file.

The Revolution edition now reports a profile in use when the verified Cordial client exits with code 3, even if earlier system bus warnings mention a missing file. Revolution's client recognition limitation remains.

## Fullscreen for Cordial (2.0.4)

With **Session client** set to Cordial and **Auto-play public links** enabled, verified public-place requests now use Cordial’s [supported fullscreen option](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/partydeck.md#start-a-game-from-the-command-line). It targets the private display. The desktop viewer keeps its existing size. Manual launches, the default unchecked option and Sober are unchanged.

Revolution hotfix5’s real F1 action opened the verified Cordial 0.37.8 runtime fullscreen in disposable offline tests. KWin and Xvfb measured 1280×720, and Weston measured 1366×768. All windows started at (0, 0), matched the private display size and had the X11 fullscreen property set.

**Known issue** — Revolution still looks for Sober. It can close and reopen Cordial repeatedly even when the game window is present. Press F3 to stop the macro if that happens. Fullscreen does not resolve client recognition or reconnect. An authenticated join and gameplay remain unverified.

## Public-link routing

The Revolution viewer has a per-session **Auto-play public links** checkbox. Select Cordial first. Prepare the game build and profile using **Open app**. Enable the checkbox to let a verified Revolution public-place request invoke `cordial-shell --play --fullscreen --place-id N`. Cordial performs its normal Play action. No click simulation, ticket forwarding, profile overrides or changes to ordinary launches. The setting starts off and is tied to the current client registration. Other sessions keep their own preferences. Standard only changes version.

In prior 2.0.3 tests of hotfix5, F1 launched the real Cordial 0.37.8 game runtime with the option enabled. Without it, the launcher owned the visible window. With it, the verified owner was `cordial-run` and the X11 class identified Cordial. Revolution’s Linux diagnostic reported Sober absent while this window was present. The macro still waited for Sober. Hotfix6 stopped at its missing-walks check offline.

## Retained from 2.0.2-experimental

The Revolution edition keeps Cordial’s builds, profiles, settings and cache in four persistent directories per session. The verified bundle still runs with Flatpak sandbox restrictions.

Use Update after closing the manager and stopping sessions. Keep the same profile. Files already discarded by the old sandbox cannot be recovered. A first download and sign-in may be needed in each profile. The host keyring stays isolated, so Cordial’s Automatic setting may save sign-ins in a plain file accessible to your Linux user. Protect your backups.

Cordial 0.37.8’s updater verified Roblox 2.751.0.1608 on KWin. After a full stop and restart on standalone X11 it verified the same file again with zero download stages. Two separate profiles kept distinct synthetic markers through ten real launcher starts, offline mode and library restoration. Live sign-in retention and gameplay were not tested.

## Revolution edition

- Sober remains the default when installed and enabled. The installer no longer offers or installs Sober. Missing Sober does not block other clients.
- Install fresh and Update offer verified Cordial 0.37.8 when absent. Later makes no change. Skip future offers remembers the decision. Download and approve allows private network and GPU access for that registration. No game is installed. Use App library to approve or revoke an existing entry.
- Choose a session client in the viewer. Confirming restarts only that session. The private environment mounts runtimes and only the selected, verified Sober deployment when enabled. Restart existing sessions after changing library permissions.
- The experimental adapter accepts a small set of Revolution window and public place requests. It checks the sender’s process tree, Flatpak identity and commit. It never treats Cordial as Sober. Browser tickets and private links are unsupported.

## Limits

In earlier 2.0.1-experimental tests, synthetic requests from verified Revolution runtimes opened, gracefully closed and reopened real Cordial windows. Automatic reconnect, signed-in joins and client recognition by the live macro remain unverified. Sober’s offline startup requires a manifest and the macro requires downloaded walks. Cordial browser login needs an upstream request-bound return mechanism. No global URI handler or token bridge is installed.

The previous build’s pinned Nix packages built and their managers opened on a disposable X display. Native NixOS, GPU gameplay and actual NixOS host services were not tested.
