# Building Prism Isolator

Run `python3 -B build.py dist` in this directory with Python 3.10+ and Bash. Use an empty destination. The two installers embed deterministic ZIP payloads protected against accidental corruption by a SHA-256 check. Verify the published files against hashes from a trusted source before use. Hashes alone do not authenticate a publisher.

The shared sources default to the specialized edition. Build.py filters #%special through #%end and substitutes #%generic lines, drops specialized modules and assigns a separate storage namespace and desktop ID. payload.txt is the explicit list of shipped source files. Both variants are compiled for syntax checks, with shell syntax and generic content checks. See [the landing README](README.md), [the Revolution manual](MANUAL.md) and [the Standard guide](Generic.md) for installation. The embedded Revolution readme is rendered from the manual. See [release history](RELEASE.md) for changes.

For an offline test of log boundaries, redaction and YAML file selection, run `python3 -B test_diagnostics.py` from this source folder. The test uses temporary files and synthetic text.

For offline registration, window verification and key delivery tests, run `python3 -B test_start.py` with Pillow installed.

Run `python3 -B test_installer.py` to exercise consent, active locks, changed files, rollback and removal with a synthetic installation in a temporary home. The test requires no display or access to user profiles.

Run `python3 -B test_stable.py` for fail-closed policy responses, profile locking and simulated package decisions. The source ZIP contains the files in payload.txt, icon.png, prism.nix, flake.nix, flake.lock, package.nix, the build script, edition-specific docs and offline tests. It excludes installed stores, test logs, packages and local paths. The PNG is added as app/icon.png to each installer. The SVG is the launcher icon. The embedded module can be printed without Python with `--nixos-module`.

For proposed future public experimental release assets, see the [draft publishing checklist](docs/PUBLISHING.md).

## Branches and promotion

The reviewed **stable** branch is frozen between explicitly approved, tested promotions. Create **experimental** from the exact approved stable commit and record that base. Merge every subsequently approved stable change forward into experimental. Resolve conflicts there, preserve opt-in features and retest both variants. Never automatically merge experimental into stable. Promote individual reviewed changes only with approval. Do not rewrite history, change main, tags, releases, the default branch or repository name as part of this process.

This branch descends from stable 2.0.1 fbd6ede6f6132f98328e0ceae8a0a034f83e0670. Build normally with python3 -B build.py dist. MULTI_SESSION=True is compiled in for this channel. The stable code path remains available for tests and stable fixes should be merged forward.

Run `python3 -B test_clients.py` to check client selection, launch restrictions, bundle integrity and data location precedence. It also checks private XDG mounts, permission changes and refusal of linked storage using temporary profiles. Public place tests cover automatic Play consent, scope and rejection of unsafe input.
