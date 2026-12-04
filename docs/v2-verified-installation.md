# Install Decksmith V2

On Fedora Workstation 44 or 45, the [one-command installer](install-decksmith.md)
downloads and verifies the same signed V2 archive. Use the steps below if you
prefer to verify the files manually or are trying an experimental V2 preview.

Choose your [download for Linux x86_64](../README.md#downloads-and-compatibility).
In an empty download directory, save the archive, `decksmith-install.py`, `package_io.py`, `INSTALL.md`,
`candidate.json`, and `SHA256SUMS`, along with their six `.asc` signatures and
`decksmith-release-public-key.asc`. Keep all the files from one release together.

Install the runtime prerequisites for your desktop first. See the
[Fedora](dependencies.md), [Debian](debian-preview-installation.md),
[Ubuntu](ubuntu-preview-installation.md), and [Pop!_OS](popos-preview-installation.md)
dependency lists. The portable preview uses Python 3 with PyGObject, Cairo and
Pillow, GTK 4, libadwaita, librsvg, D-Bus, systemd, and the standard PipeWire or
PulseAudio utilities for your distribution. GNOME-specific features depend on
the services available on the host. The portable preview passed Studio checks
on virtual devices, with isolated X11 on Arch and Omarchy.

## Verify the files

The Decksmith release key fingerprint is `EFDFA90BCAB59387F41D5E48F15E8B7FC25E4A3F`.
The [maintainer’s public key](decksmith-release-public-key.asc) is also available
in the source repository. Run the following from the directory containing one
download set. It checks the fingerprint and verifies the six signed files before
any installer code runs.

```sh
set -eu
verification_dir=$(mktemp -d)
trap 'rm -rf -- "$verification_dir"' EXIT
pin=EFDFA90BCAB59387F41D5E48F15E8B7FC25E4A3F
key=decksmith-release-public-key.asc
actual=$(gpg --no-options --homedir "$verification_dir" --batch --with-colons \
    --show-keys "$key" | awk -F: '$1 == "fpr" {print $10}')
test "$actual" = "$pin"
gpg --no-options --homedir "$verification_dir" --batch --dearmor \
    --output "$verification_dir/decksmith.gpg" "$key"
set -- ./*.tar.gz
test "$#" -eq 1
archive=$1
for file in "$archive" decksmith-install.py package_io.py INSTALL.md candidate.json SHA256SUMS; do
    gpgv --homedir "$verification_dir" --keyring "$verification_dir/decksmith.gpg" \
        "$file.asc" "$file"
done
sha256sum -c SHA256SUMS
```

The Fedora `v2.0.0` download is `decksmith-linux-x86_64.tar.gz` from build
source `1912496fa360033067610bca6e92e230142f5b1a`. Its expected SHA-256 is
`f264e6c9498973ef410ea45780e0144023ddcce0432fc9c55d3f6b3802a63b97`.

## Install or upgrade

Save any edits you want to keep. Release held push-to-talk controls, stop
**Background controls**, and close Studio. If you're upgrading a managed
installation, run `decksmith-manage backup` and keep the printed backup path.

In the same shell where the checks passed, install the verified archive as your
regular desktop user.

```sh
python3 -E -s ./decksmith-install.py install "$archive"
```

Open Studio from the app menu. Check **About → Release**, then start background
controls and try a familiar control on each Deck. To restore the previous
build, stop background controls, close Studio, and run
`decksmith-manage rollback`. See [backup and recovery](installation.md#backup-and-recovery)
for saved-layout compatibility and recovery details.
