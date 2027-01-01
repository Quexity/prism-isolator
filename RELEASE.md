# Prism Isolator 2.1.31-experimental

Experimental Linux x86_64 prerelease. It includes stable 2.0.1, the square prism icon, removal of private audio and the native Nix flake contributed by @rbn0000. Experimental enables multiple sessions. Back up profiles, stop sessions and close the manager before switching builds. Each edition shares its existing storage with stable.

Newer Revolution Flatpaks can be imported and opened in the ordinary offline private sandbox. The known official bundles retain the dedicated Sober and Cordial integrations. Bundle integrity, deployment verification and account policy checks still apply.


The viewer skips a redundant full-frame copy when X11 capture already returns RGB.

The private session sidebar reads the app catalogue once per snapshot and loads fallback icons only for open windows that need them.

Normal uses approved Cordial for every session. If Cordial is unavailable, import or approve it in App library, then restart. Sober stays available in Dev with its saved data and preferences.

The viewer’s **Open app** tab shows registered apps as icons. Hover to see an app’s name. In Normal, Ctrl+C and Ctrl+V sync desktop text while Control is on and a private app has focus. Dev retains the clipboard preference and manual buttons.

The manager shows **Installing Revo** during download, private Flatpak verification and installation. Progress is indeterminate. Release checks, no-ops and updates deferred because sessions are busy leave the manager visible.

The viewer shows Running apps and Open app in separate boxes, with square launch buttons. Normal hides the session client selector. Clicking the viewer while Control is off briefly highlights the Control button when GTK animations are enabled. Rename any session from its manager card, including Default, without moving its data or restarting it.

Revolution toolbar F-keys now send two complete taps, 400 ms apart, when Revolution is selected or already focused in Session hotkeys. Dev can turn off **Double-tap Revolution F-keys**. A macro can toggle twice if it recognises both taps. Physical keys and **Close Sober before next F1** still send one tap.

After a successful Install fresh or Update from the interactive installer menu, Prism opens its manager automatically. Scripted installs and updates leave opening the manager to the caller.

Each session card has **Startup configuration**. It can open one approved Revolution app and optionally send a selected F-key once when client setup and private window checks pass. Both options default to off. The manager can cancel pending startup. Prism does not retry a start key when Revolution's state is ambiguous.

Session cards sample RAM about every ten seconds. A verified trial scope shows a working-set estimate (charged memory minus inactive file cache) and actual swap. Other sessions show proportional resident memory (PSS) for the verified worker and its descendants, including the private compositor. Estimates exclude GPU VRAM and can differ by method. Incomplete or unreadable samples appear as unavailable.

The Revolution manager has optional **Discord bot** controls for one authorized user in one server. Settings accepts a bot token in a masked field, with optional desktop keyring storage for reconnecting on future launches. The manager handles session start, stop, restart, startup configuration and opt-in full-resolution private screenshots. Remote actions stop when the manager closes. See the Discord setup guide in the README.

The optional Discord bot now supports **/status**. It sends private session cards with state, available RAM and trial swap readings, plus small previews when screenshot sharing is enabled.

Discord replies are private by default. **Post successful bot results in the channel** shares results while keeping controls requester-only. Screenshot sharing remains a separate opt-in.

Public Discord results now reply directly to the slash command, with no private acknowledgement. Session actions, screenshots and startup configuration identify the selected session.

Startup waits for Revolution’s current-process hotkey, runtime, and frontend readiness signals, then settles briefly before sending one verified private key tap. With Cordial selected, Prism then waits for a verified game runtime window or reports a timeout. Automatic retries remain disabled because the runtime does not provide a verified idle signal.

Discord replies use native embeds with status colours, timestamps and a Prism footer. Screenshots are displayed inline. Action requests remain distinct from confirmed session state.

Discord bot setup accepts a list of authorized users and works across the servers the bot joins. Normal enables public results, screenshots and keyring reconnect. Dev keeps individual switches. Existing single-server setups require confirmation before reconnecting.

Discord bot settings apply on Close. A masked token enables the bot, and clearing the token disconnects it and forgets saved credentials.

## Private session memory trial

In either mode, open Settings → Session memory trial to opt in. The starting recommendation is a 2 GiB soft target with a 512 MiB swap ceiling. This setting applies independently to each newly started session. Stop the session, turn the trial off, and start it again to return to ordinary reclaim.

The trial requires a systemd user manager, a dedicated cgroup v2 scope and active swap. Unsupported setups show a message and start normally. The kernel can reclaim or swap under memory pressure. Disk activity, faults and stutter may increase. Start with an attended comparison before trying an overnight run. This trial leaves GPU memory and global swap policy alone and cannot prevent system-wide OOM. Copy diagnostics reports measured cgroup usage, file cache and swap when the scope is verified.

## Assisted installation

Install and Update offer missing native packages through the existing approval flow. Mutable systems require a terminal for sudo. Fedora Atomic previews the next deployment and requires manual reboot. NixOS uses the declarative module. The installer never changes packages for `--check`.

The Revolution installer includes verified Cordial in Install fresh and Update. The selected action downloads and registers it when missing. It reuses approved registrations and preserves archived or revoked entries. Use `--skip-cordial` to skip it for one invocation. Native Nix discloses and confirms this setup when the graphical manager first opens without Cordial.

Manager Settings checks the official Revolution GitHub release once per manager start, in the background. Install fresh, Update and native first-launch setup disclose and enable official installs and updates when no policy is set. An existing opt-out stays off. Change this in **Official Revolution update policy**. Prism downloads and verifies the official Flatpak and your account policy before enabling the existing private integration permissions. Updates wait until all sessions are stopped. If deferred, close and reopen the manager after stopping them. The same app registration and preferences are retained. Unrecognized existing versions, revoked access and ambiguous registrations require review in App library. Turning off the policy stops future updates. Use App library to revoke existing access.

## Hidden viewer efficiency

Hidden and minimized viewers skip periodic widget refreshes and avoid scaling an in-flight frame for display. Manager thumbnails, session commands, background window recognition and Cordial telemetry continue. The viewer refreshes its controls when shown again.

## Cordial recognition on private Xwayland

In Dev, select the private Wayland backend and enable **X11 macro recognition** in the viewer. Recognition also covers an already-open Cordial game started from Prism's private launcher. It requires a selected, approved Cordial client, one verified Cordial game window and a verified window belonging to an approved Revolution process. Revoking consent or closing Revolution restores the game's original X11 class when the same window is still present. Start or stop the macro yourself. Normal automatically tries private GPU KWin/Xwayland on compatible configurations and falls back to standalone X11.

## Normal and Dev modes

Fresh installs and upgrades without an explicit choice use Normal. Existing explicit modes and individual Dev preferences are preserved. To switch modes, stop all sessions and open **Settings → Mode**.

Normal uses 1366 × 768 with Adwaita for private GTK apps. With native KWin configured and one accessible render node bound to the NVIDIA driver, it tries private GPU KWin/Xwayland. Startup checks require DRI3, direct NVIDIA rendering, the requested geometry and a healthy framebuffer. If startup fails or hardware is ambiguous, it uses standalone X11. See **Copy diagnostics** for the effective backend and reason. Dev keeps the configured backend.

Normal requests 40 FPS for approved selected Cordial. Dev offers Automatic or 10–240. The cap applies at launch via a temporary FastFlags file. Existing saved flags stay intact.

In the Revolution edition, approved Cordial automatically prepares empty stores, plays supported links from approved Revolution and enables verified macro recognition in Normal. Revoked or unapproved clients cannot use this setup.

Live testing verified signed-in public and intended private-server arrival using Revolution hotfix7 and a direct game-page `privateServerLinkCode` link. Cordial 0.37.8 does not accept modern Roblox `/share` invites.

## First-run Cordial setup

When Normal starts with approved Cordial and an empty Roblox store, Prism runs Cordial's verified updater automatically. The viewer greys out and shows **Running setup** with the reported phase. Cordial 0.37.8 emits phase names without byte totals, so the progress bar pulses. Cordial opens automatically after success. Existing build data is kept. Stop the session to cancel, or stop and start to retry a failure. Dev can still open its chosen client and use Cordial's own download workflow. Complete sign-in manually if prompted.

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

- In earlier experimental builds, Sober was the default when installed and enabled. Normal now uses Cordial only. Sober remains optional in Dev, and the installer does not offer or install it.
- Install fresh and Update offer verified Cordial 0.37.8 when absent. Later makes no change. Skip future offers remembers the decision. Download and approve allows private network and GPU access for that registration. No game is installed. Use App library to approve or revoke an existing entry.
- Choose a session client in the viewer. Confirming restarts only that session. The private environment mounts runtimes and only the selected, verified Sober deployment when enabled. Restart existing sessions after changing library permissions.
- The experimental adapter accepts a small set of Revolution window and public place requests. It checks the sender’s process tree, Flatpak identity and commit. It uses the real Cordial identity for all ownership and security checks. That version rejected private links. Browser tickets remain unsupported.

## Limits

In earlier 2.0.1-experimental tests, synthetic requests from verified Revolution runtimes opened, gracefully closed and reopened real Cordial windows. Automatic reconnect and sustained multi-instance gameplay remain unverified; see the X11 macro recognition section for the newer results. Sober’s offline startup requires a manifest and the macro requires downloaded walks. Cordial browser login needs an upstream request-bound return mechanism. No global URI handler or token bridge is installed.

The pinned Nix flake evaluated and both 2.0.8 native packages built in an isolated Nix test store on Siduction. Both managers opened on a disposable X display; Revolution displayed the Cordial consent dialog and Standard did not. The prompt was dismissed without download. This is not a live NixOS host or actual Cordial installation test. Native NixOS services, GPU gameplay and the full setup transaction remain unverified.
