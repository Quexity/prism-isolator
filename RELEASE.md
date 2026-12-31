# Prism Isolator 2.0.1-experimental
Private test build based on stable 2.0.1 fbd6ede6f6132f98328e0ceae8a0a034f83e0670. Keep the installed stable edition untouched until you deliberately choose Update. These scripts share each edition's existing paths.

- Inherits the approved square icon and removal of virtual audio. Host audio remains unavailable.
- Includes the experimental native Nix package by @rbn0000 and its pinned flake inputs.
- Multiple sessions and previously saved profiles are available again.
- The Revolution edition offers a persistent Sober switch in App library. Skip the missing dependency with --without-sober or the interactive offer. Default remains enabled.
- Manual import of the verified Cordial 0.37.8 x86_64 Flatpak allows the official client to use private session networking and graphics. No client or game files are bundled. See the edition README for scope and exact checksum.
- Browser login for Cordial remains blocked. Its GTK launcher opens https://www.roblox.com/ and expects a Play link via roblox-player. Upstream ADR-089 explains why no request state or calling origin can be verified. No global handler, ticket relay or cookie access is supplied. A secure callback requires an upstream request-bound return mechanism or an independently authenticated browser integration.

On Siduction, a disposable manager session opened the actual Cordial window with Sober disabled. The ordinary offline sandbox reproduced getaddrinfo failure. A probe inside the same Flatpak runtime resolved api.pureapk.com and verified its TLS certificate using the scoped launch path. No game download, login, ticket handling, gameplay or multi-client stability was tested. A missing system network service can make Cordial treat the connection as metered. Both editions passed temporary install, App library and manager restart tests. Missing and present Sober inventories were simulated. No host installs or public branch changes.
