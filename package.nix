{ lib, stdenvNoCC, buildEnv, python3, wrapGAppsHook3, makeWrapper, gobject-introspection
, gtk3, glib, pango, gdk-pixbuf, cairo, at-spi2-core, harfbuzz, librsvg
, adwaita-icon-theme, hicolor-icon-theme, gsettings-desktop-schemas
, bashInteractive, coreutils, findutils, gnugrep, gnused, gawk, which, file, procps, util-linux
, kdePackages, weston, xwayland, xorg-server, xkbcomp, xkeyboard-config
, xauth, setxkbmap, xdotool, xdpyinfo, xprop, xset, xsetroot, mesa-demos, wayland-utils
, libx11, libxcb, libxfixes, libxres, libxtst
, dbus, bubblewrap, flatpak, xdg-dbus-proxy, xdg-utils, passt, malcontent
, marco, mate-desktop, mate-settings-daemon
, dpkg, squashfsTools, cacert, libsecret, tzdata
  # false builds the Standard edition, true the Revolution edition
, revolution ? false
}:

let
  # Upstream's storage and desktop-ID namespace for each edition
  ns = if revolution then "revolution-isolated" else "wayland-isolator";
  appId = if revolution then "io.local.RevolutionIsolated" else "io.local.WaylandIsolator";
  name = if revolution then "prism-isolator-revolution" else "prism-isolator";

  python = python3.withPackages (ps: with ps; [ pygobject3 pillow tkinter ] ++ lib.optionals revolution [ discordpy ]);

  # The app expects an FHS /usr. This tree is mounted as /usr inside its own
  # sandboxes only. The manager itself stays on the host: the Flatpak import
  # check requires a root-owned system bus socket, which an outer user
  # namespace (buildFHSEnv) would hide.
  usr = buildEnv {
    name = "${name}-usr";
    paths = [
      python bashInteractive coreutils findutils gnugrep gnused gawk which file procps util-linux
      kdePackages.kwin weston xwayland xorg-server xkbcomp xkeyboard-config
      xauth setxkbmap xdotool xdpyinfo xprop xset xsetroot mesa-demos wayland-utils
      dbus bubblewrap flatpak xdg-dbus-proxy xdg-utils passt
      marco mate-desktop mate-settings-daemon
      dpkg squashfsTools tzdata
      adwaita-icon-theme hicolor-icon-theme gobject-introspection
    ] ++ map lib.getLib [
      libx11 libxcb libxfixes libxres libxtst
      flatpak glib gtk3 pango gdk-pixbuf cairo at-spi2-core harfbuzz malcontent
    ];
    pathsToLink = [ "/bin" "/lib" "/libexec" "/share" ];
    ignoreCollisions = true;
    postBuild = ''
      mkdir -p $out/local/bin
      rm -rf $out/share/glib-2.0
      mkdir -p $out/share/glib-2.0/schemas
      for p in ${marco} ${mate-desktop} ${mate-settings-daemon} ${gtk3} ${gsettings-desktop-schemas}; do
        for f in $p/share/gsettings-schemas/*/glib-2.0/schemas/*.{xml,override}; do
          if [ -e "$f" ]; then ln -sf "$f" $out/share/glib-2.0/schemas/; fi
        done
      done
      ${lib.getDev glib}/bin/glib-compile-schemas $out/share/glib-2.0/schemas
    '';
  };
in
stdenvNoCC.mkDerivation {
  pname = name;
  # Follows upstream's version, so it needs no manual bump
  version = builtins.head
    (builtins.match ".*NAME=\"Prism-Isolator-([^\"]+)\".*" (builtins.readFile ./build.py));
  src = ./.;

  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection makeWrapper ];
  buildInputs = [ gtk3 glib python ];

  # Some scripts run inside Flatpak runtimes, where store paths do not exist
  dontPatchShebangs = true;
  dontWrapGApps = true;
  dontBuild = true;

  postPatch = ''
    # Render the chosen edition with upstream's own build logic
    ${python}/bin/python3 -B - <<'PY'
    import build, pathlib
    specific = ${if revolution then "True" else "False"}
    for n in build.read("payload.txt").splitlines():
        if specific or n not in build.SPECIAL:
            p = pathlib.Path("rendered", n)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(build.render(n, build.read(n), specific))
    PY
    cp icon.png rendered/app/icon.png
    cd rendered

    state='Path(os.environ["RI_NATIVE_STATE"])'

    substituteInPlace app/desktop \
      --replace-fail '#!/usr/bin/python3 -B' '#!${python}/bin/python3 -B' \
      --replace-fail 'os.execv("/usr/bin/python3",["python3","-B",str(base/"install.py"),"remove",*sys.argv[2:]])' \
                     'sys.exit("Installed with Nix: remove it from your configuration.")' \
      --replace-fail 'if "RI_BACKEND" not in os.environ:' 'if False:' \
      --replace-fail 'open("desktop.lock","a")' 'open(target/"desktop.lock","a")' \
      --replace-fail 'Usage: ${ns}' 'Usage: ${name}'
    substituteInPlace app/isolate --replace-fail '#!/bin/bash' '#!${bashInteractive}/bin/bash'

    # The store is read-only, so state lives in the home directory
    substituteInPlace app/src/sessions.py \
      --replace-fail 'STATE=Path((BASE/"state-path").read_text())' "STATE=$state"
    substituteInPlace app/src/viewer.py \
      --replace-fail 'Path(Path("state-path").read_text())' "$state"
    # These two reads are used by the multi-session build
    substituteInPlace app/desktop \
      --replace-quiet 'Path(Path("state-path").read_text())' "$state"
    substituteInPlace app/src/sandbox \
      --replace-quiet '$(cat state-path)' '$RI_NATIVE_STATE'
    substituteInPlace app/src/sandbox \
      --replace-fail 'data=$(<state-path)' 'data=$RI_NATIVE_STATE' \
      --replace-fail '--ro-bind /usr /usr' \
        '--ro-bind ${usr} /usr --ro-bind /nix/store /nix/store --setenv GI_TYPELIB_PATH /usr/lib/girepository-1.0 --setenv GDK_PIXBUF_MODULE_FILE ${librsvg}/lib/gdk-pixbuf-2.0/2.10.0/loaders.cache' \
      --replace-fail '--tmpfs /run "''${home_layout[@]}"' \
        '--tmpfs /run "''${home_layout[@]}" --ro-bind-try /run/opengl-driver /run/opengl-driver' \
      --replace-fail '/usr/bin/bwrap "''${args[@]}"' '${bubblewrap}/bin/bwrap "''${args[@]}"'

    substituteInPlace app/src/catalog.py \
      --replace-fail '"/usr/bin/bwrap"' '"${bubblewrap}/bin/bwrap"' \
      --replace-fail '"--ro-bind","/usr","/usr"' \
        '"--ro-bind","${usr}","/usr","--ro-bind","/nix/store","/nix/store"'
    substituteInPlace app/src/xvfb.py \
      --replace-fail 'Path("/usr/bin/Xvfb")' 'Path("${usr}/bin/Xvfb")'
    substituteInPlace app/src/import_policy.py \
      --replace-fail 'shutil.which("xdg-dbus-proxy",path="/usr/bin:/bin")' '"${xdg-dbus-proxy}/bin/xdg-dbus-proxy"'

    # Nix's Python does not search /usr/lib for ctypes libraries
    for f in app/src/{screen,private_clip,inspect_file,import_policy}.py; do
      substituteInPlace $f --replace-fail 'CDLL("lib' 'CDLL("/usr/lib/lib'
    done

    # Stop the build if upstream starts reading the old state file somewhere new
    if grep -nE 'state-path"\)\.read_text|cat state-path|<state-path' app/desktop app/src/*; then
      echo 'Unpatched state-path read' >&2
      exit 1
    fi

    # Point the shared runtime checker at the immutable command, library and schema tree.

    substituteInPlace menu.desktop.in --replace-fail '"@COMMAND@"' '${name}'
  '';

  installPhase = ''
    runHook preInstall

    app=$out/share/${name}
    mkdir -p $app
    cp -r app/. $app/
    ln -s ${usr} $app/native-usr
    cp README.md $app/
    echo -n kwin > $app/backend
    echo -n ${passt}/bin/pasta > $app/pasta-path
    chmod +x $app/desktop $app/isolate $app/src/xdg-open

    install -Dm644 menu.desktop.in $out/share/applications/${appId}.desktop
    install -Dm644 icon.svg $out/share/icons/hicolor/scalable/apps/${appId}.svg

    runHook postInstall
  '';

  # makeShellWrapper: the GTK hook's binary makeWrapper has no --run
  postFixup = ''
    makeShellWrapper $out/share/${name}/desktop $out/bin/${name} \
      "''${gappsWrapperArgs[@]}" \
      --set PRISM_ZONEINFO ${tzdata}/share/zoneinfo \
      --set-default SSL_CERT_FILE ${cacert}/etc/ssl/certs/ca-bundle.crt \
      --prefix PATH : ${usr}/bin${lib.optionalString revolution ":${lib.getBin libsecret}/bin"} \
      --run 'umask 077'
  '';

  passthru = { inherit usr; };

  meta = {
    description = "Private display session manager for Linux apps";
    homepage = "https://github.com/Quexity/prism-isolator";
    platforms = [ "x86_64-linux" ];
    mainProgram = name;
  };
}
