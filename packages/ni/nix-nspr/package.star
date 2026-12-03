load("//lib/records.star", "package")

PACKAGE = package(
    name = "nix-nspr",
    license = "MPL-2.0",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://github.com/NixOS/nixpkgs",
)
