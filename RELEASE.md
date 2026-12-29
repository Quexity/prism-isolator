# Wayland Isolator 1.4.6

## Changes

**Revolution edition:** retain the tested Sober launch handoff from 1.4.5. The protocol helper checks for early failures and returns without waiting for the game to exit, preserving the private display and audio environment. The experimental log-derived activity panel is not included. No webhook receiver is shipped; stock Revolution reconstructs Discord API endpoints and direct custom delivery remains unsupported. The standard edition is unchanged apart from version labels.

## Choose your installer

- **Wayland-Isolator-1.4.6.sh** starts with an empty App library and separate profiles. Run `~/.local/bin/wayland-isolator` to open this edition. No application downloads or private audio services are included.
- **Wayland-Isolator-1.4.6-Revolution.sh** continues the existing installation and keeps the `~/.local/bin/revolution-isolated` command. Sober is its sole default app. If needed, use `--with-apps` to review the Flathub install. Use App library → Flatpak for a local official Revolution v0.9d-hotfix5 or hotfix6 bundle. No automatic Revolution download.

Both appear as **Wayland Isolator** in the desktop menu. Their desktop IDs, application libraries and profiles are separate. The two Bash files include all launcher code and the icon. They require a supported Linux x86_64 system, Python 3.10+ and the dependencies listed by `--check`.

## Install or upgrade

Verify each script against a checksum from a trusted source. With the four release files beside the checksum list, run `sha256sum -c Wayland-Isolator-1.4.6-SHA256SUMS.txt`. Run only your chosen script as a regular desktop user. For example,

    bash Wayland-Isolator-1.4.6.sh --check
    bash Wayland-Isolator-1.4.6.sh

Use `--readme` on either installer for details. To upgrade a managed 1.4.0–1.4.5 installation, save your work, stop its private sessions and close its manager. Then run

    bash Wayland-Isolator-1.4.6-Revolution.sh --upgrade

On Debian-family systems, install and upgrade reuse native or validated local Xvfb when present. Otherwise they try to download xvfb from configured APT sources and extract the executable for this user. Use `--no-x11` to skip that step. Retry separately with `--local-x11`. Failure leaves Wayland available. Wayland remains the default at 1280 × 720. Other distributions receive native package guidance. No automatic system package changes.

## Silent audio in the Revolution edition

Sober gets a private output and a silent virtual microphone in each session. Both devices are checked as defaults. PipeWire is preferred, then PulseAudio, then a session without audio. The virtual microphone does not use the desktop microphone or feed playback back as its input.

## Prior regression verification on Siduction x86_64 (1.4.4 and 1.4.5)

- Installed both scripts in temporary homes. Checked an empty standard setup with no Sober, 1.4.3 migration with the existing app registration and profile, removal with data retained, Xvfb reuse, opt-out, real APT extraction and a missing APT candidate. This APT download was 3.33 MB. Size depends on the repository.
- Launched both desktop entries on disposable displays. Registered and exercised Open, Focus and Close with local Python, folder, Debian, AppImage and Flatpak fixtures. Checked private Weston and Xvfb, the three resolution presets, resized pointer alignment, manager previews, restart confirmation, F7 and synthetic clipboard transfers.
- Two offline SDL3 clients inside the installed Sober Flatpak runtime played nonzero samples and recorded silence concurrently for **314.1 seconds**. Each graph had its own default source, sink and client streams. Both servers exited with their session. The long test omitted the window manager. Separate runs included the window manager and tested both PipeWire and PulseAudio on both displays. A session without either backend also started.
- An actual Sober launch in a fresh, offline Weston session still had a window at 310 seconds. A test timeout ended the launch at 318 seconds. No login, real profiles or gameplay were involved.

- Both Revolution hotfix5 and hotfix6 launch paths were tested offline in 1.4.5; the same helper bytes are retained here. A second private client remained open while the other relaunched. No real gameplay disconnect or live recovery was tested.

**Remaining limits** include the reported OpenSL ES crash in live gameplay, authenticated services and other distributions including NixOS. The silent microphone addresses device availability. A live crash fix has not been established. Standalone X11 can use software rendering.
