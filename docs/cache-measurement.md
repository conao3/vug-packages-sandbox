# Cache and review measurements

Measured on 2026-12-03 against this tree after the Starlark migration.

## Records

| Kind | Packages | Versions |
| --- | --- | --- |
| `nix-output` | 99 | 99 |
| public `overlay` | 0 | 0 |
| private (separate ledger) | 0 | 0 |

The 1196 musl recipe packages, `services/`, `systems/` and `seed.toml` were
removed. Their last state is kept at tag `v0.2.29`.

Every converted record resolves to the store paths the TOML record pinned,
except `python-torch`: it now references `python3Packages.torch` with output
`out` only, so the ten propagated Python modules the old record pinned as
extra outputs come from the environment declaration. The i686 records use
`pkgsi686Linux.<attribute>` on `x86_64-linux` and keep their store paths.

## Pull requests

Denominator: every pull request of this repository, 179 (171 merged, 8
closed unmerged). All 171 merged pull requests registered a source-built
musl package (2 also added patches); the `nix-output` records and all
repository changes were committed outside pull requests.

Reclassified under the current gate, with each package mapped to the
Nixpkgs attribute at `2786a2a72088ecf32aea5b3ec52099e6a7cff78f`:

| Classification | Pull requests |
| --- | --- |
| `record_change`, auto merge (a `nix-output` record) | 169 |
| `approval_change` (patch, would need an overlay) | 2 |
| `repository_change` | 0 |

All 172 packages they added exist in Nixpkgs (163 under the same name, 9
under a different attribute: `boehmgc`, `fdk_aac`, `delta`, `icu`,
`iso-codes`, `json_c`, `libjpeg_turbo`, `libusb1`, `gnutar`), so
169 of 171 (98.8%) would have been imported without review.

## Cache size of two generations

`python3 .github/scripts/nix-outputs.py record measure --nixpkgs-rev records
--nixpkgs-rev c555305170f8bdcc9d420912c04cdf3d6d61d08c` resolves the 103
outputs of the 99 records at their pinned revisions and at a later
`nixos-unstable` commit and walks both closures on cache.nixos.org. Every
path had a valid `cache.nixos.org-1` signature.

| Generation | Paths | Compressed (`FileSize`) | NAR |
| --- | --- | --- | --- |
| Pinned records | 1006 | 3.78 GB | 13.42 GB |
| `c555305` | 1010 | 3.29 GB | 13.35 GB |
| Both (union) | 2014 | 7.01 GB | 26.69 GB |

## Custom R2

Not needed. cache.nixos.org serves both generations of every
`nix-output` closure, and there are no exceptions, so the registry's own
cache holds 0 bytes. Even mirroring both generations (7.01 GB) would fit
under the 9 GB cap of the existing cache bucket. Future private exceptions
go to an existing authenticated Attic or Cachix cache.
