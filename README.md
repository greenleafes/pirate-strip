# Pirate Strip

A dynamically resizable, always-on-top roguelike semi-idle pirate ship desktop strip built with Python, GTK4, and Cairo.

## Features

- **Painterly Maritime Ink & Oil Renderer**: Stratified sunlit cloud decks, multi-plane coastal headlands, weathered stone-and-timber ports, translucent wave swells with lacy foam crests, backlit canvas sails, and tapered water reflections across five seas (*Emerald Shallows -> Merchant Strait -> Stormbreaker Reef -> Cursed Foglands -> Kraken's Abyss*).
- **Resizable & Always-on-Top Strip Window**: Shrinks down to ultra-slim desktop bars (`320x48` minimum) with borderless **Deck Strip** mode (`B`) and native **KDE Plasma 6 Wayland** / **X11** Keep-Above support (`O`).
- **Tactical Semi-Idle Combat**: Pilot manually (`WASD` / Arrow keys + `Space`) or engage **Autopirate** (`T`), cycle **Iron / Chain / Greek Fire** ammo (`Q`), launch **Grappling & Boarding** raids (`C`), trigger **Barrages** (`R`), detonate floating Powder Kegs, and build **Plunder Fever** combos + **Relic Boons**.
- **3-Day Economy, Drydock & Custom Livery**: Haul cargo crates, fish, and floating doubloons to port (`G`); hire Officers and Deckhands; unlock bespoke vessels (*Wanderer Sloop*, *Razor Cutter*, *Crimson Bombard*, *Gilded Corsair*, *Dragon Turtle*); paint custom `12x8` pixel flags; and challenge rivals with **PvP Fleet Intercept Codes** (`Enter`).
- **Fresh Sessions by Default**: Launches fresh without reading/writing disk save state unless started with `--save`.

## Requirements

- Python `3.10+`
- System GTK4 + PyGObject + Pycairo packages:
  - **Arch / SteamOS**: `sudo pacman -S python-gobject python-cairo gtk4`
  - **Ubuntu / Debian**: `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0`
  - **Fedora**: `sudo dnf install python3-gobject python3-cairo gtk4`

## Quick Start

```bash
git clone https://github.com/greenleafes/pirate-strip.git
cd pirate-strip
python3 main.py
```

Optional CLI flags:

- `python3 main.py --save` — Enable persistent `save.json` progression between launches.
- `python3 main.py --keep-existing` — Launch alongside an already open Pirate Strip window instead of replacing it.

## Desktop Shortcut Installation (Linux / SteamOS KDE)

```bash
chmod +x install.sh
./install.sh
```

This installs **Pirate Strip** into `~/.local/share/applications/` and creates a Desktop launcher if `~/Desktop` exists. Uninstall anytime with `./install.sh --uninstall`.

## Controls

- `WASD` / `Arrow Keys`: Steer ship across waves & depth lanes
- `Space`: Fire broadside cannons (or `Sail` in harbor)
- `Q`: Cycle cannonball ammo (*Heavy Iron* / *Chain Shot* / *Greek Fire*)
- `R`: Heavy **Barrage** volley
- `C`: **Grapple & Board** nearby weakened ships
- `E`: **Patch Hull** using Food
- `T`: Toggle **Autopirate** AI helm & gunnery
- `K`: Toggle **Corsair Signal Kite**
- `G` / `U`: Sail to Port / open **Port Shop**
- `Enter`: Open **PvP Fleet Intercept Code** bar
- `B` / `O` / `P` / `M` / `Esc`: Toggle Deck Strip / Always On Top / Anchor Pause / Sound / **Captain's Quarters** menu

## Tests

```bash
python3 -m unittest discover -s tests -v
```
