{
  description = "Prism Isolator";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      pkgs = nixpkgs.legacyPackages.x86_64-linux;
      standard = pkgs.callPackage ./package.nix { };
    in
    {
      packages.x86_64-linux = {
        default = standard;
        revolution = standard.override { revolution = true; };
      };

      # programs.prism-isolator: installs one edition and enables what it needs
      nixosModules.default = { config, lib, pkgs, ... }:
        let cfg = config.programs.prism-isolator;
        in {
          options.programs.prism-isolator = {
            enable = lib.mkEnableOption "Prism Isolator";
            edition = lib.mkOption {
              type = lib.types.enum [ "standard" "revolution" ];
              default = "standard";
              description = "Which edition to install.";
            };
          };

          config = lib.mkIf cfg.enable {
            environment.systemPackages = [
              (pkgs.callPackage ./package.nix { revolution = cfg.edition == "revolution"; })
            ];
            services.flatpak.enable = true;
            services.malcontent.enable = true;
            hardware.graphics.enable = true;
          };
        };
    };
}
