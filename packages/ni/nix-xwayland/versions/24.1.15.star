load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "24.1.15",
    nixpkgs_rev = "93a9ed0a866099a230ed5146a5bb7d16fd5c9b14",
    nix_attribute = ["xwayland"],
    outputs = ["out"],
)
