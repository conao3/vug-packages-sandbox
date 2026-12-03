load("//lib/records.star", "package")

PACKAGE = package(
    name = "gcc",
    license = "GPL-3.0-or-later",
    sources = ["https://cache.nixos.org/"],
    homepage = "https://gcc.gnu.org/",
)
