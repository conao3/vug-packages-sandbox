load("//lib/records.star", "package")

PACKAGE = package(
    name = "nix-busybox",
    license = "GPL-2.0-only",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://github.com/NixOS/nixpkgs",
)
