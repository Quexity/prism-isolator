# Install Prism Isolator on NixOS

Prism 2.2.5 experimental provides an x86-64 Linux flake. Use the native Revolution package for Cordial and Revolution support. You can try it once, keep it in your user profile or declare it in your NixOS configuration. The Bash installer has a separate compatibility wrapper.

## Host prerequisites

Use a graphical x86-64 NixOS desktop with working graphics drivers, an accessible render node and `/dev/net/tun`. Prism needs working unprivileged Bubblewrap namespaces and a real system D-Bus connection. Keep Flatpak, AccountsService and malcontent’s AppFilter working. Imports obey the account’s policy and require Flatpak built with parental-control support. Existing desktop portal configuration should stay enabled. The native package supplies its private display tools.

For a user-installed native package, the host service configuration is your responsibility. Review these settings in your existing NixOS configuration if they are missing.

```nix
services.flatpak.enable = true;
services.malcontent.enable = true;
hardware.graphics.enable = true;
```

Cordial 0.37.8 requires `org.gnome.Platform/x86_64/50` in an accessible Flatpak installation. With an existing, trusted user Flathub remote, install just that runtime as your desktop user.

```bash
flatpak install --user flathub org.gnome.Platform/x86_64/50
flatpak info --user org.gnome.Platform/x86_64/50
```

If Flathub is missing, follow Flatpak’s NixOS setup instructions before running those commands. Other imported bundles may need a different runtime. The Prism import policy covers both the initial Cordial registration and updates. If diagnostics show missing services or a denied or unreadable AppFilter, check the host services or ask your administrator. [Flatpak’s NixOS setup](https://flatpak.org/setup/NixOS) · [Import policy](../MANUAL.md#local-flatpak-import-policy)

## Run once or install in your profile

The ref below pins the source commit of `v2.2.5-experimental`. Use one route. Nix needs the `nix-command` and `flakes` features enabled.

```bash
prism='github:Quexity/prism-isolator/0c435cf84130a623ae968b583e87f73f025ad2bc'
nix run "${prism}#revolution"
```

To keep the package in your user profile and launch it from your shell, use:

```bash
nix profile install "${prism}#revolution"
prism-isolator-revolution
```

The launcher offers first-time setup for the verified Cordial bundle and official Revolution update policy. The Nix build itself does neither. The first session prepares Roblox if it needs a build. Native and Bash installations of the corresponding edition can share the recognised state directory. Close the manager and stop its sessions before switching installation methods. For a diagnostics check, run `nix run "${prism}#revolution" -- doctor`.

## Declare it in a NixOS flake

Add this input to your existing `flake.nix`. Keep the host’s own pinned Nixpkgs input.

```nix
inputs.prism.url = "github:Quexity/prism-isolator/0c435cf84130a623ae968b583e87f73f025ad2bc";
```

Add `prism` to the existing `outputs` arguments and include both entries below in your host’s `nixosSystem.modules` list. The module builds against your host’s Nixpkgs. Choose the edition explicitly since the module defaults to Standard.

```nix
prism.nixosModules.default
{
  programs.prism-isolator.enable = true;
  programs.prism-isolator.edition = "revolution";
}
```

Review and activate your configuration using your usual NixOS workflow, then launch Prism or run `prism-isolator-revolution doctor`. Keep your existing portal and graphics configuration. The module enables Flatpak, malcontent and graphics.

## Bash installer through the FHS wrapper

Use this route if you specifically want the Bash installer on NixOS. From the folder with the pinned release installer, print the module into a **new** file and review it.

```bash
bash Prism-Isolator-2.2.5-experimental-Revolution.sh --nixos-module > prism.nix
```

The same module ships in the source archive. Add `./prism.nix` to your host configuration’s `imports`, review the Nixpkgs compatibility note in its header and activate your configuration yourself. The module supplies the `prism-env` launcher and enables Flatpak, malcontent, graphics and portals. Keep it active for subsequent Bash updates or uninstall.

```bash
prism-env bash Prism-Isolator-2.2.5-experimental-Revolution.sh --check
prism-env bash Prism-Isolator-2.2.5-experimental-Revolution.sh
```

## Validation

The native Revolution contributor reported the doctor, private demo, Flatpak import and two sessions working on NixOS unstable with NVIDIA. That report predates 2.2.5. The FHS module was evaluated against the Nixpkgs revision in its header. The 2.2.5 commands here were checked against the package, module and installer definitions. A fresh native 2.2.5 build and live NixOS desktop, portal, Flatpak import and GPU tests remain to be verified. [Native flake and module](../flake.nix) · [Package definition](../package.nix) · [FHS module](../prism.nix)
