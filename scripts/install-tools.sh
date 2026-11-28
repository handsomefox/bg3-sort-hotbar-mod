#!/usr/bin/env bash
# Installs the project's tools into .tools/ from release archives pinned by SHA-256.
#
# The hash is checked before the archive is read. To bump a tool, change its row and take the new
# hash from the digest GitHub records for the release asset:
#
#   gh release view <tag> -R <owner>/<repo> --json assets \
#       --jq '.assets[] | select(.name == "<asset>") | .digest'
#
# Usage: scripts/install-tools.sh [tool...]   (no arguments installs StyLua, selene and LSLib)
set -euo pipefail

# name version sha256 url
readonly tools=(
    "stylua 2.6.0 a485f72bbfa22e4642e77a84b5edc2611a5cab7477b34e2e709dd8f78e919895 https://github.com/JohnnyMorganz/StyLua/releases/download/v2.6.0/stylua-linux-x86_64.zip"
    "selene 0.32.0 d3773393578580074386e69337d35b7acddfbaa9fc38964c07fa3e28436ade9b https://github.com/Kampfkarren/selene/releases/download/0.32.0/selene-0.32.0-linux.zip"
    "lslib 1.20.4 5e02368fb8acafda9b45acba37a3f3bf507fc3d65a083a159abbeab06337190e https://github.com/Norbyte/lslib/releases/download/v1.20.4/ExportTool-v1.20.4.zip"
    "actionlint 1.7.12 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz"
    "zizmor 1.30.1 e65324f4430c2717591937edcec90ccbefaf14c174f8ec9415e03ca875b46e1a https://github.com/zizmorcore/zizmor/releases/download/v1.30.1/zizmor-x86_64-unknown-linux-gnu.tar.gz"
)

# Installed when no tool is named. The workflow linters are for CI and workflow changes.
readonly default_tools=(stylua selene lslib)

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dest="$root/.tools"
mkdir -p "$dest/bin"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

wanted=("$@")
if ((${#wanted[@]} == 0)); then
    wanted=("${default_tools[@]}")
fi

for name in "${wanted[@]}"; do
    row=
    for candidate in "${tools[@]}"; do
        if [[ "${candidate%% *}" == "$name" ]]; then
            row=$candidate
        fi
    done
    if [[ -z "$row" ]]; then
        echo "error: no pinned release for $name" >&2
        exit 2
    fi
    read -r _ version sha256 url <<< "$row"

    stamp="$dest/$name.version"
    if [[ -f "$stamp" && "$(cat "$stamp")" == "$version $sha256" ]]; then
        echo "$name $version is already installed"
        continue
    fi

    archive="$work/$name.archive"
    curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 --retry 3 \
        --output "$archive" "$url"
    echo "$sha256  $archive" | sha256sum --check --strict --quiet

    case "$name" in
        lslib)
            rm -rf "$dest/lslib"
            unzip -q "$archive" -d "$work/lslib"
            if [[ ! -f "$work/lslib/Packed/LSLib.dll" ]]; then
                echo "error: LSLib.dll not found in $url" >&2
                exit 1
            fi
            mv "$work/lslib/Packed" "$dest/lslib"
            ;;
        *)
            if [[ "$url" == *.tar.gz ]]; then
                mapfile -t entries < <(tar -tzf "$archive" | awk -F/ -v name="$name" '$NF == name')
                if ((${#entries[@]} != 1)); then
                    echo "error: expected one $name in $url, found ${#entries[@]}" >&2
                    exit 1
                fi
                tar -xzf "$archive" -C "$work" -- "${entries[0]}"
                install -m 755 "$work/${entries[0]}" "$dest/bin/$name"
            else
                unzip -q -o "$archive" "$name" -d "$work"
                install -m 755 "$work/$name" "$dest/bin/$name"
            fi
            ;;
    esac
    echo "$version $sha256" > "$stamp"
    echo "installed $name $version"
done
