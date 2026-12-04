load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "1.5.0.6",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["flac"],
    outputs = ["bin", "out"],
)
