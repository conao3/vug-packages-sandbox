load("//lib/records.star", "package")

PACKAGE = package(
    name = "nix-glibc-i686",
    license = "LGPL-2.1-or-later",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://github.com/NixOS/nixpkgs",
)
