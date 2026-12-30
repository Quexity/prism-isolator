# Building Wayland Isolator

Run `python3 -B build.py dist` in this directory with Python 3.10+ and Bash. Use an empty destination. The two installers embed deterministic ZIP payloads protected against accidental corruption by a SHA-256 check. Verify the published files against hashes from a trusted source before use. Hashes alone do not authenticate a publisher.

The shared sources default to the specialized edition. Build.py filters #%special through #%end and substitutes #%generic lines, drops specialized modules and assigns a separate storage namespace and desktop ID. payload.txt is the explicit list of shipped source files. Both variants are compiled for syntax checks, with shell syntax and generic content checks. See Generic.md and README.md for installation and RELEASE.md for changes.

For an offline test of log boundaries, redaction and YAML file selection, run `python3 -B test_diagnostics.py` from this source folder. The test uses temporary files and synthetic text.

For offline registration, window verification and key delivery tests, run `python3 -B test_start.py` with Pillow installed.

Run `python3 -B test_installer.py` to exercise consent, active locks, changed files, rollback and removal with a synthetic installation in a temporary home. The test requires no display or access to user profiles.
