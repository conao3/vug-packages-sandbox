"""Record constructors for the vug-packages registry.

Changes to this file require owner approval.
"""

def package(name, license, sources, homepage = None):
    upstream = {"sources": sources}
    if homepage != None:
        upstream["homepage"] = homepage
    return {
        "schema_version": 1,
        "name": name,
        "license": license,
        "upstream": upstream,
    }

def nix_output(version, nixpkgs_rev, nix_attribute, outputs = ["out"], nix_system = "x86_64-linux"):
    return {
        "schema_version": 1,
        "version": version,
        "build": {
            "kind": "nix-output",
            "nix_system": nix_system,
            "nixpkgs_rev": nixpkgs_rev,
            "nix_attribute": nix_attribute,
            "outputs": outputs,
        },
    }

def overlay_record(
        version,
        source,
        visibility,
        reason,
        recipe,
        overlay,
        nixpkgs_rev,
        nix_attribute,
        outputs = ["out"],
        nix_system = "x86_64-linux",
        patches = [],
        dependencies = None):
    record = {
        "schema_version": 1,
        "version": version,
        "source": source,
        "build": {
            "kind": "overlay",
            "visibility": visibility,
            "reason": reason,
            "recipe": recipe,
            "overlay": overlay,
            "nix_system": nix_system,
            "nixpkgs_rev": nixpkgs_rev,
            "nix_attribute": nix_attribute,
            "outputs": outputs,
        },
        "patches": patches,
    }
    if dependencies != None:
        record["dependencies"] = dependencies
    return record
