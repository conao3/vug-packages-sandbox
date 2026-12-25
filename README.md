# vug-packages-sandbox

> [!NOTE]
> **Project status**: `vug-packages-sandbox` is no longer under active development. This repository remains public as a reference; see [Three Walls I Hit Building vug, a Custom Environment Manager on Nix, in 16 Days](https://s.conao3.com/blog/2026/126d56) for the measured results behind this decision.

The public package registry for [vug](https://github.com/conao3/rust-vug).
Every record is deterministic Starlark: it is evaluated without I/O, network,
environment variables, time, randomness or processes, and may only `load()`
`//lib/*.star` and modules of its own package.

```text
lib/
  records.star
packages/
  im/imagemagick/
    package.star
    versions/
      7.1.2-35.star
```

`package.star` exports `PACKAGE`; `versions/<version>.star` exports
`RECORD`. Almost every record is a `nix-output` reference to an output of a
pinned Nixpkgs revision that cache.nixos.org already serves:

```starlark
load("//lib/records.star", "nix_output")

RECORD = nix_output(
    version = "7.1.2-35",
    nixpkgs_rev = "2786a2a72088ecf32aea5b3ec52099e6a7cff78f",
    nix_attribute = ["imagemagick"],
    outputs = ["out"],
)
```

The few packages that Nixpkgs cannot serve are public `overlay` records
(`overlay_record` in `lib/records.star`). Private exceptions never enter this
repository; see [docs/records.md](docs/records.md).

Check the tree with:

```console
$ nix run github:conao3/rust-vug -- record check-tree --root .
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for adding a package and
[docs/cache-measurement.md](docs/cache-measurement.md) for the cache and
review measurements.
