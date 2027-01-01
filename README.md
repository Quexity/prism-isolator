# Prism Isolator 2.1.27-experimental

A local Linux desktop viewer for Cordial and other trusted X11 apps. Normal uses approved Cordial, and Dev can use Sober. There is no Revolution downloader, update check, installation or automatic registration. App library buttons open local file pickers. They do not transmit any files.

The viewer’s **Open app** tab shows registered apps as icons. Hover to see an app’s name. In Normal, Ctrl+C and Ctrl+V sync desktop text while Control is on and a private app has focus. Dev retains the clipboard preference and manual buttons.

## Install

Normal is the default when no mode has been chosen. Stop all sessions to switch using **Settings → Mode**.

Run the matching installer as your regular user. Sober is optional and never installed or offered by this build. To use it, install stable org.vinegarhq.Sober manually from official Flathub.

    bash Prism-Isolator-2.1.27-experimental-Revolution.sh --check
    bash Prism-Isolator-2.1.27-experimental-Revolution.sh

## Optional clients

Normal uses approved Cordial. Dev retains its saved client selection and defaults to Sober when no Dev choice is saved. **App library → Enable Sober for all sessions** controls availability. Disabling preserves the installation, data and running windows. Stop and restart existing sessions to remove mounts and apply changes fully. Re-enable after installing stable Sober and restore its library entry if removed. Use `--without-sober` to persist a disabled preference.

**Cordial** is included with the Revolution edition. Install fresh and Update download and register the verified [Cordial 0.37.8](https://github.com/luohoa97/cordial/releases/tag/v0.37.8) Flatpak when missing. Setup requires GNOME Platform 50 and checks the pinned x86_64 asset digest, deployment commit and account policy. The registration allows outbound networking only through the private session and GPU rendering. The installer does not download Roblox. Existing approved registrations are reused. Resolve archived, unapproved or ambiguous entries in App library. Use `--skip-cordial` to skip Cordial for one installer run.

The native Nix Revolution package completes the same setup when you open the graphical manager and confirm setup. The Nix build performs no downloads for Cordial.

**Cordial storage** stays in each session’s `profile/.var/app/io.github.luohoa97.Cordial/`. The pinned client can use only its data, config, cache and state directories there, including in offline mode. The app installation is shared, but each session needs its own game build. Changing clients, removing a library entry or revoking network access keeps those files. The previous sandbox’s temporary files disappear when the client exits. You may need one more download and sign-in per session after upgrading.

**Sign-in privacy.** Prism keeps the host keyring and Secret portal inaccessible. Cordial 0.37.8’s Automatic setting can store sign-ins in a plain file readable by your Linux user. Protect the session directory and any backups. Choose keyring-only storage in Cordial if you prefer to sign in each time. Prism does not choose a storage mode or transfer account data.

**Session client** in the viewer selects the target for this session's supported Revolution requests. A change asks to restart the private session and closes its apps. Cancel leaves the existing session alone. A missing or revoked target never switches silently. The alternative uses a private Revolution-only launcher for the known xdg-open and flatpak-spawn forms. Private joins require the separate consent described below. A matching close or replacement requires one verified Cordial window and a graceful exit. Unsupported arguments, share links, login tickets and other callers are rejected. An application using an absolute command outside these routes may fail.

For private **standalone X11** or **Xwayland**, prepare Cordial with an ordinary launch first. Select Cordial in the viewer, enable **Auto-play public links**, then check **X11 macro recognition** before F1. The recognition checkbox defaults off and is saved per session and client registration. It temporarily changes the X11 window class on one verified game runtime while an approved Revolution window is present. This includes a game already open in the selected Cordial launcher. Other X11 apps on this private display can also see that class. Uncheck it to restore the original class. The launcher, title, Flatpak identity, Sober sessions and host remain unchanged. Stop with F3 if the macro retries. Signed-in gameplay and reconnect require separate testing.

**Auto-play public links** is off by default. Open Cordial normally first to install the Roblox build and prepare your profile. Select Cordial under **Session client**, confirm the session restart if prompted and enable this checkbox below the selector. The next verified Revolution request for a public numeric place uses Cordial’s [documented Play command](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/adr/ADR-058-partydeck-and-gamescope.md) with that place ID and the [fullscreen flag](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/partydeck.md#start-a-game-from-the-command-line). It fills the private display and leaves the desktop viewer at its existing size. The checkbox applies immediately to this session and registration. Turn it off to return to the link waiting banner. Ordinary **Open app** still opens the launcher. This does not enable private links, log you in or guarantee that Revolution recognizes Cordial’s game window.

## First-run Cordial setup

When Normal starts with approved Cordial and an empty Roblox store, Prism runs Cordial's verified updater automatically. The viewer greys out and shows **Running setup** with the reported phase. Cordial 0.37.8 emits phase names without byte totals, so the progress bar pulses. Cordial opens automatically after success. Existing build data is kept. Stop the session to cancel, or stop and start to retry a failure. Dev can still open its chosen client and use Cordial's own download workflow. Complete sign-in manually if prompted.

## Private server links in the Revolution edition

Select the approved Cordial 0.37.8 client in the viewer. Prepare Roblox in Cordial first. Enable **Auto-play private links** for this session and, on standalone X11, **X11 macro recognition**. Enter a direct game-page private link in Revolution under **Settings → Game → Join**. Turn off **Fallback To Public Server** in Revolution for private-only play. Public auto-play is independent. Use English in Roblox if Revolution attaches but cannot recognize the screen.

Private auto-play starts off. Prism accepts an approved Revolution request with a positive numeric place ID and a single `linkCode` of 1–128 ASCII letters, digits, underscores or hyphens. It sends Cordial the [documented private join](https://github.com/luohoa97/cordial/blob/v0.37.8/docs/join-box.md) with both fields. It never retries a private request as public. Revolution may independently issue a public request if its fallback is enabled. Share URLs, access codes, login tickets and extra parameters are unsupported.

**Keep invites private.** Cordial takes the link as a process argument, which may be readable by local processes with sufficient access. Prism logs fixed routing and recognition results without the link or code. Avoid sharing command lines or raw client logs. Use **Copy diagnostics** for filtered status. A route accepted message means Prism accepted the request. It cannot confirm access to the server.

**Browser sign-in is unavailable through Prism for Cordial.** The upstream browser Play ticket cannot be bound to a validated origin or request state. Do not paste tickets into input fields or diagnostics. No browser protocol handler is installed. Only the existing Revolution callback integration is provided.

## Installer choices

Run the matching Bash script without arguments. In a foreground terminal, choose a number and press Enter. If a file manager runs the script without a terminal, GTK 3 shows the same choices. The desktop must allow executable scripts to run. Enter or closing a confirmation cancels by default.

- **Install fresh** asks before installing. On an existing managed installation it replaces the launcher and redetects the compositor. It preserves profiles, the app library, settings, installed apps and dependencies.
- **Update** replaces the managed program from this installer and keeps the current compositor selection. It requires a managed installation. No release is downloaded.
- **Uninstall** asks before removing only the managed launcher, menu entry, command and icon. Saved data, apps, dependencies and logs remain. The installed command’s `uninstall` action also asks for confirmation.

Close this edition’s manager and stop its sessions before changing an installation. The installer refuses modified or unrecognized files. It never stops running sessions. On a replacement failure it attempts to put the old installation back.

### Scripts and unattended use

With neither a foreground terminal nor a usable graphical display, a menu request exits without making a selection. Use `--check` or `--readme` to inspect this installer. Use `--upgrade` (alias `--update`) for a managed update. Explicit `--fresh --yes` or `--uninstall --yes` (alias `--remove --yes`) confirms that operation without prompting. Existing scripts that run the installer with no action, installation options alone, or bare `--remove` should supply the explicit action and confirmation for unattended use. The installed command also accepts `uninstall --yes`.

The confirmation flag never approves system package changes or other separate consent prompts. Use a terminal for assisted dependency installation. Runtime-only options such as `--local-x11` and `--local-schemas` remain separate. Add `--no-x11` to an install or update to skip optional X11 provisioning.

The original standalone project can stay on disk. Existing private data and the project folder are retained.

The app menu entry is **Prism Isolator**. The Revolution edition retains the existing `~/.local/bin/revolution-isolated` command for compatibility. Its data and menu ID are separate from the standard edition. Open it to manage your sessions. It launches no apps until you press Start. **Default** uses your existing private profile and original registration list in place. No copies or resets are required. The optional spinning gears demo uses the Default slot. When Dev selects Sober, the launcher checks for a conflicting Sober instance. You may have to sign in inside this separate profile. Never enter credentials into an untrusted guest.

## Copy diagnostics

Click **Copy diagnostics** on the affected session, even after stopping it. Keep the manager active while it collects the report. Paste into a local editor and review before sharing. The desktop clipboard and clipboard history may retain it. Nothing is uploaded. A copy replaces the current clipboard.

Each session records local filtered output from the apps it launches, including available process exit codes. Reports include UTC time, version, selected display, recent failures, up to three surrounding lines on either side, and relevant launch and display information. Look at timestamps for previous runs. The selected settings may differ from a previous run. The session log records the actual compositor when available. Reports are capped at 24 KB. App output rotates at about 64 KiB and session output at about 256 KiB, with one previous file each. At most 32 distinct app streams are recorded per run. Older files are pruned at startup. Readable log tails are limited to 64 KiB and 850 lines per file.

The filter removes recognizable credentials, private links, addresses, paths and long identifiers. Some useful details may be omitted. Arbitrary text, names and values printed by apps may still be sensitive or misleading. Review the report before sending. Apps that suppress output or write exclusively to their own files may provide no details. Forced shutdown can prevent final exit messages. The collector never searches profiles or system journals.

## Revolution preset files

Enable **Control** in the active viewer and choose **Settings → Presets → Import Preset**. In the desktop picker, choose one trusted UTF-8 .yaml or .yml file up to 1 MiB. Linked files and linked directories are refused. Choose **Send this preset**, then enable Control again if needed, enter a preset name and confirm in Revolution. The file contents go through that viewer’s private pipe. A randomly named temporary copy inside the private runtime expires after 90 seconds or when the session ends. The imported preset remains in that session. The file chooser does not validate the contents on Revolution’s behalf.

**Export to File** creates a new timestamped Preset-*.yaml in that session’s private profile under .local/share/RevolutionMacro. Find the profile beside the logs directory shown by the session status tooltip. Keep exported files private. The private file service only responds to the supported Revolution builds. It needs the Flatpak sandbox helper service from the system Flatpak installation for GTK icon loading. No desktop bus or home directory is mounted.

The Revolution edition also captures available Sober output and process status when launched through the private protocol helper. If rejoin stalls, copy diagnostics soon after the failure, before relaunching multiple times. Report whether Sober was already open. Avoid sharing unfiltered files, session links or sign-in data.

## Experimental sessions

This build enables all saved sessions, New session and Restore. Use the ID from list to address a specific session. Close every manager and stop all sessions of this edition before changing builds. An upgrade replaces that edition’s launcher in place. Back up your data before testing. Do not run stable and experimental against the same profiles concurrently.

- **Start** runs one session in the background. The first preview appears once it is ready. The manager requests a thumbnail every 20 seconds while open. Click the thumbnail or **Open viewer** for the live display. Close the viewer or manager without stopping apps. No thumbnail history is saved.
- **Stop** closes only that session and its private apps. Session workers still depend on the host graphical login. Logging out, powering off or terminating a worker ends its session.
- Each viewer has its own controls and F-key target. Only one active viewer can exchange text with the desktop at a time. Browser sign-in is tied to the requesting Revolution process. Watch which viewer you are controlling. Do not give untrusted apps access to a shared private display.
- Use the status tooltip for the log path. Additional sessions live in sessions-v1 under the existing state directory. Do not move the directory while sessions are running.

## Sober relaunch

Private Roblox protocol links use the same X11 authorization as the initial Sober launch. The helper checks for an immediate launch error for up to 1.25 seconds and then returns if the process is still running. A successful dispatch does not guarantee a login, game connection or successful automatic rejoin. The launcher does not kill or restart Sober on its own.

## Choose and open apps

1. In the manager, open **App library**. Choose **Flatpak**, **AppImage**, **.deb**, **.py** or **Folder**. Choose only trusted software. For folders, select the project directory, then choose the Python entry script from its tree. All files including hidden files become part of the snapshot. Keep secrets and virtual environments out of it.
2. Check the preview, launch target, scope, architecture, version or branch, and SHA-256. The digest identifies the copy. Compare it to the publisher's release. File structure alone cannot authenticate a publisher. Cancel discards staging files. Confirming registers a private copy. No selected program is run at import.
3. Open the viewer. Under **Open app**, select an app and click **Open**. The left panel lists running apps. **Focus** raises a private window. **×** asks a verified window to close normally, allowing prompts or refusal. For multiple windows, focus the one to close first. Window actions need the private X server to associate a window with the app process. Splash screens, daemonized apps, other client processes and windows without a close handler may need manual interaction inside the display. Window icons have a generic fallback.
4. In **App library**, choose the session and app. Use **Edit app** to rename, change a folder entry or a supported Debian executable, set arguments for native formats, and choose autostart. A dot marks autostart. Quote arguments with spaces. There is no shell expansion. Changes apply on the next launch. Close the guest normally before relaunching. Sober starts first if enabled. Imported apps start only after Open or explicit autostart opt-in.
5. **Remove from library** hides the entry from launch lists and startup across all sessions. **Restore…** brings back the saved entry and each session’s settings. Running windows, private app installations, files and data stay in place. The Revolution edition still requires Sober as a dependency even if hidden. For a new version, remove the registration and import the new bundle. To return to the old version, remove the replacement before restoring the old entry. A new import has a new registration ID.

The library and viewer look for local desktop metadata, theme icons, installed Flatpak exports and bounded PNGs in private bundles. Window icons take priority for running apps. Missing or unsupported artwork falls back to a type icon.

Select **Control off · Enable** to forward the keyboard and pointer into the private display. The green button shows **Control on · Release**. Click again to release control. Leaving or closing the viewer releases held inputs and pauses the clipboard. The top bar keeps F1–F12 and the destination picker. Closing the viewer keeps the apps running. Return to the manager to reopen, change display, restart or stop the session.

Hold the right mouse button inside the picture and drag to turn a camera. Movement scales with the displayed picture and continues across its margins. The desktop cursor stays free. At a screen edge, release, reposition and drag again. If the viewer loses focus or capture, turn **Control** back on before continuing.

The private core keyboard tracks Shift, Control, Alt and Caps Lock. A UK primary layout is detected by Shift+3 at startup. Standalone X11 and supported Xwayland servers apply the private GB keymap. This needs setxkbmap and for Xwayland the -nokeymap option. Start with the intended layout active. Multiple groups, compose sequences, input methods and other national layouts have not been fully tested.

## Revolution account sign-in

Open the imported official Revolution app, turn on **control**, and click its account gear and **Sign In**. Approve **Open browser** only if you initiated this request. The normal browser opens the Revolution dashboard using your desktop OpenURI portal. Return to the private viewer to check the account status. Re-enable control as needed. After approval, you can hide the viewer while signing in. Reopen it to check progress or choose **Cancel sign-in**. Begin again if you decline, stop the session or take longer than two minutes. Do not share callback URLs. No additional browser or server installation is needed.

The viewer accepts a request only from the private trusted app process tree. The browser gets a fresh loopback callback with the required exact /callback path and an unpredictable one-use query parameter. One valid response goes to the original Revolution listener. The desktop browser, portal and provider may retain navigation history. The launcher does not persist the callback, forward browser cookies or open arbitrary addresses. This does not handle Roblox login, account credentials, or diagnostic reports.

Verified with an offline hotfix5 client and mock browser. Actual Discord and Patreon authentication is untested. Version 1.3.0 used a path suffix the dashboard rejects. This release preserves the dashboard path and validates the one-use state before forwarding only the sessionId to the private app. A missing desktop portal, a blocked local redirect or changed provider parameters can prevent sign-in. Check the private session logs for the fixed sign-in status messages. Never share the browser URL or paste it into the viewer. There is no less restrictive fallback.

## Function keys

To change a binding, focus Revolution, open Settings → Macro → Hotkeys and start recording. With Session hotkeys selected, press and release the function key or click its toolbar button. The focused verified app now gets normal key-down and key-up events. Check that the recording indicator clears and the button shows the new binding. When a different app has focus, session shortcuts retain their protected route.

For Revolution, open the imported app, then choose **To Revolution Macro** (or the name you assigned it) in the Function keys dropdown. This preference is saved in the session. Leave the private game focused. The viewer briefly activates the tracked private app, sends a genuine XTEST press and release and returns to the previous private window if the destination still holds focus. The toolbar and physical F1–F12 with control enabled use the same target. An unavailable or ambiguous window is refused. Other private X11 global listeners can observe shortcuts. This does not register shortcuts outside the viewer.

**At the Sober menu**, when both clients are open, select **To Revolution** or **Session hotkeys**, tick **Close Sober before next F1** in the sidebar and press F1 once. The check clears after one use. Keep the viewer active. Only use this if F1 is your Start key and you want Sober to quit. Ordinary F1 continues to use the selected route.

The viewer verifies a single private instance and window for each app, requests a normal close, and waits up to ten seconds for Sober to exit before sending F1 directly to Revolution. Leaving the viewer cancels a pending key. A close already sent cannot be undone. Ambiguous windows, a refused close or a missing registration can prevent the key. Revolution decides whether to relaunch and join using its settings. This does not change automatic reconnects or grant access to desktop processes.

**Session hotkeys** is the default. Open your imported Revolution app, then leave the private game focused. Click F1–F12 in the toolbar, or enable control for physical keys. Each tap produces a single press and release on the private X server. A temporary root key grab suppresses normal typing into the foreground game while private XInput2 global listeners receive the event. A pre-existing root shortcut takes precedence. Other apps using global raw input can also observe it. An app without a global listener may do nothing. The UI does not start or configure macros automatically.

Revolution uses its private X11 XTEST hotkey option with evdev off. On the tested official hotfix5 build the defaults are F1 Start, F2 Pause and F3 Stop. Start and Stop have been exercised with the private viewer. Check your own configured bindings. F1–F12 require active private focus. Modified chords other than Num Lock and Caps Lock are suppressed in Session hotkeys. Desktop shortcuts and Fn-lock may prevent physical key delivery.

Choose **Focused app** to send normal X11 function-key input to the active guest. A global listener may still observe those events. No host shortcut registration is used.

## Clipboard

**Sync desktop text** defaults to on. With control enabled in the active viewer, Ctrl+C sends a fresh text selection from the focused private app to the desktop. Use Ctrl+V to paste desktop text into the private app. Only one viewer can use the bridge at a time. Focus loss cancels outstanding copies. Switching viewers alone never shares the previous clipboard. Desktop clipboard contents remain available if you explicitly paste them into another viewer.

The bridge responds to shortcuts and buttons. It does not poll the desktop or export background changes. For menu-based private copies use **Copy out** afterward. **Paste in** sends the current desktop text once. Clear the checkbox to keep keyboard shortcuts private and use just these manual actions. The choice persists per session. Clipboard contents are never saved or logged by the bridge. The desktop clipboard manager can retain exported text. Turn sync off before copying credentials or sensitive data.

Transfers support UTF-8 text up to 16 KiB with tabs and line breaks. Binary, oversized, stale and cross-client transfers can be refused. The X server must support X-Resource and XFixes. Paste replaces the private clipboard with a short-lived selection. Version 1.4.2 allows the same focused client up to 200 ms after the first text reply to finish its clipboard requests. This addresses a crash when pasting into Revolution’s Private Server Link field. Other apps inside the same X11 session are mutually trusted.

## Sound and microphone access

The private session runs without an audio server, microphone or sound output. The launcher does not share the host’s audio sockets or sound devices. An application may report that no audio device is available.

## Private display and startup repair

Choose **Resolution** on the session row in the manager. **1280 × 720** is the default for both new and existing sessions. **1366 × 768 · Revolution** matches the stated minimum for AI Gather. **1920 × 1080** provides more space and needs more processing per frame. These settings change the actual private desktop. Resizing the viewer only scales the image. The size of a game window inside the desktop may differ. Live AI Gather compatibility has not been tested.

Use **Apply** before starting a stopped session. To change a running session, use **Restart…** and confirm the display type and resolution. Save work first. Cancel keeps the running apps and previous settings. Every profile keeps its own choice. The manager previews stay at 192 × 108.

**Wayland** is the default. A private KWin or Weston instance runs rootful Xwayland, which provides the apps' X11 input and capture. **X11 (Xvfb)** uses a standalone virtual X server with no Wayland compositor. Select the display on that session’s manager row. Use **Apply** when stopped or **Restart…** while running. Confirmation closes all private apps before restart. Cancel leaves the current session alone. The same registry, profiles and autostart settings are reused. Switch back by selecting Wayland and confirming Restart. A failed Xvfb startup before the first frame resets the next launch to Wayland. The switch leaves your host login session unchanged.

Xvfb used software rendering in tests. It has no hardware DRI3 guarantee. Sober may run poorly or fail to launch there. Live gameplay is unverified.

Standalone **X11** is optional. The installer and upgrade reuse a native Xvfb or a validated private copy. On Debian-family systems without either, the installer asks APT to download xvfb from configured sources and extracts only the Xvfb executable. No sudo or package installation is involved. This step can use a few MB of network and disk. Use `--no-x11` to skip automatic setup for this run. Existing copies are kept. A failure leaves Wayland usable. Retry with `--local-x11` or install the native package yourself. See `--check` for dependencies. Native package names include xvfb on Debian and openSUSE, xorg-x11-server-Xvfb on Fedora and xorg-server-xvfb on Arch. For NixOS see the module instructions below. The private copy lives at ~/.local/share/revolution-isolated-x11. The CLI and storage paths retain their previous names for upgrades.

If Marco aborts with a missing **org.mate.peripherals-mouse** schema, use `--local-schemas` on Debian-family systems and run `--check` again. This compiles only the required XML data under ~/.local/share/revolution-isolated-schemas and obtains missing XML through configured APT repositories. No MATE desktop or settings daemon is started. The alternative is to review the distro package preview. The installer and private session validate the available GLib schemas before starting Marco.

The private network uses the configured system DNS servers. A loopback stub is forwarded only on DNS ports by pasta. No public fallback resolver is added. Host DNS must be working. The launcher checks for repeated KWin framebuffer errors during a short rendering test before opening apps. It retries using installed Weston when available. Otherwise install the optional Weston runtime with `--local-weston` on Debian or use native Weston. A positive direct-rendering report alone cannot establish a usable compositor. Cursor, X11 directory ownership and XKB warnings alone did not prevent the successful test runs.

## Supported imports

- **Flatpak** accepts x86_64 single-file application bundles with valid application metadata and an already installed matching runtime. On confirmation, Flatpak installs offline into a dedicated per-user store. The installed commit must match the bundle. No normal desktop entry, overrides or remotes are added to the usual store. Generic apps get a restricted X11 launch without network, desktop portals, host bus or direct GPU access. Apps that require them, including some GTK image loaders, can fail. System runtime lookup was tested. User-only runtime lookup is experimental. No flatpakref, runtime bundles or automatic dependency downloads.
- **Optional Revolution** uses App library → Flatpak. Other versions can be imported as ordinary offline private Flatpaks. The pinned official v0.9d-hotfix5 and v0.9d-hotfix6 bundles retain the private Revolution integrations. Existing normal installations and private settings stay in place. Importing a verified copy reconnects the app to the existing private profile. Opening it first runs its private backend check. Do not enable autostart until you have reviewed its settings.
- **AppImage** requires an x86_64 type 2 ELF image with SquashFS and AppRun, plus unsquashfs from squashfs-tools. Opening extracts in memory and runs AppRun. There is no FUSE mount or execution of the outer runtime. Packages needing FUSE, GPU devices, writable installation paths or desktop services may fail.
- **Debian** requires dpkg-deb. Only amd64 or all packages containing regular files and directories with a supported executable under usr/bin are accepted. No links, special files or maintainer scripts are used. Data is unpacked in a disposable directory on launch. No system installation, dependency resolution or root access. Programs with hardcoded install paths may fail.
- **Python** uses system Python 3 in isolated mode. Standalone scripts and selected entries must parse and compile and be at most 4 MiB. For multiple files use **Folder**. It preserves relative paths, assets and empty directories, sets the working directory to /project and adds the entry directory and project root to the import path. Use absolute package imports or a small entry script. There is no pip, venv activation or dependency installation. Missing modules and common missing shared libraries appear in the status line.
- Folder limits are 512 MiB, 20,000 entries, depth 48. Links including hardlinks, special files and traversal are refused. Single packages are limited to 2 GiB, Debian data to under 1 GiB. Large packages may exhaust RAM. Native apps have a read-only payload, a persistent per-session home for that app and temporary storage, without network, session bus or host input devices. Project files stay read-only. Write settings under the app home so they persist. See Isolation.md for trust boundaries.

## Local Flatpak import policy

Install the matching runtime first. Use **App library → Flatpak** and review the file, target and hash. Only confirmed bundle installs get a short-lived filtered connection to the host AccountsService. The importer checks its real user ID, permission to install user apps and the requested reference. It also requires Flatpak to confirm its content policy. No authorization override is requested. The private store is accepted only when the installed commit matches. Guest apps receive no policy connection.

Missing policy services, unreadable account filters, a denied request or an unrecognized policy result stop the import. Check system D-Bus, AccountsService, xdg-dbus-proxy and the malcontent library. A Flatpak build without parental-control support cannot confirm content policy here. Ask your administrator to check these services. Do not disable policy or start the installer as root. The installer’s `--check` reports optional prerequisites. Only a confirmed import tests the account decision.

## Fedora Atomic and NixOS

**Kinoite and Silverblue** use the booted deployment. Run `--check` from the host terminal outside Toolbox. If dependencies are missing, run the matching installer with `--fresh --install-system` or `--upgrade --install-system`. Review the list, then type LAYER or use the Layer packages button. If GTK or Python bindings are missing, use the terminal. Dependencies can also be added by rpm-ostree. Normal system authorization still applies. Check `rpm-ostree status`, choose when to boot the new deployment, rerun `--check` and repeat setup. A pending deployment blocks new layering. Setup never reboots, removes an RPM, applies live changes or runs DNF on the Atomic host. X11 is optional and uses xorg-x11-server-Xvfb. The package planner and dialogs have simulated deployment tests. Native boot and layering need validation.

### Native Nix flake

Thanks to @rbn0000 for the native flake and packaging contribution. From the experimental source root, use `nix flake check --no-build`, `nix build .#default` for Standard or `nix build .#revolution` for the specialized edition. Run the corresponding executable in `result/bin` with `doctor`. The flake pins Nixpkgs in flake.lock. The NixOS module option `programs.prism-isolator.enable` and edition option are opt-in. Review the module before activating it. Keep the desktop portal, graphics driver, Flatpak, AccountsService, malcontent and unprivileged namespaces available. The native package checks its own dependency tree and keeps the manager outside the display sandbox for filtered policy checks. It shares the corresponding Bash installation's session data, including a recognized legacy path. Close other managers first. Native Nix launches do not run the Bash installer. The Revolution manager can offer Cordial with explicit consent; Standard has no such offer. The separate FHS option below remains available.

**NixOS x86_64** uses a declarative FHS environment. On a current graphical NixOS system, print the module with `bash INSTALLER.sh --nixos-module` using this edition’s filename. Save it to a new file named prism.nix and review before importing it. The same module ships in the source ZIP. Use a configuration pinned to the revision in the module header, or review the closure against your own Nixpkgs. Include `./prism.nix` in your existing configuration’s imports. Retain the portal backend and graphics driver for your desktop. The module enables Flatpak, portals, graphics, malcontent and AccountsService, and provides prism-env with Weston, Xwayland, Xvfb, Marco and GTK. Review and activate the configuration yourself. The installer does not edit or rebuild NixOS. Ensure unprivileged namespaces, a graphical login, system D-Bus, a render node and /dev/net/tun work.

Run `prism-env bash INSTALLER.sh --check`, then `prism-env bash INSTALLER.sh`. Normal desktop and CLI launches re-enter the wrapper. Keep the module active for updates and through uninstall. The private environment mounts the Nix store read-only for runtime paths. Keep secrets out of the store. Module evaluation passed against the stated Nixpkgs revision. Building the closure, hardware access, portal activation and the nested desktop remain unverified on a NixOS host.

## Dependencies and desktops

Linux x86_64, Python 3.10+, a hardware-accelerated GPU, working unprivileged Bubblewrap namespaces, /dev/net/tun, pasta, Flatpak, GTK 3, Xwayland, Marco and a suitable private compositor are required. Check the installer report for additional command and library dependencies. A GTK-capable host desktop is enough. The launcher prefers KWin with virtual output if available. Otherwise it looks for the local Weston runtime or native Weston with headless GL and kiosk support. It never changes the login session. Force a backend with `--backend kwin` or `--backend weston`.

- `--with-apps` is accepted for compatibility. It never installs Sober.
- `--local-weston` on supported Debian-family systems downloads and extracts Weston, matched libweston and if necessary passt into the user runtime directory using configured APT sources. Other libraries and tools must already be present.
- On mutable distributions, `--install-system` previews missing native packages and requires explicit typed approval before using sudo. Review your package manager's transaction. APT, DNF, pacman and zypper names are suggestions and can vary by distro. You can install them separately. No privileged setup happens by default.

The self-contained Bash installer packages Python launcher source and the icon. It includes no third-party applications. A conventional single Flatpak cannot orchestrate a private compositor, sibling Flatpak installations and host-side controls here without additional access. No blanket access to the user's real session is requested. Tested on Siduction x86_64 with NVIDIA using private KWin and a disposable Weston desktop. Other distributions, GPUs, system policies and combinations of installed runtimes need independent testing.

## Inspect, stop and uninstall

    ~/.local/bin/revolution-isolated doctor
    ~/.local/bin/revolution-isolated list
    ~/.local/bin/revolution-isolated status
    ~/.local/bin/revolution-isolated start
    ~/.local/bin/revolution-isolated hide
    ~/.local/bin/revolution-isolated show
    ~/.local/bin/revolution-isolated stop
    ~/.local/bin/revolution-isolated uninstall

Use the ID from list or omit it for Default. CLI stop does not prompt. Stop all sessions and close the manager before uninstalling or upgrading. Uninstall removes managed launcher files, icon and menu entry, leaving data and dependencies. To roll back, uninstall and run the earlier installer. State lives under ~/.local/state/revolution-isolated or the existing ~/Projects/revolution-isolated. Read ~/.local/share/revolution-isolated/state-path for the exact location. Profile, catalog/apps.json, per-ID import snapshots and logs are separate. Keep them private. The logs are logs/desktop.log and logs/start-session.log. The optional Weston runtime is ~/.local/share/revolution-isolated-runtime. Before manually clearing any unregistered snapshot, stop the session and verify its ID is absent from apps.json.

## Window discovery in 1.4.1

The sidebar reads top-level windows on the private display, including Sober launched by Revolution. Registered Flatpak classes and tracked processes share one row per app. Other windows use a short class label and an icon fallback. Class labels are hints, never proof of identity. Focus a particular window before closing a multi-window app. Only windows supporting normal close requests can be closed from the sidebar. Background processes without windows are omitted.

## Optional Discord bot

Create a dedicated bot in the Discord Developer Portal. Keep privileged intents off. Install it in a private test server using the server-install OAuth scopes **bot** and **applications.commands**, without administrator or elevated channel permissions. Enable Developer Mode in Discord and copy your own user ID and the server ID.

In Prism Manager open **Settings → Discord bot**. Enter those two IDs and the bot token in the masked local field, then connect. By default the token stays in memory. Enable **Save in desktop keyring** to remember the token, owner, server and screenshot preference and reconnect on the next manager launch. This requires an unlocked Secret Service keyring and `secret-tool` (usually the `libsecret-tools` or `libsecret` package). Choose **Disconnect and forget** to clear saved setup. If the keyring is unavailable, leave saving off and reconnect manually. Use a bot token only. Treat it like a password. Never post it in chat. If disclosed, reset it in the Developer Portal.

The owner in that server can use **/start**, **/stop**, **/restart**, **/config**, and **/screenshot** with session autocomplete. **/status** lists every session in order and shows its state, available RAM and swap estimates, and small previews when screenshot sharing is enabled. Start uses existing startup settings. Restart uses the saved display settings. Configuration edits apply on the next start. Replies are private by default. Enable **Post successful bot results in the channel** to share session names, stats and separately enabled screenshots with anyone who has channel access. Only the requester can use the controls. Grant the bot Send Messages, Embed Links and Attach Files in the intended channels. Screenshots require separate opt-in and send a fresh PNG at the session resolution, including any visible sensitive content. The session must be running. The viewer window can be hidden. Disable captures for sessions that may show secrets. Disconnect or close the manager to stop remote control. Sessions continue running.

The Revolution Nix package provides discord.py. For the Bash edition the manager's system Python needs discord.py 2.x. Where available install the distribution's `python3-discord` (Debian-family) or `python-discord.py` (Arch) package through your package manager. The Prism installer does not install this optional dependency. If your distribution lacks a package, use the Nix edition.
