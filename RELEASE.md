# Prism Isolator 2.0.1

Stable update for Linux x86_64.

## Changes

- The Revolution edition no longer starts a private audio server or creates a virtual speaker and microphone. This removes the startup attempt that produced the missing audio adapter warning, including when Sober autostart was off. Neither edition shares host audio devices or sockets. Apps may report no audio device. An unrelated compositor screencast warning may still appear.
- Both editions use the new square prism icon. Desktop IDs, data locations, the app library and saved session identities are unchanged. The NixOS module drops the dedicated audio packages. The installers leave host sound packages and services alone.

## Update

Stop this edition’s sessions, close its manager and run the matching installer as your regular user. Choose **Update**. Use `Prism-Isolator-2.0.1.sh` for Standard or `Prism-Isolator-2.0.1-Revolution.sh` for the Revolution edition. Add `--check` to check prerequisites without installing. Standard starts with an empty library. The Revolution edition retains Sober as its default and asks for confirmation before installing it if missing.

Stable continues to show Default and keeps other profiles on disk. Wayland remains the default with optional private X11.

## Verification and limits

Disposable tests covered both editions, profile retention, the single-session guard, Flatpak import policy, private X11 and Wayland displays, Revolution hotkeys and the guarded F1 close action. Revolution accepted F1 after Sober exited. The offline macro then reported missing walk files. Reopening from the sidebar worked.

Sober 1.8.0 needs its remote manifest on a fresh profile. With private networking it reached Welcome. Its unattended window closed on Xvfb on both 2.0.0 and 2.0.1 with the same “peer died” message. A first-run settings window also closed on KWin. Sustained Sober use remains unverified. No terms were accepted and no accounts were used. Gameplay, automatic reconnect and native Fedora 44 were not tested. This update makes no claim about game crashes.
