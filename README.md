<div align="center">

# Pirate Strip

**An always-on-top, dynamically resizable maritime roguelike desktop strip built with pure Python, GTK4, and Cairo.**

[![Release v1.0.0](https://img.shields.io/github/v/release/greenleafes/pirate-strip?style=flat-square&color=d4a238&label=Release)](https://github.com/greenleafes/pirate-strip/releases/tag/v1.0.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-2f6b58?style=flat-square)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-284d78?style=flat-square)](https://www.python.org/)
[![GTK4 + Cairo](https://img.shields.io/badge/UI-GTK4%20%2B%20Cairo-8e2b27?style=flat-square)](https://gtk.org/)

<img src="assets/pirate_strip_demo.gif" alt="Pirate Strip live animated broadside gameplay" width="100%"/>

*Pin a living 60 FPS ink-and-oil pirate sea lane right across the edge of your Linux or Steam Deck workspace—with zero external sprite assets.*

</div>

---

## Visual Showcase

| Port Nassau at Dawn | Merchant Strait Broadside |
| :---: | :---: |
| <img src="assets/harbor_dawn.png" alt="Port Nassau Harbor at Dawn"/> | <img src="assets/broadside_battle.png" alt="Broadside combat with Greek Fire & Chain Shot"/> |
| **Cursed Foglands Storm** | **Kraken's Abyss Volcanic Dusk** |
| <img src="assets/cursed_foglands.png" alt="Cursed Foglands Abbey and Bioluminescent Storm"/> | <img src="assets/abyss_twilight.png" alt="Kraken's Abyss Volcanic Twilight"/> |

## Why Pirate Strip?

- **Built for Side-of-Screen Play**: Shrinks smoothly down to `320x48` with borderless **Deck Strip** mode (`B`) and native **KDE Plasma 6 Wayland / X11 Always-on-Top** stacking (`O`).
- **Procedural Ink & Oil Cairo Engine**: Stratified cloud decks, craggy coastal headlands, custom beveled sails, tattered Corsair war-kites, lacy ocean foam, and shattering celestial reflections—100% drawn in code (`~7 ms` per frame).
- **Semi-Idle Tactical Roguelike Loop**: Pilot manually (`WASD` / Arrows + `Space`) or let **Autopirate** (`T`) take the helm while you work. Switch **Heavy Iron / Chain Shot / Greek Fire** (`Q`), grapple weakened ships (`C`), detonate floating Powder Kegs, and trigger **Plunder Fever** combos & **Relic Boons**.
- **Fleet Drydock & Custom Livery**: Earn Doubloons to unlock *Razor Cutter*, *Crimson Bombard*, *Gilded Corsair*, and *Dragon Turtle*, paint custom `12x8` pixel flags, and recruit Officers & Deckhands across five seas.
- **PvP Fleet Intercept Codes**: Press `Enter` to reveal your **Fleet Code** or paste a friend's code to hunt down a deterministic NPC rival sailing their ship & livery. *Share your Fleet Code in Discussions or Issues!*
- **Ephemeral Fresh Launches**: Starts fresh without polluting your disk (`--save` flag enables persistence).

## Quick Start

### Dependencies

- Python `3.10+`
- System GTK4, PyGObject, and Pycairo:
  - **Arch / SteamOS**: `sudo pacman -S python-gobject python-cairo gtk4`
  - **Ubuntu / Debian**: `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0`
  - **Fedora**: `sudo dnf install python3-gobject python3-cairo gtk4`

### Run or Install

```bash
git clone https://github.com/greenleafes/pirate-strip.git
cd pirate-strip
python3 main.py
```

Install the **Desktop & Application Menu launcher** (KDE / SteamOS / GNOME):

```bash
chmod +x install.sh
./install.sh
```

Or download a packaged release archive directly from [**Releases**](https://github.com/greenleafes/pirate-strip/releases/tag/v1.0.0). Packaging templates for **AUR** (`packaging/aur/PKGBUILD`), **Flatpak** (`packaging/flatpak/`), and **AppStream** (`packaging/appstream/`) are also included.

Optional CLI flags:
- `python3 main.py --save` — Persist run state (`~/.local/share/pirate_strip/save.json`).
- `python3 main.py --keep-existing` — Launch alongside an already open strip instead of replacing it.

## Controls

| Key / Input | Action |
| :--- | :--- |
| `WASD` / `Arrows` | Steer ship & dodge broadsides |
| `Space` | Fire cannons (or Sail in harbor) |
| `Q` | Cycle ammo (*Iron* / *Chain* / *Greek Fire*) |
| `R` / `C` / `E` | Heavy **Barrage** / **Grapple & Board** / **Patch Hull** |
| `T` / `K` | Toggle **Autopirate** AI / **Corsair Signal Kite** |
| `G` / `U` | Sail toward Dock / open **Port Shop** |
| `Enter` | Open **PvP Fleet Intercept Code** bar |
| `B` / `O` / `P` / `M` / `Esc` | **Deck Strip** / **Always On Top** / **Pause** / **SFX** / **Captain's Quarters** |

## Tests

```bash
python3 -m unittest discover -s tests -v
```
