# Wayland Isolator 1.4.10 · Private installer candidate

Run either script with no arguments. A foreground terminal shows a numbered menu. When launched without a terminal, an available GTK 3 desktop shows native buttons, confirmations and a result dialog. Some file managers require choosing Run or marking the script executable. No usable terminal or display means a safe exit with instructions.

- **Install fresh** requires confirmation. It replaces managed program files on an existing installation, redetects the compositor and keeps user data.
- **Update** uses the version in the selected script, keeps the existing backend by default and requires a managed installation.
- **Uninstall** requires confirmation. It removes the managed launcher, desktop entry, command and icon. The installed launcher's uninstall command also asks first.
- Confirmations default to Cancel. All three actions retain profiles, presets, sessions, the app library, installed applications, logs and dependencies. Active installations, changed files and unknown program files block replacement or removal.

## Scripted use

- Read-only checks and help · `--check`, `--readme`, `--help`
- Confirm a fresh install or replacement · `--fresh --yes`
- Update · `--upgrade` or `--update`
- Confirm removal · `--uninstall --yes` or `--remove --yes`

Previous unattended calls to bare scripts, installation options alone and bare removal flags need the explicit install or removal confirmation shown above. System package changes and assisted dependency installation still require their own interaction. The optional X11 setup and its opt-out are unchanged.

## Scope

Built from public 1.4.9 commit 1e89b38ec7b28f94f6e24dee4cf131eaf52846f9. Both editions remain independent. No changes to game handling, GPU, audio or profile formats. Tests use temporary homes and a private graphical display. No live installation or publishing.

## Verification

Both scripts passed interactive terminal and native GTK 3 button tests with disposable homes. The GUI ran on a private Xvfb display with stdin disconnected. Tested cancellation by default, successful install and replacement, managed update, refusal with a real manager open, refusal on held session locks, rollback after a deliberately failed validation, uninstall via both entry points and retained data. A separate 1.4.9 upgrade test retained the registered Flatpak, session settings, profile marker and X11 runtime. Headless requests with no action failed safely. Actual file-manager execution and native Wayland dialogs were not tested.
