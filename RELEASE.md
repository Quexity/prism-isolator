# Wayland Isolator 1.4.8 · Private candidate

## Right-click camera movement

Both editions now send relative movement while you hold the right mouse button with Control enabled. Previously, each movement sent the pointer back to an absolute screen position. A camera that grabbed and centred its cursor repeatedly counted that offset as additional movement. This could turn a horizontal drag into a sudden downward tilt.

Press inside the picture to start a drag. Ordinary clicks retain their absolute positions. The viewer scales movement to the displayed picture and resets its anchor on resize. Releasing the button, losing focus or capture, hiding the viewer or disabling Control ends the drag. The viewer never locks or warps the desktop cursor. At a physical screen edge, release and reposition before continuing.

## Verification and limits

A disposable camera application grabbed the private pointer, recentered it after motion and recorded both X11 movement and XInput2 raw deltas. A horizontal drag in a resized viewer on 1.4.7 reached the test camera’s 89° downward limit on both Weston with Xwayland and standalone Xvfb. The corrected viewer produced the expected 109 horizontal pixels at 1280×720 and 117 at 1366×768, with zero vertical movement. Tests also covered 1920×1080, rapid direction changes, clicks, focus loss, Control and interrupted drags.

The standard installer passed 30 measured drags across three resolutions and two viewer sizes. A stationary right-click opened a test context popup at the expected position. Drags continued 46 pixels past the viewer’s edge and released once. Switching focus while holding Alt released the private button. The second session received no button or camera events.

The Revolution installer ran under a native GTK Wayland viewer. Synthetic input passed through a nested Weston seat into private KWin and Weston with Xwayland, and standalone Xvfb. The scaled horizontal drag measured 98 pixels across and zero down. Stationary clicks and equal opposite strokes each recorded zero net movement. A separate GTK test exercised broken grabs, missing button state, hiding and disabling Control mid-drag.

Manager diagnostics passed with running and stopped sessions. Offline Revolution hotfix5 and hotfix6 profiles could export, import and cancel a preset without restarting. The installers support upgrades from 1.4.7. Audio and automatic rejoin are unchanged.

No live game, account or physical desktop was used. Sober camera behaviour, physical mouse sensitivity and the actual KDE task switcher still need user confirmation. The tests establish how the viewer handles a recentering camera. They cannot confirm the cause of every in-game symptom.

## Updating

Verify the checksums and choose the installer matching the installed edition. Close the manager and stop private sessions before applying an upgrade. Use `--check` for a read-only dependency check.

- Revolution edition — `bash Wayland-Isolator-1.4.8-Revolution.sh --upgrade`
- Standard edition — `bash Wayland-Isolator-1.4.8.sh --upgrade`
