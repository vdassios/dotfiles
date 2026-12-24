#!/bin/bash
# Stowed to ~/.config/aerospace/dwindle.sh from macos/aerospace in ~/dotfiles.
# Run for every new window by the on-window-detected callback in aerospace.toml.
#
# Tiles like Hyprland's dwindle layout: the second window splits the screen side
# by side, the third splits the second one top and bottom, and so on. AeroSpace
# puts a new window next to the focused one, in the same container. From the
# third window on, this joins the new window with that neighbour, so the pair
# gets its own container at right angles to the parent.

export PATH="/opt/homebrew/bin:$PATH"

# AeroSpace passes the new window in AEROSPACE_WINDOW_ID.
id=${AEROSPACE_WINDOW_ID:?}
count=$(aerospace list-windows --workspace focused --count)
if [ "$count" -eq 2 ]; then
  aerospace layout --window-id "$id" horizontal
  exit 0
fi
[ "$count" -ge 3 ] || exit 0

layout=$(aerospace list-windows --workspace focused --format '%{window-id} %{window-parent-container-layout}' |
  awk -v id="$id" '$1 == id { print $2 }')
case $layout in
  h_tiles) aerospace join-with --window-id "$id" left ;;
  v_tiles) aerospace join-with --window-id "$id" up ;;
esac
