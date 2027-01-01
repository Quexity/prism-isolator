# Release checklist

For approved Prism releases, upload two files manually.

- `Prism-Isolator-<version>-Revolution.sh`
- `Prism-Isolator-<version>-source.zip`

Put the SHA-256 of both files in the GitHub release body. GitHub automatically adds its own tag-based **Source code (zip)** and **Source code (tar.gz)** links. The Prism source ZIP is the build’s documented, reproducible source bundle and includes the Nix flake. Keep the Standard installer, separate checksum file and standalone notes file in local build output. This checklist applies to new releases. Existing releases stay as published. For an experimental release, include the channel suffix in the version and add `--prerelease` to the command.

## Prepare and review

1. Build from the exact reviewed commit into two empty directories with `python3 -B build.py OUTPUT`. Verify both builds agree byte for byte. Run the applicable checks in [BUILD.md](../BUILD.md).
2. Verify the tagged commit and release version agree with the assets. Check the source ZIP contains the flake, the lockfile, Nix package and module definitions, documentation, reviewed screenshots and build inputs. Check for private files or credentials.
3. Prepare release notes as a local file and append a fenced `sha256` block containing the two public files. Verify the hashes against the files you will upload.
4. After approval, create a draft against the already reviewed, existing tag. Review the draft and its two uploaded files before publishing.

The following command is for a future approved release. Set `dist` to the output directory and `notes` to the reviewed release-body file.

```bash
version='<version>'
tag="v${version}"
installer="Prism-Isolator-${version}-Revolution.sh"
source_zip="Prism-Isolator-${version}-source.zip"

(
  cd "$dist"
  sha256sum -- "$installer" "$source_zip"
)

gh release create "$tag" \
  "$dist/$installer" "$dist/$source_zip" \
  --repo Quexity/prism-isolator --verify-tag --draft \
  --title "Prism Isolator ${version}" --notes-file "$notes"
```
