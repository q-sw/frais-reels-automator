{
  description = "Environnement de développement pour l'extraction de données PDF SNCF";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};
        pythonEnv = pkgs.python3.withPackages (ps: with ps; [
          pdfplumber
          pandas
          pdfminer-six
          google-api-python-client
          google-auth-oauthlib
          google-auth-httplib2
          pyyaml
          holidays
        ]);
      in
      {
        devShells.default = pkgs.mkShell {
          buildInputs = [
            pythonEnv
            pkgs.terraform
          ];

          shellHook = ''
            echo "Environnement de développement PDF SNCF chargé."
            echo "Python version: $(python --version)"
          '';
        };
      }
    );
}
