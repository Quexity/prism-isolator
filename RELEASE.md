# Wayland Isolator 1.4.9 · Private candidate

## Revolution edition

**Start from the Sober menu** with Revolution already open. Select **Session hotkeys** or your Revolution entry in the viewer, tick **Close Sober before next F1**, then click **F1** once. Stay in the viewer. Use this only if F1 starts your macro and you want the current Sober window to close.

The checkbox is off by default and clears after use. The viewer checks the two private Flatpak identities and window owners, requests a normal close and waits up to ten seconds for Sober to exit. It sends F1 to the same Revolution window. Ambiguous targets, missing ownership, a timeout or loss of viewer focus cancel the pending key. A close already sent cannot be recalled. There is no forced process termination. Revolution still selects the link and initiates the launch.

The original F1 attached to an existing menu window and repeatedly failed screen recognition during the observed 20 seconds. No closure or new launch was observed before Stop. A subsequent retry after the reported 30-second timeout was not tested. This opt-in workaround covers the initial Start action. It does not change Revolution's automatic reconnect logic.

## Both editions

- **App library → Remove from library** hides a registration across sessions, including startup. It keeps the installation, files, presets, registration ID and session settings. Running windows stay open.
- **Restore…** reactivates a saved registration with its prior settings. To keep existing preferences, use Restore instead of importing a new copy. A replacement Flatpak with the same reference must be removed from the list first.
- The manager and viewer use local desktop metadata, theme icons, installed Flatpak exports and validated local PNGs. Missing assets get a fallback icon. No remote artwork is fetched.

The standard edition starts empty. The Revolution edition still requires the installed Sober Flatpak even if its entry is hidden. Revolution remains an optional manual import.

## Verification and limits

- Disposable desktop entries, offline profiles and the viewer toolbar with official hotfix5 on standalone X11 and Weston Wayland. Sober exited normally, Revolution received Start and a replacement Sober process appeared. The replacement reported the expected offline network error. The initial window was an offline error dialog.
- With hotfix6 on offline Weston, Sober closed and Start reached Revolution. Missing walks prevented startup. No confirmed game join, signed-in candidate test, automatic reconnect or multi-instance crash fix.
- Both editions passed removal, manager restart, restoration and persistence checks. Tested installed Sober and imported Revolution icons, synthetic desktop metadata, malformed icon fallback and independent settings. Tested diagnostics for separate sessions with the default entry removed.
- Source baseline is v1.4.8 commit ec23e8b33bc8e587c43361bd2a8f52c0580f04a3. No GPU, driver or audio changes.

## If you choose to update

Verify the SHA-256 manifest. Run the matching installer with `--check` first. Stop all sessions and close the manager before applying `--upgrade`. Keep a backup of the profile and catalogue. Older releases do not understand removed registrations and may show them again.

- Revolution edition · `bash Wayland-Isolator-1.4.9-Revolution.sh --upgrade`
- Standard edition · `bash Wayland-Isolator-1.4.9.sh --upgrade`
