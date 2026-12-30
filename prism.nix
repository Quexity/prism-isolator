# Prism Isolator on x86_64 NixOS. Evaluated against Nixpkgs 26.05
# 404a3a3e461a61a380b1aea9655c4bf1012e4b01. Import with your pinned system configuration.
{ pkgs, lib, ... }:
let
  desktop = pkgs.buildFHSEnv {
    name = "prism-env";
    extraBuildCommands = "touch $out/usr/share/prism-fhs";
    runScript = "/usr/bin/env";
    profile = ''
      export PRISM_FHS=1
      export GI_TYPELIB_PATH=/usr/lib/girepository-1.0
      export XDG_DATA_DIRS=/usr/share:''${XDG_DATA_DIRS:-/run/current-system/sw/share}
    '';
    targetPkgs = p: with p; [
      (python3.withPackages (ps: with ps; [ pygobject3 pillow tkinter ]))
      gtk3 glib gobject-introspection gsettings-desktop-schemas
      adwaita-icon-theme hicolor-icon-theme gdk-pixbuf pango cairo
      bash coreutils findutils gnugrep gnused gawk which file procps util-linux
      dbus dbus.lib bubblewrap flatpak xdg-dbus-proxy malcontent.out
      xdg-utils passt wayland-utils weston xwayland xorg-server xkbcomp xkeyboard-config
      xauth setxkbmap xdotool xdpyinfo xprop xset xsetroot mesa-demos
      libx11 libxfixes libxtst libxres libxcb libglvnd mesa
      marco mate-settings-daemon mate-desktop
      alsa-lib pipewire wireplumber pulseaudio dpkg squashfsTools
    ];
  };
in {
  services.flatpak.enable = true;
  services.malcontent.enable = true;
  xdg.portal.enable = true;
  xdg.portal.extraPortals = [ pkgs.xdg-desktop-portal-gtk ];
  hardware.graphics.enable = true;
  environment.systemPackages = [ desktop ];
}
