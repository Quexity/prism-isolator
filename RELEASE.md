# Prism Isolator 2.0.0 – Beta 1
First public beta from the stable branch, for Linux x86_64. This is the reversioned 1.4.12 tested candidate, with experimental features excluded. Native distro validation remains in progress.

Use Prism-Isolator-2.0.0.sh for the empty Standard edition or Prism-Isolator-2.0.0-Revolution.sh for Prism Isolator (Revolution edition). Keep your current edition when upgrading. Stop all of its sessions and close its manager before Update. Existing profiles, catalogues, desktop IDs, commands and session identities are retained. Neither installer updates a running session. Existing paths keep their previous names.

Stable shows Default and the notice “Multi account not available in stable build - Coming soon”. Other saved and archived profiles remain on disk. The two editions share a stable worker lock in the user’s graphical login. Wayland is the default. Standalone X11 remains optional.

## Fixes and checks

- **Ubuntu import.** A missing system bus stopped Flatpak 1.16.6 while checking parental controls. A confirmed import now uses a short-lived filter restricted to account lookup and read-only properties for the current UID. The importer requires positive user and Flatpak content policy checks and verifies the deployed commit. Only bounded diagnostic categories are shown. No policy socket reaches launched apps. Missing, denied and ambiguous policy checks fail closed.
- **Fedora display.** Flatpak 1.16.6 clears X11 when fallback-x11 is disabled after enabling X11. The launcher now disables fallback first and explicitly enables only the private X connection last. The PipeWire warning is separate.
- **Hotkeys.** While the verified Revolution window has focus, Session hotkeys uses normal press and release delivery. This lets the recorder finish. Other focused apps retain the session shortcut route. The one-shot F1 close option remains available.
- **Setup.** Fedora Atomic gets a deployment check and explicit approval before layering. NixOS gets a declarative module and a wrapper for the installer, desktop entry and CLI. See --readme and --nixos-module. These paths require native testing before broad compatibility claims.

## Evidence

All tests used disposable environments on Siduction. Ubuntu and Fedora packages were extracted for testing without installing either distribution.

- Signed Ubuntu 26.04 archive packages flatpak and libflatpak0 1.16.6-1 with libmalcontent 0.14.0, Debian Flatpak 1.16.6 and Siduction 1.18.6 all imported the official hotfix5 bundle with real host account policy and verified commit 1242e279afd6. Cancellation, a modified staging copy, simulated denial and missing commit left no new registration. Host parental settings were never changed. Negative policy responses were simulated.
- Fedora 43’s signed Flatpak 1.16.6-2 executable with compatible libraries reproduced failed XOpenDisplay, GTK initialization and SDL3 video initialization in both installed app runtimes under KWin/Xwayland and Xvfb. All three checks passed after reordering. Revolution hotfix6 linuxdiag reported XComposite capture and XTEST input and keyboard. Its separate hotkeys and window-management fields still reported none. Direct private hotkey testing used the native host Flatpak.
- Reproduced a stuck F8 recording with the older route in the offline hotfix6 editor. The new GTK viewer saved and fired Stop on F8, F9 and restored F3 under Xvfb and KWin with hotfix6, and Weston with hotfix5. Tests used toolbar clicks and synthetic GTK press and release events. No physical keyboard, live macro, account login or gameplay tests.
- Both editions passed disposable fresh install, 1.4.11 upgrade, refusal with active locks, concurrent launches, manager reopening, viewer hide/show, worker restart, stop, rollback to single-session mode after a test build restored extra profiles, and uninstall with retained data. The scripts use the original square SVG and PNG. Standard includes no integrated apps.
- Atomic status and package transactions used mocks, with actual GTK approval and cancellation exercised on Xvfb. No layering or reboot was performed. The NixOS module and its prism-env derivation evaluated against Nixpkgs 404a3a3e461a61a380b1aea9655c4bf1012e4b01. No NixOS build, boot or desktop run was performed.

## Reporter retests

1. Verify checksums from a trusted source. Run the matching script with --check, review any optional import warnings and use Update after stopping your previous sessions. Never change host X authorization, parental controls or Flatpak overrides to run these checks.
2. Ubuntu GNOME users can run `flatpak --version` and `flatpak info runtime/org.gnome.Platform/x86_64/49`. On a test profile without a registered copy, use App library → Flatpak and the official hotfix5 bundle. Confirm the SHA-256 is ed2785143d1b6852978c7802f862cfe947a185ac0a265982fd3dac57bd0d4807. Review and confirm the preview. Report the installed version and commit prefix, or only the filtered failure stage. Do not remove a working entry just to test.
3. Fedora KDE users can disable autostart in a disposable catalogue. Start Default at 1366×768 on Wayland, open the viewer and launch each client separately to its initial screen. Check for visible windows, then repeat on X11 after saving work and confirming the private restart. Record the selected backend, Flatpak version and whether a display error persists. Inspect Copy diagnostics locally before sharing any excerpts.
4. In an idle test profile, focus Revolution and choose Settings → Macro → Hotkeys. Record Stop on an unused key such as F8. Check that the red recording indicator clears, the bottom shortcut label changes and Stop is recognized once. Repeat with a physical key under Control, then restore the original Stop binding. Do not press Start for this check.

Native GNOME, SELinux, hardware-specific drivers and desktop shortcut interception are still unverified. This release does not address multi-instance crashes.
