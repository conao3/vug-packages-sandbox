load("//lib/records.star", "package")

PACKAGE = package(
    name = "nix-xz",
    license = "0BSD AND LGPL-2.1-or-later AND GPL-2.0-or-later",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://github.com/NixOS/nixpkgs",
)
