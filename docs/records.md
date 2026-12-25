# Records

## Official cache references

A `nix-output` record names `nix_system`, a 40-digit `nixpkgs_rev`, the
attribute path `nix_attribute` and its `outputs`. It carries no source,
patches or dependencies: `vug record lock` resolves the store paths with
`nix eval` at that revision and verifies every closure entry against the
substituters and keys of the user's `trust.toml`.

CI runs `nix-outputs.py record check-closure` on the changed `nix-output`
version records: every record when `lib/` changes, and every version of a
package when any of its other files changes. `overlay` records are skipped
because cache.nixos.org does not serve them. It evaluates the records with
`vug record check-tree --evaluated`, resolves the outputs at their pinned
revision and checks that every path of the closure has a valid
`cache.nixos.org-1` signature.

## Exceptions

An `overlay` record builds through a reviewed Nix overlay on top of the
pinned Nixpkgs revision. Public overlays need `visibility = "public"` and
one of the reasons `fast-lane`, `missing`, `patch` or `upstream-binary`;
`vug record check-tree` rejects a private visibility or the `private`
reason in this repository.

Private exceptions live in a separate access-controlled ledger with the
same layout and their own `lib/records.star`. Its source URLs, commits,
closures and artifacts never appear here. Their outputs are served from an
existing authenticated cache (an Attic instance or a private Cachix cache):
the user lists that substituter and its public key under a separate profile
in `trust.toml`, so `vug record lock` fetches and verifies those closures
the same way as cache.nixos.org.

The public ledger currently has 0 public and 0 private exceptions.
