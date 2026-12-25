# Adding a package

A change adds or updates exactly one package: the files under
`packages/<shard>/<name>/` and nothing else. `<shard>` is the first two
characters of the name (a one-character name is followed by an
underscore). The record format is specified in
[docs/record.md](https://github.com/conao3/rust-vug/blob/master/docs/record.md)
and [docs/records.md](docs/records.md).

## Steps

1. Find the Nixpkgs attribute and outputs at a Nixpkgs commit whose
   outputs cache.nixos.org serves (a `nixos-unstable` commit):

   ```console
   $ nix eval --raw github:NixOS/nixpkgs/<rev>#imagemagick.outPath
   ```

2. Write `package.star` with `package(...)` and
   `versions/<version>.star` with `nix_output(...)` from
   `//lib/records.star`. `version` must equal the file name.
3. Check the tree and the signed cache closure:

   ```console
   $ nix run github:conao3/rust-vug -- record check-tree --root .
   $ nix build github:conao3/rust-vug -o vug
   $ VUG=vug/bin/vug python3 .github/scripts/nix-outputs.py record check-closure --base origin/master --head HEAD
   ```

A change to `.github/scripts/` also runs its offline tests:

```console
$ python3 -m unittest discover -s .github/scripts/tests
```

## Review

The merge gate evaluates `base` and `head` and classifies the change:

- `record_change`: a `nix-output` record added or updated, or a new
  version of an existing public overlay. Merged without review once every
  required check passes.
- `approval_change`: a changed `source` of an existing version, a deleted
  version, or a patch, overlay or recipe added or changed. Every required
  check must pass, then the owner approves the latest head.
- `repository_change`: anything outside `packages/`, including `lib/`.
  Requires owner approval.

Use an `overlay` record only for one of the reasons `fast-lane`, `missing`,
`patch` or `upstream-binary`, and state the reason in the pull request.
