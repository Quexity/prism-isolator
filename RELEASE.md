# Prism Isolator 2.1.9-experimental

Experimental Linux x86_64 prerelease. It includes stable 2.0.1, the square prism icon, removal of private audio and the native Nix flake contributed by @rbn0000. Experimental enables multiple sessions. Back up profiles, stop sessions and close the manager before switching builds. Each edition shares its existing storage with stable.

Newer Revolution Flatpaks can be imported and opened in the ordinary offline private sandbox. The known official bundles retain the dedicated Sober and Cordial integrations. Bundle integrity, deployment verification and account policy checks still apply.

The native Nix Revolution package now offers the same optional verified Cordial setup when opening its graphical manager. It uses the existing app catalogue, skip preference, and account policy checks.

## Hidden viewer efficiency

Hidden and minimized viewers skip periodic widget refreshes and avoid scaling an in-flight frame for display. Manager thumbnails, session commands, background window recognition and Cordial telemetry continue. The viewer refreshes its controls when shown again.

## Cordial recognition on private Xwayland

In Dev, select the private Wayland backend and enable **X11 macro recognition** in the viewer. Recognition also covers an already-open Cordial game started from Prism's private launcher. It requires a selected, approved Cordial client, one verified Cordial game window and a verified window belonging to an approved Revolution process. Revoking consent or closing Revolution restores the game's original X11 class when the same window is still present. Start or stop the macro yourself. Normal continues using standalone X11.

## Normal and Dev modes

Stop all sessions and open **Settings → Mode** in the manager. This choice applies to every session. Upgrades from per-session modes start in Dev until you choose a global mode. The old mode markers and individual Dev settings stay on disk. Normal uses 1366 × 768 and requests Adwaita for private GTK apps. With native KWin configured and a single detected NVIDIA RTX 3070 matching the verified PCI ID, Normal tries private GPU-backed KWin/Xwayland. Other setups use standalone X11. If private GPU startup checks fail, Prism retries standalone X11 before launching apps. Normal requires Xvfb for this fallback. Copy diagnostics shows the backend and reason. Dev still uses the saved backend. Revolution edition asks for consent to enable all three Cordial options for the approved selected client and to download and verify Roblox at session startup if that client’s private build store is empty. Setup runs once per start. Use the manual Prepare button to retry a failed download. Dev restores saved display and Cordial settings and offers the installed system GTK themes for the private session.

Normal requests a 30 FPS cap for the approved selected Cordial Android client. Dev offers Automatic or a cap from 10 to 240. Automatic uses Cordial's saved settings. A numeric cap applies at the next session start, using a private temporary copy of the default Cordial profile's FastFlags. Other flags are preserved and the saved file is unchanged. Use Automatic in Dev to edit flags with Cordial. This setting does not control viewer FPS, other clients or non-GTK themes. Live game FPS still needs verification in Prism.

Tobias verified signed-in public and intended private-server arrival using Revolution hotfix7 and a direct game-page `privateServerLinkCode` link. Cordial 0.37.8 does not accept modern Roblox `/share` invites.

## First-run Cordial setup

With approved Cordial selected, use **Prepare Roblox in Cordial** in the viewer and confirm the download. Close any running Cordial window first. The pinned Cordial updater downloads and verifies Roblox in this session's private storage when its build store is empty. Existing or ambiguous build data is left to Cordial's own launcher, including repair when needed. When setup succeeds, Cordial opens. Use **Play** and complete Quick Sign In in Roblox if prompted. Cordial 0.37.8 exposes no documented command to open Quick Sign In or query signed-in state for this flow.

## Bazzite and Fedora Atomic paths

The private launcher recognizes `/home → /var/home` and `/usr/local → /var/usrlocal` while retaining existing installer and profile paths. The launcher creates a private `xdg-open` shim at the mapped destination without mounting the host's local tools. Flatpak import uses the same account policy checks.

The sandbox argument tests cover both home spellings and the ordinary directory layout. Native Atomic validation is pending. On Bazzite, run the matching installer with `--check`, then try a disposable session using your normal login environment. Confirm that the viewer opens, a trusted test app starts and the session stops cleanly. If it fails, share the filtered **Copy diagnostics** output. Check profile retention separately after an upgrade.

## Private server links in the Revolution edition

Select the approved Cordial 0.37.8 client in the viewer. Prepare Roblox in Cordial first. Enable **Auto-play private links** for this session and, on standalone X11, **X11 macro recognition**. Enter a direct game-page private link in Revolution under **Settings → Game → Join**. Turn off **Fallback To Public Server** in Revolution for private-only play. Public auto-play is independent. Use English in Roblox if Revolution attaches but cannot recognize the screen.

Private auto-play starts off. Prism accepts an approved Revolution request with a positive numeric place ID and a single `linkCode` of 1–128 ASCII letters, digits, underscores or hyphens. It sends Cordial the [documented private join](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/join-box.md) with both fields. It never retries a private request as public. Revolution may independently issue a public request if its fallback is enabled. Share URLs, access codes, login tickets and extra parameters are unsupported.

**Keep invites private.** Cordial takes the link as a process argument, which may be readable by local processes with sufficient access. Prism logs fixed routing and recognition results without the link or code. Avoid sharing command lines or raw client logs. Use **Copy diagnostics** for filtered status. A route accepted message means Prism accepted the request. It cannot confirm access to the server.

A disposable, offline X11 test used Revolution 0.9d-hotfix5 and synthetic private and public destinations. Signed-in arrival, gameplay, reconnect and other macro versions require separate verification. Standard retains its existing behavior.

## Cordial FPS (2.1.1)

The Revolution viewer shows the approved Cordial game's roughly 30-second average present rate, including idle time. It shows unavailable for unsupported clients, stale readings or overlapping game samples. This rate counts runtime present calls. Actual displayed frames and viewer refresh can differ.

## Flatpak import prerequisites

Setup now checks for the AccountsService AppFilter interface supplied by the full Malcontent package. If the account interface is reachable and AppFilter is missing, the existing package preview includes Malcontent. A failed or denied policy read still blocks import. It does not trigger package installation.

## User-approved Revolution bundles

In App Library, select the newer Revolution bundle and choose **Approve Revolution integration**. Review its ref, digest and commit. This enables private network, GPU, private Sober data and the existing scoped sign-in and client routing for that exact registration. Restart affected sessions before using it. Revoke in the same menu and end running sessions to remove permissions already granted to running apps. New or changed bundles require their own approval.

## X11 macro recognition (2.0.6)

For **standalone X11**, prepare Cordial with an ordinary launch first. Select Cordial in the viewer, enable **Auto-play public links**, then check **X11 macro recognition** before F1. The second checkbox defaults off and is saved per session and client registration. It temporarily changes the X11 window class on the verified game runtime launched by Revolution for a public place. Other X11 apps on this private display can also see that class. Uncheck it to restore the original class. The launcher, title, Flatpak identity, Sober sessions and host remain unchanged. Stop with F3 if the macro retries. Signed-in gameplay and reconnect require separate testing.

Only the Revolution edition offers this option. Standard receives the version bump. Wayland recognition is outside this experiment. No alternate Flatpak command responses or third-party compatibility scripts are used.

In paired offline Xvfb tests, Revolution 0.9d-hotfix5 waited for Sober with recognition off. With recognition enabled it attached to the Cordial 0.37.8 runtime and began capture. One capture error triggered a successful retry. F3 stopped the macro, and clearing the checkbox restored the same window’s original class. These short tests cover attachment and capture startup only. The maintainer subsequently confirmed the X11 Cordial macro works in his installed 2.0.6 session. These tests do not establish sustained capture quality, hotfix6, multi-instance stability or reconnect. Earlier tests starting directly with a place on an unprepared profile saw runtime exits. Use an ordinary first launch before F1.

## Session ownership (2.0.5)

Both editions keep a session reservation during private sandbox teardown after a viewer crash. Starting the same profile and replacing the installation stay blocked while it is reserved. Close any older builds and their sessions before updating. An older orphan has no new reservation. If unsure, save your work and restart the computer before upgrading. Never delete a client lock file.

The Revolution edition now reports a profile in use when the verified Cordial client exits with code 3, even if earlier system bus warnings mention a missing file.

## Fullscreen for Cordial (2.0.4)

With **Session client** set to Cordial and **Auto-play public links** enabled, verified public-place requests now use Cordial’s [supported fullscreen option](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/partydeck.md#start-a-game-from-the-command-line). It targets the private display. The desktop viewer keeps its existing size. Manual launches, the default unchecked option and Sober are unchanged.

Revolution hotfix5’s real F1 action opened the verified Cordial 0.37.8 runtime fullscreen in disposable offline tests. KWin and Xvfb measured 1280×720, and Weston measured 1366×768. All windows started at (0, 0), matched the private display size and had the X11 fullscreen property set.

**With recognition off**, Revolution still looks for Sober. It can close and reopen Cordial repeatedly even when the game window is present. Press F3 to stop the macro if that happens. Fullscreen does not resolve client recognition or reconnect. An authenticated join and gameplay remain unverified.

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
- The experimental adapter accepts a small set of Revolution window and public place requests. It checks the sender’s process tree, Flatpak identity and commit. It uses the real Cordial identity for all ownership and security checks. That version rejected private links. Browser tickets remain unsupported.

## Limits

In earlier 2.0.1-experimental tests, synthetic requests from verified Revolution runtimes opened, gracefully closed and reopened real Cordial windows. Automatic reconnect and sustained multi-instance gameplay remain unverified; see the X11 macro recognition section for the newer results. Sober’s offline startup requires a manifest and the macro requires downloaded walks. Cordial browser login needs an upstream request-bound return mechanism. No global URI handler or token bridge is installed.

The pinned Nix flake evaluated and both 2.0.8 native packages built in an isolated Nix test store on Siduction. Both managers opened on a disposable X display; Revolution displayed the Cordial consent dialog and Standard did not. The prompt was dismissed without download. This is not a live NixOS host or actual Cordial installation test. Native NixOS services, GPU gameplay and the full setup transaction remain unverified.
