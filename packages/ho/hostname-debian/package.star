load("//lib/records.star", "package")

PACKAGE = package(
    name = "hostname-debian",
    license = "GPL-2.0-or-later",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://tracker.debian.org/pkg/hostname",
)
