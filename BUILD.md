# Building Prism Isolator

Run `python3 -B build.py dist` in this directory with Python 3.10+ and Bash. Use an empty destination. The two installers embed deterministic ZIP payloads protected against accidental corruption by a SHA-256 check. Verify the published files against hashes from a trusted source before use. Hashes alone do not authenticate a publisher.

The shared sources default to the specialized edition. Build.py filters #%special through #%end and substitutes #%generic lines, drops specialized modules and assigns a separate storage namespace and desktop ID. payload.txt is the explicit list of shipped source files. Both variants are compiled for syntax checks, with shell syntax and generic content checks. See Generic.md and README.md for installation and RELEASE.md for changes.

For an offline test of log boundaries, redaction and YAML file selection, run `python3 -B test_diagnostics.py` from this source folder. The test uses temporary files and synthetic text.

For offline registration, window verification and key delivery tests, run `python3 -B test_start.py` with Pillow installed.

Run `python3 -B test_installer.py` to exercise consent, active locks, changed files, rollback and removal with a synthetic installation in a temporary home. The test requires no display or access to user profiles.

Run `python3 -B test_stable.py` for fail-closed policy responses, profile locking and simulated package decisions. The source ZIP contains the files in payload.txt, icon.png, prism.nix, the build script, edition-specific docs and offline tests. It excludes installed stores, test logs, packages and local paths. The PNG is added as app/icon.png to each installer. The SVG is the launcher icon. The embedded module can be printed without Python with `--nixos-module`.

## Branches and promotion

The reviewed **stable** branch is frozen between explicitly approved, tested promotions. Create **experimental** from the exact approved stable commit and record that base. Merge every subsequently approved stable change forward into experimental. Resolve conflicts there, preserve opt-in features and retest both variants. Never automatically merge experimental into stable. Promote individual reviewed changes only with approval. Do not rewrite history, change main, tags, releases, the default branch or repository name as part of this process.

The normal build embeds MULTI_SESSION=False. A maintainer can exercise profile restoration with `python3 -B build.py separate-test-directory --experimental`. This changes only the compiled session flag for the test installers. There is no environment, profile or launcher switch. Keep that directory separate and never distribute its files as stable. Its source ZIP retains the stable default. No other experimental features ship here.
