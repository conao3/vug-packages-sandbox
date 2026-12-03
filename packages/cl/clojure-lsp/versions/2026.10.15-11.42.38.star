load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "2026.10.15-11.42.38",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["clojure-lsp"],
    outputs = ["out"],
)
