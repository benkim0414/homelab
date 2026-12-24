#!/usr/bin/env bash
# Runs as root in the build of the image.
set -euo pipefail

# A day of the Arch archive that has Weston 15.0.1. Newer days have Weston 16.
arch_day=2026/12/17
node_version=26.12.0
node_sha256=fd47865ecd6391ebb431fc815e01b9135bf83ded5cf373247e9331e196b7aded

printf 'Server=https://archive.archlinux.org/repos/%s/$repo/os/$arch\n' "$arch_day" \
  > /etc/pacman.d/mirrorlist
# A build container has no mount list for CheckSpace and no Landlock for the
# download sandbox of pacman.
sed -i 's/^CheckSpace/#CheckSpace/; s/^\[options\]/[options]\nDisableSandbox/' /etc/pacman.conf
pacman -Syu --noconfirm --needed \
  weston vulkan-swrast vulkan-icd-loader libxkbcommon libxcb xkeyboard-config \
  ttf-dejavu git openssh jq procps-ng
rm -rf /var/cache/pacman/pkg/* /var/lib/pacman/sync/* /usr/share/man /usr/share/doc

node="node-v$node_version-linux-x64.tar.xz"
curl --proto '=https' --tlsv1.2 -fsSL --retry 5 -o "/tmp/$node" \
  "https://nodejs.org/dist/v$node_version/$node"
printf '%s  %s\n' "$node_sha256" "/tmp/$node" | sha256sum --check --strict
tar -xf "/tmp/$node" --strip-components=1 -C /usr/local
rm "/tmp/$node"

# The home folder is a volume of the pod.
useradd --uid 1000 --home-dir /home/runner --no-create-home --shell /usr/bin/bash runner
