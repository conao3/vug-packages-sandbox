load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "1.37.0",
    nixpkgs_rev = "93a9ed0a866099a230ed5146a5bb7d16fd5c9b14",
    nix_attribute = ["pkgsStatic", "busybox"],
    outputs = ["out"],
)
