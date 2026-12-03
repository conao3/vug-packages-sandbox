load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "24.0.0-unstable-2026-08-03",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["triton-llvm"],
    outputs = ["out"],
)
