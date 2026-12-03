load("//lib/records.star", "package")

PACKAGE = package(
    name = "nix-gcc-libs-i686",
    license = "GPL-3.0-or-later WITH GCC-exception-3.1",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://github.com/NixOS/nixpkgs",
)
