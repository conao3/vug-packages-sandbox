load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "2.15.0",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["python3Packages", "torch"],
    outputs = ["out"],
)
