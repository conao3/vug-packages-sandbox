load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "14.4.2-unstable-2021-05-09",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["sox"],
    outputs = ["out"],
)
