"""Core roguelike semi-idle simulation engine for Pirate Strip."""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from typing import List, Optional, Tuple

from .ambience import AmbienceSystem, HarpoonCast
from .models import (
    BOUNTY_CONTRACTS,
    CARGO_PRICES,
    DECKHAND_META,
    FLAG_EMBLEMS,
    FLAG_PATTERNS,
    FLAG_SHAPES,
    HARBOR_NAMES,
    LIVERY_PALETTE,
    MAX_UPGRADE_LEVEL,
    OFFICER_META,
    REGIONS,
    RELIC_BOONS,
    SAIL_PATTERNS,
    STARTER_SHIPS,
    UPGRADE_META,
    BountyContract,
    Cannonball,
    Cloud,
    CrewRoster,
    DialogueLine,
    EnemyShip,
    FloatingLoot,
    FloatingText,
    GameState,
    HallOfFame,
    Landmark,
    Particle,
    SeaRegion,
    ShipLivery,
    StarterShip,
    UpgradeState,
    ship_class_name,
    ship_upgrade_cap,
)


DEFAULT_SAVE_PATH = Path.home() / ".local" / "share" / "pirate_strip" / "save.json"
PORT_APPROACH_SECONDS = 60.0  # 1-minute sail timer once Go to Port is pressed
PVP_INTERCEPT_SECONDS = 15.0  # Short intercept chase to rival's coordinates

# (hp_base, speed, dmg_per_ball, volley_count, gold_base, xp_base, label)
ENEMY_TEMPLATES = {
    "gunboat": (68.0, 44.0, 12.0, 1, 18, 16, "Raider Gunboat"),
    "sloop": (105.0, 38.0, 16.0, 1, 24, 20, "Corsair Sloop"),
    "xebec": (138.0, 46.0, 17.0, 2, 32, 26, "Corsair Xebec"),
    "corvette": (148.0, 42.0, 20.0, 1, 34, 28, "Black Corvette"),
    "junk": (185.0, 38.0, 21.0, 2, 44, 34, "Jade War Junk"),
    "brig": (210.0, 34.0, 24.0, 1, 46, 36, "Iron Brigantine"),
    "frigate": (295.0, 30.0, 17.0, 2, 66, 48, "War Frigate"),
    "dragon_turtle": (320.0, 28.0, 24.0, 2, 74, 54, "Dragon Turtle Ship"),
    "submersible": (260.0, 35.0, 20.0, 2, 68, 50, "Brass Nautilus"),
    "dutchman": (340.0, 32.0, 22.0, 2, 78, 58, "Barnacle Dread-Ship"),
    "galleon": (410.0, 26.0, 22.0, 2, 92, 66, "Heavy Galleon"),
    "serpent": (230.0, 40.0, 25.0, 1, 56, 42, "Sea Serpent"),
    "kraken": (350.0, 26.0, 19.0, 2, 84, 62, "Abyssal Kraken"),
}


def wave_height(world_x: float, t: float, storm: bool = False) -> float:
    """Return slow rolling vertical wave displacement in world units."""
    amp_mult = 1.45 if storm else 1.0
    return (
        math.sin(world_x * 0.030 + t * 1.15) * 4.2 * amp_mult
        + math.sin(world_x * 0.016 - t * 0.80) * 2.4 * amp_mult
    )


def wave_angle(world_x: float, t: float, storm: bool = False) -> float:
    """Return gentle pitch angle in radians matching the local wave slope."""
    eps = 4.0
    dy = wave_height(world_x + eps, t, storm) - wave_height(world_x - eps, t, storm)
    return math.atan2(dy, eps * 2.0) * 0.62


class PirateEngine:
    """Simulates relaxed voyages, weighty broadside duels, food/hull survival, and ports."""

    def __init__(
        self,
        save_path: Optional[Path] = DEFAULT_SAVE_PATH,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.save_path = save_path
        self.rng = rng or random.Random()
        self.state = GameState()
        self.hall_of_fame = HallOfFame()
        self.ambience = AmbienceSystem(self.rng)
        self.steer_x = 0.0
        self.steer_y = 0.0
        self.viewport_w = 1240.0
        self.viewport_h = 180.0
        self._sound_queue: List[str] = []
        self._init_scenery()

    def emit_sound(self, name: str) -> None:
        if len(self._sound_queue) < 24:
            self._sound_queue.append(name)

    def pop_sounds(self) -> List[str]:
        if not self._sound_queue:
            return []
        items = list(self._sound_queue)
        self._sound_queue.clear()
        return items

    # ------------------------------------------------------------------
    # Viewport & coordinate mapping
    # ------------------------------------------------------------------
    def set_viewport(self, width: float, height: float) -> None:
        self.viewport_w = max(240.0, float(width))
        self.viewport_h = max(44.0, float(height))

    def render_scale(self) -> float:
        return max(0.24, min(2.0, self.viewport_h / 215.0))

    def waterline_y(self) -> float:
        return self.viewport_h * 0.64

    def ship_screen_x(self) -> float:
        return max(75.0, min(self.viewport_w * 0.22, 260.0))

    def visible_right_dx(self) -> float:
        return (self.viewport_w - self.ship_screen_x()) / self.render_scale()

    def visible_left_dx(self) -> float:
        return -self.ship_screen_x() / self.render_scale()

    def world_to_screen(self, dx: float, dy: float) -> Tuple[float, float]:
        s = self.render_scale()
        return self.ship_screen_x() + dx * s, self.waterline_y() + dy * s

    def screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        s = self.render_scale()
        return (sx - self.ship_screen_x()) / s, (sy - self.waterline_y()) / s

    # ------------------------------------------------------------------
    # Helpers & Derived Stats
    # ------------------------------------------------------------------
    def current_region(self) -> SeaRegion:
        idx = max(0, min(len(REGIONS) - 1, self.state.region_index))
        return REGIONS[idx]

    def starter_ship(self) -> StarterShip:
        return STARTER_SHIPS.get(self.state.ship_id, STARTER_SHIPS["sloop"])

    def relic_count(self, key: str) -> int:
        return self.state.relics.count(key)

    def grant_relic(self, key: str) -> bool:
        if key not in RELIC_BOONS:
            return False
        self.state.relics.append(key)
        name, desc = RELIC_BOONS[key]
        if key == "iron_ribs":
            self.state.hp = min(self.effective_max_hp(), self.state.hp + 25.0)
        self.spawn_burst(self.state.player_dx, self.state.player_dy - 14.0, 14, (0.98, 0.86, 0.34), "gold")
        self.spawn_text(self.state.player_dx, self.state.player_dy - 46.0, f"Relic: {name} ({desc})", (1.0, 0.90, 0.38))
        self.emit_sound("level_up")
        self.save()
        return True

    def effective_max_hp(self) -> float:
        base = self.state.upgrades.max_hp * self.starter_ship().hp_mult
        return round(base + self.relic_count("iron_ribs") * 25.0, 1)

    def effective_speed(self) -> float:
        rig_mult = 1.0 + self.state.crew_roster.riggers * 0.05
        relic_mult = 1.14 ** self.relic_count("gale_sails")
        return self.state.upgrades.speed * self.starter_ship().speed_mult * rig_mult * relic_mult

    def effective_crit_chance(self) -> float:
        lookout_bonus = self.state.crew_roster.lookouts * 0.04
        fever_bonus = 0.15 if self.state.fever_timer > 0.0 else 0.0
        relic_bonus = self.relic_count("black_powder") * 0.08
        return min(
            0.82,
            self.state.upgrades.crit_chance
            + self.starter_ship().crit_bonus
            + lookout_bonus
            + fever_bonus
            + relic_bonus,
        )

    def effective_armor(self) -> float:
        base = (self.state.upgrades.hull - 1) * 0.045 + self.relic_count("iron_ribs") * 0.08
        return min(0.55, max(0.0, base))

    def max_upgrade_level(self) -> int:
        return min(MAX_UPGRADE_LEVEL, ship_upgrade_cap(self.state.level))

    def max_deckhands(self) -> int:
        return 4 + (self.state.upgrades.hull - 1) * 2

    def deckhand_hire_cost(self, role: str) -> int:
        meta = DECKHAND_META[role]
        cur = self.state.crew_roster.count_of(role)
        return int(round(int(meta["base_cost"]) * (1.28 ** cur)))

    def has_officer(self, key: str) -> bool:
        return key in self.state.officers

    def max_officers(self) -> int:
        return 3 if self.state.upgrades.crew >= 4 else 2

    def cargo_count(self) -> int:
        return sum(self.state.cargo.values())

    def cargo_capacity(self) -> int:
        bonus = (8 if self.has_officer("quartermaster") else 0) + self.starter_ship().cargo_bonus
        return self.state.upgrades.cargo_capacity + bonus

    def cargo_value(self) -> int:
        region = self.current_region()
        lookout_mult = 1.0 + self.state.crew_roster.lookouts * 0.08
        mult = (
            region.loot_mult
            * self.state.upgrades.loot_multiplier
            * self.starter_ship().cargo_value_mult
            * lookout_mult
        )
        if self.has_officer("quartermaster"):
            mult *= 1.25
        hot = self.state.port_hot_cargo
        raw = sum(
            count * CARGO_PRICES.get(kind, 5) * (1.55 if kind == hot else 1.0)
            for kind, count in self.state.cargo.items()
        )
        return int(round(raw * mult))

    def effective_damage(self, manual: bool = False) -> float:
        gunner_mult = 1.0 + self.state.crew_roster.gunners * 0.06
        relic_mult = 1.12 ** self.relic_count("black_powder")
        dmg = (
            self.state.upgrades.cannon_damage
            * self.starter_ship().damage_mult
            * gunner_mult
            * relic_mult
        )
        if self.has_officer("gunner"):
            dmg *= 1.28
        if manual:
            dmg *= 1.20
        return dmg

    def effective_reload(self) -> float:
        crew_speed = max(0.55, 1.0 - self.state.crew_roster.gunners * 0.05)
        relic_speed = 0.86 ** self.relic_count("twin_breech")
        base = self.state.upgrades.reload_time * self.starter_ship().reload_mult * crew_speed * relic_speed
        if self.state.fever_timer > 0.0:
            base *= 0.65
        if self.state.food <= 0.0:
            base *= 1.55
        return max(0.65, base)

    def ship_manifest_summary(self) -> str:
        st = self.state
        relic_txt = f"  |  Relics {len(st.relics)}" if st.relics else ""
        return (
            f"DMG {int(round(self.effective_damage()))}  |  "
            f"Reload {self.effective_reload():.1f}s  |  "
            f"Armor {int(round(self.effective_armor() * 100))}%  |  "
            f"Crit {int(round(self.effective_crit_chance() * 100))}%  |  "
            f"Crew {st.crew_roster.total()}/{self.max_deckhands()}  |  "
            f"Cap Lv.{self.max_upgrade_level()}{relic_txt}"
        )

    def barrage_cooldown_max(self) -> float:
        return 9.0 if self.has_officer("powder_monkey") else 13.0

    # ------------------------------------------------------------------
    # Initialization & Persistence
    # ------------------------------------------------------------------
    def _init_scenery(self) -> None:
        if not self.state.clouds:
            self.state.clouds = [
                Cloud(
                    x_frac=i / 5.0 + self.rng.uniform(0.0, 0.14),
                    y_frac=self.rng.uniform(0.12, 0.42),
                    scale=self.rng.uniform(0.65, 1.25),
                    speed=self.rng.uniform(0.003, 0.007),
                )
                for i in range(5)
            ]
        if not self.state.landmarks:
            self.state.landmarks.append(
                Landmark(dx=340.0, kind="island", scale=1.0, seed=17)
            )

    def _next_id(self) -> int:
        uid = self.state.next_uid
        self.state.next_uid += 1
        return uid

    def save(self) -> None:
        if self.save_path is None:
            return
        st = self.state
        payload = {
            "hall_of_fame": self.hall_of_fame.to_dict(),
            "run": {
                "phase": st.phase if st.phase != "fleeing" else "sailing",
                "ship_id": st.ship_id,
                "last_run_doubloons": st.last_run_doubloons,
                "gold": round(st.gold, 2),
                "total_gold": round(st.total_gold, 2),
                "xp": st.xp,
                "level": st.level,
                "hp": round(st.hp, 2),
                "food": round(st.food, 2),
                "distance": round(st.distance, 2),
                "region_index": st.region_index,
                "unlocked_region_index": st.unlocked_region_index,
                "region_progress": round(st.region_progress, 2),
                "ships_sunk": st.ships_sunk,
                "crates_collected": st.crates_collected,
                "sunk_reason": st.sunk_reason,
                "time_of_day": round(st.time_of_day, 4),
                "kite_enabled": st.kite_enabled,
                "kite_deploy": round(st.kite_deploy, 3),
                "bounty_id": st.bounty_id,
                "bounty_progress": st.bounty_progress,
                "bounty_claimed": st.bounty_claimed,
                "autopirate": st.autopirate,
                "ammo_kind": st.ammo_kind,
                "port_hot_cargo": st.port_hot_cargo,
                "kill_streak": st.kill_streak,
                "gold_rush_timer": round(st.gold_rush_timer, 2),
                "relics": list(st.relics),
                "port_heading": st.port_heading,
                "port_timer": round(st.port_timer, 2),
                "intercept_code": st.intercept_code,
                "intercept_timer": round(st.intercept_timer, 2),
                "officers": list(st.officers),
                "crew_roster": st.crew_roster.to_dict(),
                "cargo": dict(st.cargo),
                "upgrades": st.upgrades.to_dict(),
            },
        }
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.save_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp_path.replace(self.save_path)

    def load(self) -> bool:
        if self.save_path is None or not self.save_path.exists():
            return False
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False

        if "hall_of_fame" in data:
            self.hall_of_fame = HallOfFame.from_dict(data.get("hall_of_fame", {}))
        run = data.get("run")
        if not isinstance(run, dict):
            return True

        st = self.state
        ship_id = str(run.get("ship_id", "sloop"))
        st.ship_id = ship_id if ship_id in STARTER_SHIPS else "sloop"
        st.last_run_doubloons = max(0, int(run.get("last_run_doubloons", 0)))
        st.upgrades = UpgradeState.from_dict(run.get("upgrades", {}))
        st.phase = str(run.get("phase", "sailing"))
        if st.phase not in ("sailing", "port", "sunk", "victory"):
            st.phase = "sailing"
        st.gold = max(0.0, float(run.get("gold", 30.0)))
        st.total_gold = max(st.gold, float(run.get("total_gold", st.gold)))
        st.xp = max(0, int(run.get("xp", 0)))
        st.level = max(1, int(run.get("level", 1)))
        max_hp = self.effective_max_hp()
        st.hp = min(max_hp, max(0.0, float(run.get("hp", max_hp))))
        st.food = min(st.upgrades.max_food, max(0.0, float(run.get("food", st.upgrades.max_food))))
        st.distance = max(0.0, float(run.get("distance", 0.0)))
        st.region_index = max(0, min(len(REGIONS) - 1, int(run.get("region_index", 0))))
        st.unlocked_region_index = max(
            st.region_index,
            min(len(REGIONS) - 1, int(run.get("unlocked_region_index", st.region_index))),
        )
        st.region_progress = max(0.0, float(run.get("region_progress", 0.0)))
        st.ships_sunk = max(0, int(run.get("ships_sunk", 0)))
        st.crates_collected = max(0, int(run.get("crates_collected", 0)))
        st.sunk_reason = str(run.get("sunk_reason", ""))
        st.time_of_day = float(run.get("time_of_day", 0.28)) % 1.0
        st.kite_enabled = bool(run.get("kite_enabled", True))
        default_deploy = 1.0 if st.kite_enabled and st.phase != "port" else 0.0
        st.kite_deploy = max(0.0, min(1.0, float(run.get("kite_deploy", default_deploy))))
        bid = str(run.get("bounty_id", "corsair_hunt"))
        st.bounty_id = bid if bid in BOUNTY_CONTRACTS else "corsair_hunt"
        st.bounty_progress = max(0, int(run.get("bounty_progress", 0)))
        st.bounty_claimed = bool(run.get("bounty_claimed", False))
        st.autopirate = bool(run.get("autopirate", False))
        ak = str(run.get("ammo_kind", "iron"))
        st.ammo_kind = ak if ak in ("iron", "chain", "blaze") else "iron"
        hc = str(run.get("port_hot_cargo", "treasure"))
        st.port_hot_cargo = hc if hc in ("fish", "crate", "treasure") else "treasure"
        st.kill_streak = max(0, int(run.get("kill_streak", 0)))
        st.gold_rush_timer = max(0.0, float(run.get("gold_rush_timer", 0.0)))
        raw_relics = run.get("relics", [])
        st.relics = [str(r) for r in raw_relics if str(r) in RELIC_BOONS] if isinstance(raw_relics, list) else []
        st.port_heading = bool(run.get("port_heading", False))
        st.port_timer = min(
            PORT_APPROACH_SECONDS, max(0.0, float(run.get("port_timer", 0.0)))
        )
        st.intercept_code = str(run.get("intercept_code", ""))
        st.intercept_timer = min(
            PVP_INTERCEPT_SECONDS, max(0.0, float(run.get("intercept_timer", 0.0)))
        )
        st.officers = [
            o for o in run.get("officers", []) if o in OFFICER_META
        ][: self.max_officers()]
        st.crew_roster = CrewRoster.from_dict(run.get("crew_roster"))
        raw_cargo = run.get("cargo", {})
        st.cargo = {
            "fish": max(0, int(raw_cargo.get("fish", 0))),
            "crate": max(0, int(raw_cargo.get("crate", 0))),
            "treasure": max(0, int(raw_cargo.get("treasure", 0))),
        }
        return True

    def set_steer_input(self, move_x: float, move_y: float) -> None:
        """Set manual helm input in [-1, 1] from WASD or Arrow keys."""
        self.steer_x = max(-1.0, min(1.0, float(move_x)))
        self.steer_y = max(-1.0, min(1.0, float(move_y)))

    def toggle_autopirate(self, enabled: Optional[bool] = None) -> bool:
        """Toggle Autopirate AI helm & auto-fire; flashes banner when engaged."""
        st = self.state
        new_val = (not st.autopirate) if enabled is None else bool(enabled)
        st.autopirate = new_val
        if new_val:
            st.autopirate_flash_timer = 1.9
            self.spawn_burst(st.player_dx, st.player_dy - 10.0, 14, (1.0, 0.88, 0.30), "gold")
            self.emit_sound("autopirate")
        else:
            st.autopirate_flash_timer = 0.0
            self.spawn_text(st.player_dx, st.player_dy - 36.0, "Manual Helm!", (0.72, 0.92, 1.0))
        self.save()
        return new_val

    def toggle_autopirate_pvp(self, enabled: Optional[bool] = None) -> bool:
        """Toggle whether Autopirate engages passing online captains (PvP)."""
        new_val = (not self.hall_of_fame.autopirate_pvp) if enabled is None else bool(enabled)
        self.hall_of_fame.autopirate_pvp = new_val
        self.spawn_text(
            self.state.player_dx,
            self.state.player_dy - 38.0,
            f"Autopirate PvP: {'ON' if new_val else 'OFF'}",
            (0.96, 0.82, 0.34) if new_val else (0.72, 0.84, 0.96),
        )
        self.save()
        return new_val

    def toggle_always_on_top(self, enabled: Optional[bool] = None) -> bool:
        """Toggle whether the strip window stays above other desktop windows."""
        new_val = (not self.hall_of_fame.always_on_top) if enabled is None else bool(enabled)
        self.hall_of_fame.always_on_top = new_val
        self.save()
        return new_val

    def cycle_stats_position(self) -> str:
        """Cycle the compact HUD status badge placement on screen."""
        order = ("top_center", "bottom_left", "bottom_right")
        cur = self.hall_of_fame.stats_position
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "top_center"
        self.hall_of_fame.stats_position = nxt
        self.save()
        return nxt

    def start_pvp_intercept(self, code: str) -> str:
        """Start a short sail timer to intercept a rival captain by their Fleet Code."""
        clean = code.strip().upper().replace(" ", "")
        if len(clean) < 3:
            self.spawn_text(self.state.player_dx, -48.0, "Enter Valid Code!", (1.0, 0.55, 0.35))
            return "invalid"
        if clean == self.hall_of_fame.fleet_code:
            self.spawn_text(self.state.player_dx, -48.0, "That's Yer Own Code!", (1.0, 0.72, 0.32))
            return "self_code"
        st = self.state
        if st.phase in ("sunk", "victory"):
            return "ended"
        if st.phase == "port":
            self.leave_port(False)
        st.port_heading = False
        st.port_timer = 0.0
        st.intercept_code = clean
        st.intercept_timer = PVP_INTERCEPT_SECONDS
        self.emit_sound("port_bell")
        self.spawn_text(
            st.player_dx,
            -54.0,
            f"Intercepting {clean} (0:{int(PVP_INTERCEPT_SECONDS):02d})",
            (1.0, 0.86, 0.34),
        )
        self.save()
        return "intercepting"

    @staticmethod
    def _pvp_seed_for_code(code: str) -> int:
        digest = hashlib.sha256(code.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big")

    def _build_pvp_livery(self, seed_int: int) -> ShipLivery:
        prng = random.Random(seed_int)
        n_pal = len(LIVERY_PALETTE)
        bg = prng.randrange(n_pal)
        fg = (bg + prng.randint(1, n_pal - 1)) % n_pal
        emb_col = (bg + prng.randint(2, n_pal - 1)) % n_pal
        sail_c = prng.choice([3, 0, 1, 4, 5, 11])
        trim_c = (sail_c + prng.randint(1, n_pal - 1)) % n_pal
        return ShipLivery(
            flag_shape=prng.choice(FLAG_SHAPES),
            flag_pattern=prng.choice(FLAG_PATTERNS),
            flag_bg=bg,
            flag_fg=fg,
            flag_emblem_col=emb_col,
            flag_emblem=prng.choice([e for e in FLAG_EMBLEMS if e != "none"]),
            flag_use_pixels=False,
            sail_color=sail_c,
            sail_pattern=prng.choice(SAIL_PATTERNS),
            sail_trim=trim_c,
        )

    def _spawn_pvp_rival(self, code: str, auto_encounter: bool = False) -> None:
        st = self.state
        seed_int = self._pvp_seed_for_code(code)
        prng = random.Random(seed_int)
        titles = ["Capt. Vane", "Dread Calico", "Corsair Reyes", "Morgana", "Iron Locke", "Capt. Sato"]
        rival_name = f"{prng.choice(titles)} [{code}]"
        hulls = ["sloop", "xebec", "corvette", "brig", "frigate", "dragon_turtle"]
        kind = prng.choice(hulls)
        hp_base, speed, dmg_base, volleys, gold_base, xp_base, _ = ENEMY_TEMPLATES[kind]
        region = self.current_region()
        scale = region.enemy_scale * 1.15
        spawn_x = max(self.visible_right_dx() + 90.0, 520.0)
        livery = self._build_pvp_livery(seed_int)
        st.enemies.append(
            EnemyShip(
                uid=self._next_id(),
                kind=kind,
                dx=spawn_x,
                hp=hp_base * scale,
                max_hp=hp_base * scale,
                speed=speed,
                damage=dmg_base * (1.0 + st.region_index * 0.28),
                fire_cooldown=self.rng.uniform(2.6, 3.8),
                reward_gold=int(round(gold_base * 1.45 * region.loot_mult)),
                reward_xp=int(round(xp_base * 1.35 * (1.0 + st.region_index * 0.25))),
                volley_count=volleys,
                name=rival_name,
                is_pvp=True,
                pvp_code=code,
                pvp_livery=livery,
            )
        )
        tag = f"Shared Sea Sighted: {rival_name}!" if auto_encounter else f"Caught Rival: {rival_name}!"
        self.spawn_text(max(160.0, self.visible_right_dx() - 90.0), -52.0, tag, (1.0, 0.78, 0.32))
        self.queue_dialogue("Lookout", "gunner", f"{rival_name} closing on the weather gage flying custom colors!", ttl=6.5)

    def is_ship_unlocked(self, ship_id: str) -> bool:
        return ship_id in self.hall_of_fame.unlocked_ships

    def select_ship(self, ship_id: str) -> bool:
        if ship_id not in STARTER_SHIPS or not self.is_ship_unlocked(ship_id):
            return False
        self.hall_of_fame.selected_ship = ship_id
        self.save()
        return True

    def unlock_ship(self, ship_id: str) -> bool:
        if ship_id not in STARTER_SHIPS or self.is_ship_unlocked(ship_id):
            return False
        spec = STARTER_SHIPS[ship_id]
        if self.hall_of_fame.doubloons < spec.cost:
            return False
        self.hall_of_fame.doubloons -= spec.cost
        self.hall_of_fame.unlocked_ships.append(ship_id)
        self.hall_of_fame.selected_ship = ship_id
        self.save()
        return True

    def _apply_starter_ship(self, ship_id: str) -> None:
        if ship_id not in STARTER_SHIPS or not self.is_ship_unlocked(ship_id):
            ship_id = "sloop"
        spec = STARTER_SHIPS[ship_id]
        st = self.state
        st.ship_id = ship_id
        st.level = spec.start_level
        st.gold = spec.start_gold
        st.total_gold = spec.start_gold
        st.upgrades = UpgradeState(
            sails=spec.start_sails,
            cannons=spec.start_cannons,
            crew=spec.start_crew,
            hull=spec.start_hull,
            luck=spec.start_luck,
        )
        st.hp = self.effective_max_hp()
        st.food = st.upgrades.max_food

    def toggle_kite(self, enabled: Optional[bool] = None) -> bool:
        """Toggle Pirate Kite cleanly; wind deploys or reels it smoothly over ~2 seconds."""
        st = self.state
        new_val = (not st.kite_enabled) if enabled is None else bool(enabled)
        if new_val != st.kite_enabled:
            st.kite_enabled = new_val
            self.emit_sound("curiosity" if new_val else "patch")
        return new_val

    def harbor_name(self) -> str:
        idx = max(0, min(len(HARBOR_NAMES) - 1, self.state.region_index))
        return HARBOR_NAMES[idx]

    def current_bounty(self) -> BountyContract:
        return BOUNTY_CONTRACTS.get(self.state.bounty_id, BOUNTY_CONTRACTS["corsair_hunt"])

    def select_bounty(self, bounty_id: str) -> bool:
        if bounty_id not in BOUNTY_CONTRACTS:
            return False
        st = self.state
        st.bounty_id = bounty_id
        st.bounty_progress = 0
        st.bounty_claimed = False
        self.save()
        return True

    def _record_bounty_event(self, kind: str, amount: int = 1) -> None:
        st = self.state
        if st.bounty_claimed:
            return
        contract = self.current_bounty()
        if contract.kind != kind:
            return
        st.bounty_progress = min(contract.target, st.bounty_progress + amount)
        if st.bounty_progress >= contract.target:
            st.bounty_claimed = True
            self.hall_of_fame.doubloons += contract.reward_doubloons
            self.emit_sound("level_up")
            self.spawn_text(
                st.player_dx,
                -60.0,
                f"Bounty Done! +{contract.reward_doubloons} Doubloons",
                (1.0, 0.90, 0.35),
            )
            self.queue_dialogue(
                "Quartermaster",
                "quartermaster",
                f"Contract fulfilled — '{contract.title}' pays +{contract.reward_doubloons} Doubloons into our chest!",
            )

    def queue_dialogue(
        self,
        speaker: str,
        portrait: str,
        text: str,
        choices: Tuple[Tuple[str, str], ...] = (),
        ttl: float = 8.5,
    ) -> None:
        st = self.state
        line = DialogueLine(
            speaker=speaker,
            portrait=portrait,
            text=text,
            choices=choices,
            ttl=ttl,
        )
        if len(st.dialogue_queue) < 4:
            st.dialogue_queue.append(line)
        entry = f"{speaker}: {text}"
        if not st.dialogue_log or st.dialogue_log[-1] != entry:
            st.dialogue_log.append(entry)
            if len(st.dialogue_log) > 14:
                st.dialogue_log = st.dialogue_log[-14:]

    def active_dialogue(self) -> Optional[DialogueLine]:
        return self.state.dialogue_queue[0] if self.state.dialogue_queue else None

    def advance_dialogue(self) -> bool:
        if not self.state.dialogue_queue:
            return False
        self.state.dialogue_queue.pop(0)
        return True

    def choose_dialogue(self, choice_id: str) -> bool:
        st = self.state
        if not st.dialogue_queue:
            return False
        st.dialogue_queue.pop(0)
        dx = st.player_dx
        if choice_id == "bottle_salvage":
            if self.rng.random() < 0.72:
                self.add_gold(18)
                self.add_cargo("treasure", 1)
                self.emit_sound("coin")
                self.spawn_text(dx, -32.0, "Salvaged +Treasure +18g!", (1.0, 0.88, 0.32))
                self.queue_dialogue("Quartermaster", "quartermaster", "Clean haul! Cask of spiced coin & relics stowed!")
            else:
                self._damage_player(10.0, cause=f"Booby-trapped chest in {self.current_region().name}")
                self.add_gold(12)
                self.spawn_text(dx, -32.0, "Trap! -10 HP, +12g", (1.0, 0.56, 0.32))
            return True
        if choice_id == "bottle_winds":
            st.food = min(st.upgrades.max_food, st.food + 12.0)
            st.weather = "tailwind"
            st.weather_timer = 34.0
            self.emit_sound("curiosity")
            self.spawn_text(dx, -32.0, "+12 Food & Trade Winds!", (0.60, 0.94, 1.0))
            return True
        if choice_id == "bottle_grog":
            st.food = max(0.0, st.food - 5.0)
            self.bump_combo()
            self.bump_combo()
            self.add_xp(18)
            self.emit_sound("coin")
            self.spawn_text(dx, -32.0, "Grog Shared! +2 Combo +18 XP", (1.0, 0.86, 0.32))
            return True
        if choice_id == "bottle_ration":
            st.food = min(st.upgrades.max_food, st.food + 10.0)
            self.emit_sound("patch")
            self.spawn_text(dx, -32.0, "Rations Stowed +10 Food", (0.55, 0.95, 0.68))
            return True
        if choice_id.startswith("relic_"):
            self.grant_relic(choice_id[6:])
            return True
        return True

    def enter_home_harbor(self, open_menu: bool = True) -> None:
        """Moor player safely at the region's home harbor with welcome dialogue."""
        st = self.state
        st.phase = "port"
        st.menu_open = open_menu
        st.port_heading = False
        st.port_timer = 0.0
        st.kite_deploy = 0.0
        st.enemies.clear()
        st.cannonballs.clear()
        st.loot.clear()
        ship = self.starter_ship()
        self.queue_dialogue(
            "Harbor Master",
            "harbor_master",
            f"Welcome to {self.harbor_name()}, Cap'n! Yer {ship.name} is moored — pick a Bounty or Ship and Set Sail!",
            ttl=14.0,
        )

    def restart_voyage(self, ship_id: Optional[str] = None, dock_at_harbor: bool = False) -> None:
        """Reset run state after sinking or victory while preserving meta-progression."""
        chosen = ship_id or self.hall_of_fame.selected_ship
        if chosen in STARTER_SHIPS and self.is_ship_unlocked(chosen):
            self.hall_of_fame.selected_ship = chosen
        else:
            chosen = self.hall_of_fame.selected_ship
        self.state = GameState()
        self._apply_starter_ship(chosen)
        self.ambience = AmbienceSystem(self.rng)
        self.steer_x = 0.0
        self.steer_y = 0.0
        self._init_scenery()
        spec = self.starter_ship()
        if dock_at_harbor:
            self.enter_home_harbor(open_menu=True)
        else:
            self.state.depart_slide = 1.0
            self.spawn_text(0.0, -52.0, f"Launched: {spec.name}!", (0.72, 0.94, 1.0))
            self.queue_dialogue(
                "Captain",
                "captain",
                f"Cast off the lines from {self.harbor_name()}! Steady on {self.current_region().name}!",
            )
        self.save()

    # ------------------------------------------------------------------
    # Progression, Port Timer & Upgrades
    # ------------------------------------------------------------------
    def xp_for_next_level(self) -> int:
        return int(round(90.0 * (1.42 ** (self.state.level - 1))))

    def combo_multiplier(self) -> float:
        return 1.0 + min(5, self.state.combo) * 0.15

    def weather_loot_multiplier(self) -> float:
        return 1.65 if self.state.weather == "storm" else 1.0

    def bump_combo(self) -> None:
        prev = self.state.combo
        self.state.combo = min(5, self.state.combo + 1)
        self.state.combo_timer = 9.0
        if self.state.combo >= 4 and self.state.fever_timer <= 0.0 and prev < 4:
            self.state.fever_timer = 14.0
            self.emit_sound("level_up")
            self.spawn_burst(self.state.player_dx, self.state.player_dy - 14.0, 14, (1.0, 0.86, 0.22), "gold")
            self.spawn_text(self.state.player_dx, self.state.player_dy - 48.0, "PLUNDER FEVER!", (1.0, 0.86, 0.24))

    def cycle_ammo(self) -> str:
        """Rotate active cannon shot between Heavy Iron, Chain Shot & Greek Fire."""
        order = ("iron", "chain", "blaze")
        cur = self.state.ammo_kind
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "iron"
        self.state.ammo_kind = nxt
        labels = {
            "iron": ("Ammo: Heavy Iron", (0.86, 0.90, 0.96)),
            "chain": ("Ammo: Chain Shot", (0.52, 0.90, 1.0)),
            "blaze": ("Ammo: Greek Fire", (1.0, 0.62, 0.24)),
        }
        txt, col = labels[nxt]
        self.spawn_text(self.state.player_dx, self.state.player_dy - 36.0, txt, col)
        self.save()
        return nxt

    @staticmethod
    def _is_boardable_kind(kind: str) -> bool:
        return kind not in ("kraken", "serpent", "boss_kraken", "boss_serpent")

    def can_board_enemy(self, enemy: EnemyShip) -> bool:
        if enemy.sinking or not self._is_boardable_kind(enemy.kind):
            return False
        hp_frac = enemy.hp / max(1.0, enemy.max_hp)
        thresh = 0.62 if enemy.is_prize else 0.48
        return hp_frac <= thresh and abs(enemy.dx - self.state.player_dx) <= 135.0

    def add_shake(self, strength: float, duration: float = 0.22) -> None:
        self.state.shake_strength = max(self.state.shake_strength, strength)
        self.state.shake_timer = max(self.state.shake_timer, duration)

    def add_xp(self, amount: int) -> None:
        self.state.xp += amount
        while self.state.xp >= self.xp_for_next_level():
            prev_class = ship_class_name(self.state.level)
            self.state.xp -= self.xp_for_next_level()
            self.state.level += 1
            new_class = ship_class_name(self.state.level)
            if new_class != prev_class:
                self.spawn_text(0.0, -64.0, f"Unlocked {new_class}!", (1.0, 0.92, 0.35))
            else:
                self.spawn_text(0.0, -58.0, f"Captain Lv.{self.state.level}!", (1.0, 0.9, 0.3))
            self.spawn_burst(0.0, -24.0, 14, (1.0, 0.85, 0.25), "gold")
            self.emit_sound("level_up")

            picks = self.rng.sample(list(RELIC_BOONS.keys()), k=2)
            if self.state.autopirate:
                self.grant_relic(picks[0])
            else:
                r1, r2 = picks[0], picks[1]
                self.queue_dialogue(
                    f"Captain Boon (Lv.{self.state.level})",
                    "captain",
                    "Pick a permanent voyage relic for this run!",
                    choices=(
                        (f"{RELIC_BOONS[r1][0]} ({RELIC_BOONS[r1][1]})", f"relic_{r1}"),
                        (f"{RELIC_BOONS[r2][0]} ({RELIC_BOONS[r2][1]})", f"relic_{r2}"),
                    ),
                    ttl=22.0,
                )

    def add_gold(self, amount: float) -> None:
        self.state.gold += amount
        self.state.total_gold += amount

    def add_cargo(self, kind: str, qty: int = 1) -> bool:
        if kind not in self.state.cargo:
            return False
        space = self.cargo_capacity() - self.cargo_count()
        if space <= 0:
            return False
        added = min(qty, space)
        self.state.cargo[kind] += added
        return True

    def go_to_port(self, ignore_timer: bool = False) -> str:
        """Start the 1-minute sail timer to Port (or dock immediately if forced)."""
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return "invalid"
        if ignore_timer:
            self._dock_at_port()
            return "docked"
        if st.port_heading:
            return "already_heading"

        st.port_heading = True
        st.port_timer = PORT_APPROACH_SECONDS
        self.spawn_text(0.0, -54.0, "Sailing to Port (1:00)", (0.72, 0.92, 1.0))
        self.emit_sound("port_bell")
        self.save()
        return "timer_started"

    def _dock_at_port(self) -> None:
        st = self.state
        st.port_heading = False
        st.port_timer = 0.0
        st.phase = "port"
        st.enemies.clear()
        st.cannonballs.clear()
        st.loot.clear()
        st.weather = "clear"
        earned = self.sell_cargo()
        hot_opts = ("fish", "crate", "treasure")
        cur_i = hot_opts.index(st.port_hot_cargo) if st.port_hot_cargo in hot_opts else 0
        st.port_hot_cargo = hot_opts[(cur_i + 1 + st.ships_sunk) % len(hot_opts)]
        hot_names = {"fish": "Fresh Fish", "crate": "Spices & Crates", "treasure": "Relic Treasures"}
        hot_label = hot_names.get(st.port_hot_cargo, "Treasures")
        wages = st.crew_roster.total() * 2 + len(st.officers) * 3
        paid_wages = 0
        if wages > 0 and st.gold >= wages:
            st.gold -= wages
            paid_wages = wages
        self.emit_sound("port_bell")
        wage_note = f" (-{paid_wages}g wages)" if paid_wages > 0 else ""
        if earned > 0:
            self.emit_sound("coin")
            self.spawn_text(0.0, -54.0, f"Docked! Cargo +{earned}g{wage_note}", (1.0, 0.88, 0.32))
            self.queue_dialogue(
                "Harbor Master",
                "harbor_master",
                f"Fine haul at {self.harbor_name()}, Cap'n! We weighed yer cargo for +{earned}g{wage_note}. Hot demand next run: {hot_label} (+55%)!",
            )
        else:
            self.spawn_text(0.0, -54.0, f"Docked: {self.harbor_name()}{wage_note}", (0.72, 0.92, 1.0))
            self.queue_dialogue(
                "Harbor Master",
                "harbor_master",
                f"Welcome back to {self.harbor_name()}. Next market demand: {hot_label} pay +55%!",
            )
        self.save()

    def sell_cargo(self) -> int:
        val = self.cargo_value()
        if val > 0:
            self.add_gold(val)
        for k in self.state.cargo:
            self.state.cargo[k] = 0
        return val

    def leave_port(self, advance_region: bool = False) -> bool:
        st = self.state
        if st.phase != "port":
            return False
        if advance_region and st.region_index < st.unlocked_region_index:
            st.region_index += 1
            st.region_progress = 0.0
        st.phase = "sailing"
        st.menu_open = False
        st.depart_slide = 1.0
        st.port_heading = False
        st.port_timer = 0.0
        st.enemy_spawn_timer = 32.0
        self.emit_sound("port_bell")
        self.spawn_text(
            0.0, -54.0, f"Set Sail: {self.current_region().name}", (0.70, 0.94, 1.0)
        )
        st.dialogue_queue = [d for d in st.dialogue_queue if d.speaker != "Harbor Master"]
        self.queue_dialogue(
            "Captain",
            "captain",
            f"All hands! Raise the foresail — clearing {self.harbor_name()} for {self.current_region().name}!",
            ttl=7.0,
        )
        self.save()
        return True

    def select_region(self, index: int) -> bool:
        """Choose any unlocked sea region while docked at Port."""
        st = self.state
        if st.phase != "port":
            return False
        if index < 0 or index > st.unlocked_region_index:
            return False
        st.region_index = index
        st.region_progress = 0.0
        self.save()
        return True

    def buy_food(self, qty: float = 20.0, cost: int = 10) -> bool:
        st = self.state
        if st.phase != "port" or st.gold < cost or st.food >= st.upgrades.max_food:
            return False
        st.gold -= cost
        st.food = min(st.upgrades.max_food, st.food + qty)
        self.spawn_text(0.0, -50.0, f"+{int(qty)} Food", (0.55, 0.95, 0.65))
        self.emit_sound("patch")
        return True

    def buy_repair(self, amount: float = 40.0, cost: int = 14) -> bool:
        st = self.state
        max_hp = self.effective_max_hp()
        if st.phase != "port" or st.gold < cost or st.hp >= max_hp:
            return False
        st.gold -= cost
        st.hp = min(max_hp, st.hp + amount)
        self.spawn_text(0.0, -50.0, f"+{int(amount)} Hull", (0.55, 0.95, 0.65))
        self.emit_sound("patch")
        return True

    def buy_upgrade(self, key: str) -> bool:
        st = self.state
        if st.phase != "port" or key not in UPGRADE_META:
            return False
        cur = st.upgrades.level_of(key)
        cap = self.max_upgrade_level()
        if cur >= cap:
            self.spawn_text(0.0, -52.0, f"Class Cap Lv.{cap}! Rank Up!", (1.0, 0.72, 0.30))
            return False
        cost = st.upgrades.cost_of(key)
        if st.gold < cost:
            return False
        st.gold -= cost
        prev_max_hp = self.effective_max_hp()
        prev_max_food = st.upgrades.max_food
        setattr(st.upgrades, key, cur + 1)
        if key == "hull":
            st.hp = min(self.effective_max_hp(), st.hp + (self.effective_max_hp() - prev_max_hp))
            st.food += st.upgrades.max_food - prev_max_food
        label = str(UPGRADE_META[key]["label"])
        lvl = st.upgrades.level_of(key)
        self.spawn_text(0.0, -52.0, f"{label} Lv.{lvl}!", (0.55, 0.95, 0.65))
        self.spawn_burst(0.0, -20.0, 10, (0.5, 0.95, 0.7), "gold")
        self.emit_sound("upgrade")
        self.save()
        return True

    def hire_deckhand(self, role: str) -> bool:
        st = self.state
        if st.phase != "port" or role not in DECKHAND_META:
            return False
        if st.crew_roster.total() >= self.max_deckhands():
            self.spawn_text(0.0, -50.0, "Berths Full! Upgrade Hull!", (1.0, 0.62, 0.32))
            return False
        cost = self.deckhand_hire_cost(role)
        if st.gold < cost:
            return False
        st.gold -= cost
        setattr(st.crew_roster, role, st.crew_roster.count_of(role) + 1)
        label = str(DECKHAND_META[role]["label"])
        self.spawn_text(0.0, -52.0, f"+1 {label}", (0.95, 0.86, 0.35))
        self.emit_sound("upgrade")
        self.save()
        return True

    def dismiss_deckhand(self, role: str) -> bool:
        st = self.state
        if st.phase != "port" or role not in DECKHAND_META:
            return False
        cur = st.crew_roster.count_of(role)
        if cur <= 0:
            return False
        setattr(st.crew_roster, role, cur - 1)
        self.save()
        return True

    def hire_officer(self, key: str) -> bool:
        st = self.state
        if st.phase != "port" or key not in OFFICER_META or key in st.officers:
            return False
        cost = int(OFFICER_META[key]["cost"])
        if st.gold < cost:
            return False
        if len(st.officers) >= self.max_officers():
            return False
        st.gold -= cost
        st.officers.append(key)
        label = str(OFFICER_META[key]["label"])
        self.spawn_text(0.0, -52.0, f"Hired {label}!", (0.95, 0.86, 0.35))
        lines = {
            "cook": "Galley stove's lit, Cap'n! Crew rations'll stretch miles longer.",
            "gunner": "Powder's dry and fuses cut short — give me a broadside target!",
            "quartermaster": "Every crate tallied to the penny. Watch the profits roll in.",
            "powder_monkey": "Kegs fused and Barrage racks primed, Cap'n!",
        }
        self.queue_dialogue(label, key if key in ("cook", "gunner", "quartermaster") else "captain", lines.get(key, "Ready for orders!"))
        self.emit_sound("upgrade")
        self.save()
        return True

    def dismiss_officer(self, key: str) -> bool:
        if self.state.phase != "port" or key not in self.state.officers:
            return False
        self.state.officers.remove(key)
        self.save()
        return True

    def trigger_patch(self) -> str:
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return "invalid"
        if st.patch_cooldown > 0.0:
            return "cooldown"
        food_cost = 6.0
        if st.food < food_cost:
            self.spawn_text(0.0, -48.0, "Need 6 Food!", (1.0, 0.55, 0.35))
            return "no_food"
        max_hp = self.effective_max_hp()
        if st.hp >= max_hp:
            return "full_hp"
        st.food -= food_cost
        heal = 26.0 if self.has_officer("cook") else 18.0
        st.hp = min(max_hp, st.hp + heal)
        st.patch_cooldown = 5.0
        self.spawn_text(0.0, -48.0, f"Patched +{int(heal)} HP", (0.55, 0.95, 0.65))
        self.spawn_burst(0.0, -14.0, 8, (0.55, 0.95, 0.70), "gold")
        self.emit_sound("patch")
        return "patched"

    def trigger_flee(self) -> str:
        st = self.state
        if st.phase != "combat":
            return "not_in_combat"
        st.phase = "fleeing"
        st.flee_timer = 2.8
        for e in st.enemies:
            e.telegraph_timer = 0.0
        for kind in ("fish", "crate", "treasure"):
            if st.cargo.get(kind, 0) > 0:
                st.cargo[kind] -= 1
                break
        self.spawn_text(0.0, -54.0, "Hard to Port! Fleeing!", (0.72, 0.92, 1.0))
        self.spawn_burst(-26.0, -4.0, 10, (0.85, 0.95, 1.0), "foam")
        return "fleeing"

    # ------------------------------------------------------------------
    # Simulation Tick
    # ------------------------------------------------------------------
    def step(self, dt: float) -> None:
        dt = max(0.0, min(0.1, dt))
        st = self.state
        if st.paused or dt == 0.0:
            return

        st.ocean_time += dt
        self._update_clouds(dt)
        self._update_particles_and_texts(dt)

        # Smooth Kite deployment & reel-in (~2.2s out, ~1.8s back in)
        target_k = 1.0 if (st.kite_enabled and st.phase != "port" and not st.menu_open) else 0.0
        if st.kite_deploy < target_k:
            st.kite_deploy = min(target_k, st.kite_deploy + dt * 0.45)
        elif st.kite_deploy > target_k:
            st.kite_deploy = max(target_k, st.kite_deploy - dt * 0.55)

        if st.depart_slide > 0.0:
            st.depart_slide = max(0.0, st.depart_slide - dt * 0.28)

        if st.dialogue_queue and not st.menu_open:
            cur_d = st.dialogue_queue[0]
            cur_d.ttl -= dt
            if cur_d.ttl <= 0.0:
                st.dialogue_queue.pop(0)

        if st.shake_timer > 0.0:
            st.shake_timer = max(0.0, st.shake_timer - dt)
            if st.shake_timer <= 0.0:
                st.shake_strength = 0.0

        if st.phase == "sunk":
            st.sink_progress = min(1.0, st.sink_progress + dt * 0.35)
            return
        if st.phase in ("port", "victory") or st.menu_open:
            return

        # Slow, atmospheric day-night progression (~12 min full cycle)
        st.time_of_day = (st.time_of_day + dt * 0.0014) % 1.0

        for attr in (
            "boost_timer",
            "muzzle_flash",
            "manual_fire_timer",
            "barrage_cooldown",
            "patch_cooldown",
            "autopirate_flash_timer",
            "fever_timer",
            "gold_rush_timer",
            "board_cooldown",
            "board_line_timer",
        ):
            val = getattr(st, attr)
            if val > 0.0:
                setattr(st, attr, max(0.0, val - dt))
        if st.player_recoil > 0.0:
            st.player_recoil = max(0.0, st.player_recoil - dt * 2.8)
        if st.player_hit_flash > 0.0:
            st.player_hit_flash = max(0.0, st.player_hit_flash - dt * 4.5)
        if st.lightning_flash > 0.0:
            st.lightning_flash = max(0.0, st.lightning_flash - dt * 2.6)
        if st.combo_timer > 0.0:
            st.combo_timer = max(0.0, st.combo_timer - dt)
            if st.combo_timer <= 0.0:
                st.combo = 0

        # Active Go-to-Port timer counts down while sailing
        if st.port_heading:
            st.port_timer = max(0.0, st.port_timer - dt)
            if st.port_timer <= 0.0 and st.phase == "sailing":
                self._dock_at_port()
                return

        # Active PvP Raid Code Intercept sail timer
        if st.intercept_timer > 0.0 and st.intercept_code:
            st.intercept_timer = max(0.0, st.intercept_timer - dt)
            if st.intercept_timer <= 0.0 and st.phase == "sailing":
                code = st.intercept_code
                st.intercept_code = ""
                self._spawn_pvp_rival(code, auto_encounter=False)

        self._update_weather(dt)

        speed_mult = 1.0
        if st.phase == "combat":
            speed_mult = 0.22
        elif st.phase == "fleeing":
            speed_mult = 2.15
        else:
            if st.intercept_timer > 0.0:
                speed_mult *= 1.35
            if st.boost_timer > 0.0:
                speed_mult *= 1.38
            if st.weather == "tailwind":
                speed_mult *= 1.32
            elif st.weather == "storm":
                speed_mult *= 0.85

        cruise_speed = self.effective_speed() * speed_mult
        st.distance += cruise_speed * dt
        if st.phase == "sailing":
            st.region_progress = min(
                self.current_region().length, st.region_progress + cruise_speed * dt
            )

        self._update_player_helm(dt)

        self._update_food_and_hull(dt)
        if st.phase == "sunk":
            return

        # Relaxed passive fishing (spacious cadence so hold fills naturally)
        st.passive_fish_timer += dt
        fish_interval = max(16.0, 26.0 - (st.upgrades.crew - 1) * 2.0)
        if st.passive_fish_timer >= fish_interval:
            st.passive_fish_timer -= fish_interval
            self.ambience.on_fish_caught()
            if st.food < st.upgrades.max_food * 0.45:
                st.food = min(st.upgrades.max_food, st.food + 4.5)
                self.spawn_text(st.player_dx - 10.0, st.player_dy - 26.0, "+4 Food (Fish)", (0.65, 0.95, 0.78))
            else:
                self.add_cargo("fish", 1)

        storm = st.weather == "storm"
        if self.rng.random() < (0.45 if st.phase != "combat" else 0.18):
            st.particles.append(
                Particle(
                    dx=st.player_dx - 20.0 + self.rng.uniform(-3.0, 3.0),
                    dy=wave_height(st.distance + st.player_dx - 20.0, st.ocean_time, storm)
                    + st.player_dy
                    + 2.0,
                    vx=-cruise_speed * 0.55 - self.rng.uniform(5.0, 14.0),
                    vy=self.rng.uniform(-4.0, 2.0),
                    life=0.80,
                    max_life=0.80,
                    size=self.rng.uniform(2.0, 4.0),
                    color=(0.88, 0.95, 1.0),
                    kind="foam",
                )
            )

        self._update_landmarks(dt, cruise_speed)
        self._update_loot(dt, cruise_speed)
        self.ambience.step(
            dt=dt,
            cruise_speed=cruise_speed,
            phase=st.phase,
            weather=st.weather,
            tod=st.time_of_day,
            region_index=st.region_index,
            right_dx=self.visible_right_dx(),
            left_dx=self.visible_left_dx(),
        )

        if st.phase == "fleeing":
            self._update_fleeing(dt, cruise_speed)
        else:
            self._update_enemies(dt, cruise_speed)

        self._update_cannonballs(dt, cruise_speed)

    def _update_player_helm(self, dt: float) -> None:
        """Move player ship via WASD/Arrows or Autopirate AI and scoop curiosities."""
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return

        vx_speed = 46.0 + self.effective_speed() * 0.85
        vy_speed = 13.5
        desired_vx = 0.0
        desired_vy = 0.0
        if st.autopirate:
            # Upgraded Autopirate AI: predictive ballistic dodge, broadside spacing & loot scoop
            target_x, target_y = 0.0, 0.0
            incoming = [
                b
                for b in st.cannonballs
                if not b.from_player
                and b.alive
                and abs(b.dx - st.player_dx) < 185.0
                and ((st.player_dx - b.dx) * b.vx > -12.0)
            ]
            active_enemies = [e for e in st.enemies if not e.sinking]
            if incoming:
                nearest_b = min(incoming, key=lambda b: abs(b.dx - st.player_dx))
                t_hit = abs(st.player_dx - nearest_b.dx) / max(32.0, abs(nearest_b.vx))
                pred_y = (
                    nearest_b.dy
                    + nearest_b.vy * t_hit
                    + 0.5 * nearest_b.gravity * t_hit * t_hit
                )
                target_y = -6.0 if pred_y >= -2.5 else 4.3
                target_x = max(-90.0, st.player_dx - 38.0)
            else:
                loot_targets = [
                    l
                    for l in st.loot
                    if not l.collected
                    and l.kind != "keg"
                    and -50.0 <= l.dx <= 165.0
                ]
                if loot_targets:
                    near = min(loot_targets, key=lambda l: abs(l.dx - st.player_dx))
                    target_x = max(-100.0, min(145.0, near.dx))
                    target_y = 0.0
                elif active_enemies:
                    nearest_e = min(active_enemies, key=lambda e: abs(e.dx - st.player_dx))
                    # Hold comfortable broadside range instead of nose-bumping
                    target_x = max(-95.0, min(85.0, nearest_e.dx - 118.0))
                    target_y = 1.8 * math.sin(st.ocean_time * 1.1)

            dx_diff = target_x - st.player_dx
            dy_diff = target_y - st.player_dy
            if abs(dx_diff) > 3.5:
                desired_vx = math.copysign(vx_speed * 0.44, dx_diff)
            if abs(dy_diff) > 0.5:
                desired_vy = math.copysign(vy_speed * 0.62, dy_diff)
        else:
            desired_vx = self.steer_x * vx_speed
            desired_vy = self.steer_y * vy_speed

        damp = min(1.0, dt * 8.5)
        st.ship_vel_x += (desired_vx - st.ship_vel_x) * damp
        st.ship_vel_y += (desired_vy - st.ship_vel_y) * damp
        st.player_dx += st.ship_vel_x * dt
        st.player_dy += st.ship_vel_y * dt

        target_heel = (st.ship_vel_x / max(42.0, vx_speed)) * 0.048 - st.ship_vel_y * 0.0028
        st.ship_heel += (target_heel - st.ship_heel) * min(1.0, dt * 7.0)

        min_dx = self.visible_left_dx() + 24.0
        max_dx = max(min_dx + 50.0, self.visible_right_dx() - 28.0)
        if st.player_dx <= min_dx or st.player_dx >= max_dx:
            st.ship_vel_x = 0.0
        if st.player_dy <= -6.0 or st.player_dy >= 4.5:
            st.ship_vel_y = 0.0
        st.player_dx = max(min_dx, min(max_dx, st.player_dx))
        st.player_dy = max(-6.0, min(4.5, st.player_dy))

        # Faint hull-damage deck smoke when battered below 40% HP
        max_hp = self.effective_max_hp()
        if st.hp < max_hp * 0.40 and self.rng.random() < dt * 3.5:
            st.particles.append(
                Particle(
                    dx=st.player_dx + self.rng.uniform(-12.0, 10.0),
                    dy=st.player_dy - 12.0,
                    vx=-12.0 + self.rng.uniform(-4.0, 4.0),
                    vy=-16.0 - self.rng.uniform(0.0, 8.0),
                    life=0.85,
                    max_life=0.85,
                    size=self.rng.uniform(2.8, 5.0),
                    color=(0.24, 0.24, 0.27),
                    kind="smoke",
                )
            )

        # Direct ship pickup of pearl glints & crabs when sailing over them!
        for c in self.ambience.state.creatures:
            if c.clicked:
                continue
            if c.kind == "pearl_glint" and abs(c.dx - st.player_dx) <= 22.0 and abs(st.player_dy - 2.0) <= 7.0:
                self._collect_pearl_glint(c)
            elif c.kind == "crab_plank" and abs(c.dx - st.player_dx) <= 20.0 and abs(st.player_dy) <= 6.5:
                self._collect_crab_plank(c)

    def _collect_pearl_glint(self, c) -> None:
        c.clicked = True
        self.ambience.state.harpoons.append(HarpoonCast(c.dx, c.depth))
        self.bump_combo()
        if self.rng.random() < 0.50 and self.add_cargo("treasure", 1):
            self.spawn_text(c.dx, -18.0, "Harpoon +Treasure!", (1.0, 0.90, 0.35))
        else:
            self.state.food = min(self.state.upgrades.max_food, self.state.food + 16.0)
            self.spawn_text(c.dx, -18.0, "Giant Tuna +16 Food!", (0.55, 0.95, 0.78))
        self.spawn_burst(c.dx, 0.0, 10, (0.75, 0.95, 1.0), "splash")
        self.emit_sound("curiosity")

    def _collect_crab_plank(self, c) -> None:
        c.clicked = True
        self.add_gold(2)
        self.spawn_text(c.dx, -18.0, "Snip! +2g", (1.0, 0.58, 0.32))
        self.emit_sound("coin")

    def _update_food_and_hull(self, dt: float) -> None:
        st = self.state
        max_hp = self.effective_max_hp()
        if st.godmode:
            st.hp = max_hp
            st.food = st.upgrades.max_food
            return
        # Gentle food drain scaled by crew complement
        drain = 0.14 * self.starter_ship().food_drain_mult * (1.0 + st.crew_roster.total() * 0.10)
        if self.has_officer("cook"):
            drain *= 0.65
        if st.weather == "storm":
            drain *= 1.25

        max_hp = self.effective_max_hp()
        if st.food > 0.0:
            st.food = max(0.0, st.food - drain * dt)
            carp = st.crew_roster.carpenters * 0.35
            if st.phase == "sailing" and st.hp < max_hp and st.food > 8.0:
                heal_rate = (0.85 if self.has_officer("cook") else 0.55) + carp
                st.hp = min(max_hp, st.hp + heal_rate * dt)
                st.food = max(0.0, st.food - 0.08 * dt)
            elif st.phase == "combat" and carp > 0.0 and st.hp < max_hp and st.food > 4.0:
                st.hp = min(max_hp, st.hp + carp * 0.65 * dt)
        else:
            wear = 1.35 if st.weather == "storm" else 0.85
            self._damage_player(wear * dt, cause=f"Starved at sea in {self.current_region().name}")

    def _update_weather(self, dt: float) -> None:
        st = self.state
        if st.weather == "storm" and self.rng.random() < 0.008:
            st.lightning_flash = 0.85
            self.add_shake(2.0, 0.14)

        st.weather_timer -= dt
        if st.weather_timer <= 0.0:
            storm_weight = 0.30 if st.region_index >= 2 else 0.16
            next_weather = self.rng.choices(
                ["clear", "tailwind", "storm"],
                weights=[0.56, 0.24, storm_weight],
            )[0]
            if next_weather != st.weather:
                prev_w = st.weather
                st.weather = next_weather
                self.ambience.on_weather_changed(prev_w, next_weather)
                if next_weather == "tailwind":
                    self.spawn_text(0.0, -56.0, "Trade Winds! +Speed", (0.60, 0.94, 1.0))
                elif next_weather == "storm":
                    self.spawn_text(0.0, -56.0, "Storm Squall! 1.65x Loot", (0.78, 0.86, 1.0))
            st.weather_timer = self.rng.uniform(45.0, 75.0)

    def _update_clouds(self, dt: float) -> None:
        wind = 1.45 if self.state.weather != "clear" else 1.0
        for cloud in self.state.clouds:
            cloud.x_frac -= cloud.speed * wind * dt
            if cloud.x_frac < -0.18:
                cloud.x_frac = 1.18
                cloud.y_frac = self.rng.uniform(0.10, 0.42)

    def _update_landmarks(self, dt: float, cruise_speed: float) -> None:
        st = self.state
        for lm in st.landmarks:
            lm.dx -= cruise_speed * 0.48 * dt

        left_bound = self.visible_left_dx() - 240.0
        st.landmarks = [lm for lm in st.landmarks if lm.dx > left_bound]

        st.landmark_spawn_timer -= dt
        if st.landmark_spawn_timer <= 0.0:
            st.landmark_spawn_timer = self.rng.uniform(36.0, 58.0)
            spawn_x = max(self.visible_right_dx() + 140.0, 520.0)
            rightmost_dx = max((lm.dx for lm in st.landmarks), default=-9999.0)
            if len(st.landmarks) >= 3 or (spawn_x - rightmost_dx) < 560.0:
                return
            candidates = [
                ("island", 0.20),
                ("palm_cove", 0.14),
                ("atoll", 0.12),
                ("lighthouse", 0.08),
                ("volcano", 0.10),
                ("shipwreck", 0.11),
                ("fortress", 0.09),
                ("mermaid_rock", 0.08),
                ("waterfall", 0.09),
                ("arch", 0.09),
            ]
            if st.region_index >= 3:
                candidates.append(("monoliths", 0.16))
            active_kinds = {lm.kind for lm in st.landmarks}
            filtered = [(k, w) for k, w in candidates if k not in active_kinds]
            if not filtered:
                filtered = [("island", 0.5), ("palm_cove", 0.25), ("atoll", 0.25)]
            pool = [k for k, _ in filtered]
            weights = [w for _, w in filtered]
            kind = self.rng.choices(pool, weights=weights)[0]
            st.landmarks.append(
                Landmark(
                    dx=spawn_x,
                    kind=kind,
                    scale=self.rng.uniform(0.88, 1.22),
                    seed=self.rng.randint(1, 9999),
                )
            )

    def _update_loot(self, dt: float, cruise_speed: float) -> None:
        st = self.state
        magnet = st.upgrades.salvage_radius
        for item in st.loot:
            item.dx -= cruise_speed * dt
            item.bob_phase += dt * 1.8
            if (
                not item.collected
                and item.kind != "keg"
                and abs(item.dx - st.player_dx) <= magnet
                and abs(st.player_dy) <= 10.5
            ):
                self._collect_loot(item, click_bonus=False)

        left_bound = self.visible_left_dx() - 120.0
        st.loot = [l for l in st.loot if not l.collected and l.dx > left_bound]

        st.loot_spawn_timer -= dt * (1.8 if st.gold_rush_timer > 0.0 else 1.0)
        if st.loot_spawn_timer <= 0.0:
            in_combat = st.phase == "combat"
            st.loot_spawn_timer = (
                self.rng.uniform(18.0, 28.0)
                if in_combat
                else self.rng.uniform(28.0, 44.0)
            )
            if len(st.loot) >= (4 if st.gold_rush_timer > 0.0 else (3 if in_combat else 2)):
                return
            keg_chance = 0.42 if (in_combat and self.has_officer("powder_monkey")) else (0.28 if in_combat else 0.0)
            if in_combat and self.rng.random() < keg_chance:
                kind = "keg"
            else:
                kind = self.rng.choices(
                    ["crate", "barrel", "bottle", "chest", "doubloon"],
                    weights=[0.33, 0.30, 0.16, 0.13, 0.08],
                )[0]
            region = self.current_region()
            base_gold = {"crate": 9, "barrel": 12, "bottle": 12, "chest": 26, "keg": 15, "doubloon": 18}[kind]
            gold = int(round(base_gold * region.loot_mult * st.upgrades.loot_multiplier))
            spawn_x = max(self.visible_right_dx() + 60.0, 420.0)
            st.loot.append(
                FloatingLoot(
                    uid=self._next_id(),
                    kind=kind,
                    dx=spawn_x,
                    gold=gold,
                    bob_phase=self.rng.uniform(0.0, math.tau),
                )
            )

    def _collect_loot(self, item: FloatingLoot, click_bonus: bool) -> None:
        item.collected = True
        if item.kind == "keg":
            self._detonate_keg(item)
            return

        self.state.crates_collected += 1
        if click_bonus:
            self.bump_combo()

        if item.kind == "barrel":
            food_gain = 14.0 if click_bonus else 10.0
            self.state.food = min(self.state.upgrades.max_food, self.state.food + food_gain)
            self.add_xp(5)
            self.spawn_text(item.dx, -24.0, f"+{int(food_gain)} Food!", (0.55, 0.95, 0.72))
            self.spawn_burst(item.dx, -4.0, 8, (0.55, 0.95, 0.72), "gold")
            self.emit_sound("patch")
            return

        if item.kind == "doubloon":
            self.hall_of_fame.doubloons += 1
            self.add_xp(12)
            self.spawn_text(item.dx, -26.0, "DOUBLOON +1d!", (0.45, 0.96, 0.92))
            self.spawn_burst(item.dx, -6.0, 12, (1.0, 0.88, 0.28), "gold")
            self.emit_sound("coin")
            self.save()
            return

        if item.kind == "bottle":
            self._trigger_bottle_event(item.dx, item.gold, click_bonus)
            self.emit_sound("curiosity")
            return

        cargo_kind = "treasure" if item.kind == "chest" else "crate"
        stored = self.add_cargo(cargo_kind, 1)
        self.add_xp(10 if cargo_kind == "treasure" else 5)
        rush_mult = 1.5 if self.state.gold_rush_timer > 0.0 else 1.0
        if stored:
            label = "+Treasure!" if cargo_kind == "treasure" else "+Crate"
            if click_bonus:
                bonus_g = int(round(item.gold * 0.5 * self.combo_multiplier() * rush_mult))
                self.add_gold(bonus_g)
                label = f"{label} +{bonus_g}g"
            self.spawn_text(item.dx, -24.0, label, (1.0, 0.86, 0.28))
        else:
            quick_g = max(3, int(round(item.gold * 0.55 * rush_mult)))
            self.add_gold(quick_g)
            self.spawn_text(item.dx, -24.0, f"Hold Full +{quick_g}g", (0.95, 0.78, 0.45))
        self.spawn_burst(item.dx, -4.0, 9, (1.0, 0.84, 0.25), "gold")
        self.emit_sound("coin")
        self._record_bounty_event("loot", 1)

    def _trigger_bottle_event(self, dx: float, gold: int, click_bonus: bool) -> None:
        roll = self.rng.random()
        if roll < 0.45:
            self.queue_dialogue(
                "Message in a Bottle",
                "mystery",
                "A salt-stained chart points to a half-sunk merchant hulk nearby. Risk the reef?",
                choices=(("Salvage Hulk", "bottle_salvage"), ("Ride Fair Winds", "bottle_winds")),
                ttl=18.0,
            )
        elif roll < 0.80:
            self.queue_dialogue(
                "Quartermaster",
                "quartermaster",
                "Fished a sealed cask of spiced rum out of the swell! Share with the crew or ration it?",
                choices=(("Share Grog", "bottle_grog"), ("Stow Rations", "bottle_ration")),
                ttl=18.0,
            )
        else:
            bonus = int(round(gold * (1.4 if click_bonus else 1.0)))
            self.add_gold(bonus)
            self.add_xp(16)
            self.spawn_text(dx, -26.0, f"Lore +{bonus}g", (0.85, 0.75, 1.0))
        self.spawn_burst(dx, -6.0, 10, (0.5, 0.95, 0.85), "gold")

    def _detonate_keg(self, item: FloatingLoot) -> None:
        self.bump_combo()
        self.add_shake(6.0, 0.30)
        self.emit_sound("keg")
        self.spawn_burst(item.dx, -10.0, 22, (1.0, 0.55, 0.18), "spark")
        self.spawn_burst(item.dx, -4.0, 10, (0.78, 0.92, 1.0), "splash")

        aoe_dmg = self.effective_damage() * 2.6
        hit_any = False
        for enemy in self.state.enemies:
            if not enemy.sinking and abs(enemy.dx - item.dx) <= 170.0:
                enemy.telegraph_timer = 0.0
                enemy.burn_timer = max(enemy.burn_timer, 4.0)
                self._damage_enemy(enemy, aoe_dmg, crit=True, ammo_kind="blaze")
                hit_any = True

        if hit_any:
            self.state.barrage_cooldown = max(0.0, self.state.barrage_cooldown - 3.0)
            self.spawn_text(item.dx, -32.0, "KABOOM! Ignited!", (1.0, 0.60, 0.20))
        else:
            self.add_gold(item.gold)
            self.spawn_text(item.dx, -26.0, f"Salvaged +{item.gold}g", (1.0, 0.82, 0.30))

    def _update_fleeing(self, dt: float, cruise_speed: float) -> None:
        st = self.state
        st.flee_timer -= dt
        for enemy in st.enemies:
            enemy.dx -= cruise_speed * 0.80 * dt
        if st.flee_timer <= 0.0:
            st.enemies.clear()
            st.phase = "sailing"
            st.enemy_spawn_timer = 32.0

    def _update_enemies(self, dt: float, cruise_speed: float) -> None:
        st = self.state
        active_enemies = [e for e in st.enemies if not e.sinking]

        if st.auto_fire_timer > 0.0:
            st.auto_fire_timer = max(0.0, st.auto_fire_timer - dt)

        if st.autopirate:
            max_hp = self.effective_max_hp()
            if st.hp <= max_hp * 0.48 and st.patch_cooldown <= 0.0 and st.food >= 8.0:
                self.trigger_patch()

        if active_enemies and st.autopirate:
            target = min(active_enemies, key=lambda e: abs(e.dx - st.player_dx))
            if self.can_board_enemy(target) and st.board_cooldown <= 0.0 and target.hp <= target.max_hp * 0.36:
                self.trigger_board(target)
                active_enemies = [e for e in st.enemies if not e.sinking]
            if active_enemies and st.auto_fire_timer <= 0.0:
                target = min(active_enemies, key=lambda e: abs(e.dx - st.player_dx))
                rel_dx = target.dx - st.player_dx
                if -60.0 <= rel_dx <= 255.0:
                    if (
                        st.barrage_cooldown <= 0.0
                        and (target.is_boss or target.is_prize or target.hp >= 42.0 or len(active_enemies) >= 2)
                    ):
                        self.trigger_barrage()
                    else:
                        self._fire_player_volley(target)
                    st.auto_fire_timer = self.effective_reload()

        engage_dx = min(self.visible_right_dx() - 25.0, max(160.0, st.player_dx + 220.0))
        any_engaged = False

        for enemy in st.enemies:
            if enemy.muzzle_flash > 0.0:
                enemy.muzzle_flash = max(0.0, enemy.muzzle_flash - dt)
            if enemy.recoil > 0.0:
                enemy.recoil = max(0.0, enemy.recoil - dt * 2.8)
            if enemy.hit_flash > 0.0:
                enemy.hit_flash = max(0.0, enemy.hit_flash - dt * 4.5)
            if enemy.slow_timer > 0.0:
                enemy.slow_timer = max(0.0, enemy.slow_timer - dt)
            if enemy.burn_timer > 0.0 and not enemy.sinking:
                enemy.burn_timer = max(0.0, enemy.burn_timer - dt)
                enemy.burn_accum += dt
                if self.rng.random() < dt * 7.5:
                    st.particles.append(
                        Particle(
                            dx=enemy.dx + self.rng.uniform(-14.0, 14.0),
                            dy=-14.0,
                            vx=-10.0,
                            vy=-24.0 - self.rng.uniform(0.0, 12.0),
                            life=0.48,
                            max_life=0.48,
                            size=self.rng.uniform(2.8, 5.2),
                            color=(1.0, self.rng.uniform(0.35, 0.72), 0.14),
                            kind="spark",
                        )
                    )
                if enemy.burn_accum >= 0.85:
                    enemy.burn_accum -= 0.85
                    burn_dmg = max(3.5, self.effective_damage() * 0.24)
                    self._damage_enemy(enemy, burn_dmg, crit=False, from_burn=True)

            if enemy.sinking:
                enemy.sink_progress += dt * 0.55
                enemy.dx -= cruise_speed * 0.55 * dt
                continue

            spd_scale = 0.45 if enemy.slow_timer > 0.0 else 1.0
            if enemy.is_prize:
                # Gold Prize Galleons run ahead toward the right horizon unless Chain-shot / boarded
                run_spd = (16.0 if enemy.dx < st.player_dx + 190.0 else 9.0) * spd_scale
                enemy.dx += run_spd * dt
                if enemy.dx > self.visible_right_dx() + 185.0:
                    enemy.dx = self.visible_left_dx() - 220.0
                    self.spawn_text(st.player_dx, -46.0, "Treasure Prize Escaped!", (0.95, 0.62, 0.35))
                    continue
            else:
                # Pull in from off-screen right, then pace ahead of player ship
                target_dx = min(self.visible_right_dx() - 55.0, max(95.0, st.player_dx + 95.0))
                diff = enemy.dx - target_dx
                if abs(diff) > 6.0:
                    if enemy.dx > engage_dx:
                        approach = max(22.0, cruise_speed * 0.52 + enemy.speed * 0.42)
                    else:
                        approach = max(11.0, enemy.speed * 0.32)
                    step_x = math.copysign(min(abs(diff), approach * spd_scale * dt), diff)
                    enemy.dx -= step_x
                else:
                    enemy.dx += math.sin(st.ocean_time * 0.45 + enemy.uid) * 2.5 * dt

            if enemy.dx <= engage_dx:
                any_engaged = True

            if abs(enemy.dx - st.player_dx) <= 220.0:
                if enemy.telegraph_timer > 0.0:
                    enemy.telegraph_timer -= dt * (0.72 if enemy.slow_timer > 0.0 else 1.0)
                    if enemy.telegraph_timer <= 0.0:
                        self._fire_enemy_shot(enemy)
                        enemy.fire_cooldown = self.rng.uniform(4.8, 6.8) * (1.28 if enemy.slow_timer > 0.0 else 1.0)
                else:
                    enemy.fire_cooldown -= dt * (0.75 if enemy.slow_timer > 0.0 else 1.0)
                    if enemy.fire_cooldown <= 0.0:
                        dur = 2.6 if self.has_officer("gunner") else 2.1
                        enemy.telegraph_duration = dur
                        enemy.telegraph_timer = dur

        if any_engaged:
            st.phase = "combat"

        left_bound = self.visible_left_dx() - 140.0
        st.enemies = [
            e for e in st.enemies if e.sink_progress < 1.0 and e.dx > left_bound
        ]

        if not active_enemies:
            if st.phase == "combat":
                st.phase = "sailing"
            if st.region_progress >= self.current_region().length:
                self._spawn_boss()
                return

            st.enemy_spawn_timer -= dt
            if st.enemy_spawn_timer <= 0.0:
                st.enemy_spawn_timer = self.rng.uniform(38.0, 60.0)
                self._spawn_enemy()

    def _spawn_enemy(self) -> None:
        st = self.state
        if self.hall_of_fame.autopirate_pvp and st.intercept_timer <= 0.0 and self.rng.random() < 0.18:
            tag = self.rng.choice(["BLD", "KRK", "SUN", "GUL", "COR", "TRD"])
            num = self.rng.randint(100, 999)
            code = f"{tag}-{num}"
            if code != self.hall_of_fame.fleet_code:
                self._spawn_pvp_rival(code, auto_encounter=True)
                return
        region = self.current_region()
        if st.intercept_timer <= 0.0 and self.rng.random() < 0.16:
            # Rare Gold-Laden Prize Galleon sailing ahead for jackpot Boarding or Chain interception!
            base_gold, xp_base = 85, 55
            scale = region.enemy_scale
            prize_hp = 72.0 * scale
            spawn_x = min(self.visible_right_dx() - 40.0, max(125.0, st.player_dx + 145.0))
            st.enemies.append(
                EnemyShip(
                    uid=self._next_id(),
                    kind="galleon",
                    dx=spawn_x,
                    hp=prize_hp,
                    max_hp=prize_hp,
                    speed=28.0,
                    damage=7.0 * (1.0 + st.region_index * 0.22),
                    fire_cooldown=self.rng.uniform(4.2, 5.8),
                    reward_gold=int(round(base_gold * region.loot_mult * st.upgrades.loot_multiplier)),
                    reward_xp=int(round(xp_base * (1.0 + st.region_index * 0.25))),
                    volley_count=1,
                    is_prize=True,
                    name="Royal Treasure Prize",
                )
            )
            self.emit_sound("port_bell")
            self.spawn_text(spawn_x, -52.0, "TREASURE PRIZE SIGHTED!", (1.0, 0.88, 0.26))
            return
        if st.region_index == 0:
            pool = ["gunboat", "sloop", "xebec", "corvette", "brig", "serpent"]
            weights = [0.22, 0.26, 0.16, 0.18, 0.10, 0.08]
        elif st.region_index == 1:
            pool = ["sloop", "xebec", "corvette", "junk", "brig", "frigate", "serpent"]
            weights = [0.14, 0.16, 0.20, 0.16, 0.14, 0.10, 0.10]
        elif st.region_index == 2:
            pool = ["xebec", "junk", "brig", "frigate", "dragon_turtle", "submersible", "galleon", "serpent", "kraken"]
            weights = [0.10, 0.14, 0.14, 0.14, 0.14, 0.10, 0.08, 0.08, 0.08]
        else:
            pool = ["junk", "brig", "frigate", "dragon_turtle", "submersible", "dutchman", "galleon", "serpent", "kraken"]
            weights = [0.10, 0.10, 0.14, 0.14, 0.12, 0.12, 0.12, 0.08, 0.08]
        kind = self.rng.choices(pool, weights=weights)[0]

        hp_base, speed, dmg_base, volleys, gold_base, xp_base, label = ENEMY_TEMPLATES[kind]
        scale = region.enemy_scale
        spawn_x = max(self.visible_right_dx() + 120.0, 560.0)
        st.enemies.append(
            EnemyShip(
                uid=self._next_id(),
                kind=kind,
                dx=spawn_x,
                hp=hp_base * scale,
                max_hp=hp_base * scale,
                speed=speed,
                damage=dmg_base * (1.0 + st.region_index * 0.28),
                fire_cooldown=self.rng.uniform(3.0, 4.4),
                reward_gold=int(round(gold_base * region.loot_mult * st.upgrades.loot_multiplier)),
                reward_xp=int(round(xp_base * (1.0 + st.region_index * 0.25))),
                volley_count=volleys,
                name=label,
            )
        )
        self.spawn_text(
            max(160.0, self.visible_right_dx() - 80.0),
            -48.0,
            f"Sails Sighted: {label}!",
            (1.0, 0.78, 0.40),
        )
        exotic_lines = {
            "dragon_turtle": "Lookout: 'Armored Dragon Turtle off the bow — watch that dragonfire prow!'",
            "submersible": "Lookout: 'Brass Nautilus rising from the deep! Iron hull dead ahead!'",
            "dutchman": "Lookout: 'Barnacle Dread-Ship emerging from the mist — man the guns!'",
            "junk": "Lookout: 'Jade War Junk bearing down under crimson battens!'",
        }
        if kind in exotic_lines:
            self.queue_dialogue("Master Gunner", "gunner", exotic_lines[kind], ttl=7.0)

    def _spawn_boss(self) -> None:
        st = self.state
        region = self.current_region()
        scale = region.enemy_scale
        boss_specs = {
            "boss_crimson": (340.0, 34.0, 19.0, 2, 140, 95),
            "boss_ironclad": (420.0, 30.0, 21.0, 2, 165, 110),
            "boss_serpent": (460.0, 36.0, 17.0, 3, 195, 130),
            "boss_ghost": (500.0, 32.0, 19.0, 3, 220, 150),
            "boss_kraken": (580.0, 28.0, 22.0, 3, 260, 185),
        }
        hp_base, speed, dmg_base, volleys, gold_base, xp_base = boss_specs.get(
            region.boss_kind, (360.0, 32.0, 20.0, 2, 150, 100)
        )
        spawn_x = max(self.visible_right_dx() + 130.0, 580.0)
        st.enemies.append(
            EnemyShip(
                uid=self._next_id(),
                kind=region.boss_kind,
                dx=spawn_x,
                hp=hp_base * scale,
                max_hp=hp_base * scale,
                speed=speed,
                damage=dmg_base * (1.0 + st.region_index * 0.28),
                fire_cooldown=3.4,
                reward_gold=int(round(gold_base * region.loot_mult * st.upgrades.loot_multiplier)),
                reward_xp=int(round(xp_base * (1.0 + st.region_index * 0.3))),
                volley_count=volleys,
                is_boss=True,
                name=region.boss_name,
            )
        )
        self.add_shake(3.8, 0.25)
        self.emit_sound("boss")
        self.spawn_text(
            max(160.0, self.visible_right_dx() - 95.0),
            -54.0,
            f"BOSS APPROACHING: {region.boss_name}!",
            (1.0, 0.42, 0.35),
        )
        boss_taunts = {
            "boss_crimson": "Drop yer colors or join the coral below, little sloop!",
            "boss_ironclad": "No wooden broadside pierces Ironclad plate — brace for impact!",
            "boss_serpent": "The Storm Serpent coils beneath your keel...",
            "boss_ghost": "Dead men pay their toll in the Cursed Foglands!",
            "boss_kraken": "All ships belong to the Abyss!",
        }
        self.queue_dialogue(
            region.boss_name,
            "boss",
            boss_taunts.get(region.boss_kind, "Prepare to be boarded!"),
            ttl=8.0,
        )

    def _fire_player_volley(
        self,
        target: Optional[EnemyShip],
        manual: bool = False,
        extra_shots: int = 0,
    ) -> None:
        st = self.state
        st.muzzle_flash = 0.24
        st.player_recoil = 1.0
        self.add_shake(2.2 + extra_shots * 0.8, 0.16)

        volleys = st.upgrades.volley_count + extra_shots
        base_dmg = self.effective_damage(manual=manual)
        ox = st.player_dx + 10.0
        oy = st.player_dy - 6.0
        target_dx = target.dx if target else (ox + 125.0)
        dist = target_dx - ox
        if abs(dist) < 25.0:
            dist = 45.0 if dist >= 0 else -45.0
        gravity = 76.0
        flight_t = max(0.68, min(1.52, abs(dist) / 112.0))

        for i in range(volleys):
            spread = (i - (volleys - 1) / 2.0) * 14.0
            is_crit = self.rng.random() < self.effective_crit_chance()
            dmg = base_dmg * (1.85 if is_crit else 1.0)
            vx = (dist + math.copysign(spread, dist)) / flight_t
            target_y = -14.0 if target is not None else 2.0
            vy = ((target_y - oy) - 0.5 * gravity * flight_t * flight_t) / flight_t
            st.cannonballs.append(
                Cannonball(
                    dx=ox,
                    dy=oy,
                    vx=vx,
                    vy=vy,
                    from_player=True,
                    damage=dmg,
                    gravity=gravity,
                    crit=is_crit,
                    ammo_kind=st.ammo_kind,
                )
            )
        self.spawn_burst(ox + 2.0, oy - 2.0, 12 + extra_shots * 2, (0.92, 0.90, 0.86), "smoke")
        if extra_shots > 0:
            self.emit_sound("barrage")
        else:
            self.emit_sound("cannon_far" if abs(dist) >= 135.0 else "cannon")

    def _fire_enemy_shot(self, enemy: EnemyShip) -> None:
        st = self.state
        enemy.muzzle_flash = 0.24
        enemy.recoil = 1.0
        dist = st.player_dx - (enemy.dx - 8.0)
        if abs(dist) < 25.0:
            dist = -45.0 if dist <= 0 else 45.0
        gravity = 76.0
        flight_t = max(0.74, min(1.62, abs(dist) / 108.0))
        volleys = max(1, enemy.volley_count)
        aim_y = st.player_dy
        for i in range(volleys):
            spread = (i - (volleys - 1) / 2.0) * 14.0
            vx = (dist + spread) / flight_t
            vy = ((aim_y - (-16.0)) - 0.5 * gravity * flight_t * flight_t) / flight_t
            st.cannonballs.append(
                Cannonball(
                    dx=enemy.dx - 8.0,
                    dy=-16.0,
                    vx=vx,
                    vy=vy,
                    from_player=False,
                    damage=enemy.damage,
                    gravity=gravity,
                    target_dy=aim_y,
                )
            )
        self.spawn_burst(enemy.dx - 10.0, -16.0, 10 + volleys * 2, (0.85, 0.84, 0.82), "smoke")
        self.emit_sound("cannon_far" if abs(dist) >= 135.0 else "cannon")

    def _update_cannonballs(self, dt: float, cruise_speed: float) -> None:
        st = self.state
        for ball in st.cannonballs:
            if not ball.alive:
                continue
            ball.trail.append((ball.dx, ball.dy))
            if len(ball.trail) > 8:
                del ball.trail[0]
            ball.dx += ball.vx * dt
            ball.dy += ball.vy * dt
            ball.vy += ball.gravity * dt

            if self.rng.random() < (0.72 if ball.crit else 0.45):
                st.particles.append(
                    Particle(
                        dx=ball.dx,
                        dy=ball.dy,
                        vx=-cruise_speed * 0.22,
                        vy=-6.0,
                        life=0.45,
                        max_life=0.45,
                        size=3.4 if ball.crit else 2.6,
                        color=(1.0, 0.72, 0.28) if ball.crit else (0.82, 0.84, 0.88),
                        kind="smoke",
                    )
                )

            if ball.from_player:
                for enemy in st.enemies:
                    if enemy.sinking:
                        continue
                    if abs(ball.dx - enemy.dx) <= 28.0 and -34.0 <= ball.dy <= 6.0:
                        ball.alive = False
                        self._damage_enemy(
                            enemy,
                            ball.damage,
                            crit=ball.crit,
                            ammo_kind=ball.ammo_kind,
                        )
                        break
            else:
                if (
                    abs(ball.dx - st.player_dx) <= 15.0
                    and (st.player_dy - 14.0) <= ball.dy <= (st.player_dy + 6.0)
                    and abs(st.player_dy - ball.target_dy) <= 4.5
                ):
                    ball.alive = False
                    self._damage_player(
                        ball.damage,
                        cause=f"Sunk by {self._active_enemy_label()} in {self.current_region().name}",
                    )

            if ball.alive and ball.dy >= max(4.0, ball.target_dy + 4.0):
                ball.alive = False
                if not ball.from_player and abs(ball.dx - st.player_dx) <= 34.0:
                    close_g = max(6, int(round(10 * self.current_region().loot_mult)))
                    self.add_gold(close_g)
                    self.bump_combo()
                    self.spawn_burst(st.player_dx, st.player_dy - 14.0, 6, (0.55, 0.96, 0.78), "gold")
                    self.spawn_text(st.player_dx, st.player_dy - 36.0, f"CLOSE CALL! +{close_g}g", (0.55, 0.96, 0.78))
                self.spawn_burst(ball.dx, ball.target_dy, 9, (0.82, 0.94, 1.0), "splash")
                for gi in range(5):
                    g_life = self.rng.uniform(0.32, 0.56)
                    st.particles.append(
                        Particle(
                            dx=ball.dx + (gi - 2) * 2.2,
                            dy=ball.target_dy,
                            vx=(gi - 2) * 5.0 + self.rng.uniform(-4.0, 4.0),
                            vy=-self.rng.uniform(34.0, 62.0),
                            life=g_life,
                            max_life=g_life,
                            size=self.rng.uniform(2.6, 4.4),
                            color=(0.88, 0.96, 1.0),
                            kind="geyser",
                        )
                    )
                self.emit_sound("splash")

        st.cannonballs = [b for b in st.cannonballs if b.alive]

    def _active_enemy_label(self) -> str:
        for e in self.state.enemies:
            if not e.sinking:
                return e.name or e.kind.title()
        return "pirate cannonfire"

    def _damage_enemy(
        self,
        enemy: EnemyShip,
        dmg: float,
        crit: bool = False,
        ammo_kind: str = "iron",
        from_burn: bool = False,
    ) -> None:
        final_dmg = dmg
        if ammo_kind == "chain":
            was_slowed = enemy.slow_timer > 0.0
            enemy.slow_timer = 5.5
            final_dmg *= 1.25 if (enemy.is_prize or enemy.is_pvp or enemy.kind == "xebec") else 0.88
            if not was_slowed:
                self.spawn_text(enemy.dx, -50.0, "CHAINED!", (0.52, 0.90, 1.0))
        elif ammo_kind == "blaze":
            was_burning = enemy.burn_timer > 0.0
            enemy.burn_timer = 5.2
            if not was_burning:
                self.spawn_text(enemy.dx, -50.0, "ABLAZE!", (1.0, 0.58, 0.20))

        enemy.hp -= final_dmg
        if not from_burn:
            enemy.recoil = max(enemy.recoil, 0.65)
        enemy.hit_flash = 1.0
        self.spawn_burst(
            enemy.dx,
            -22.0,
            13 if crit else (6 if from_burn else 8),
            (1.0, 0.82, 0.28) if crit else ((1.0, 0.45, 0.14) if from_burn else (1.0, 0.55, 0.2)),
            "spark",
        )
        if not from_burn:
            self.spawn_debris(enemy.dx, -16.0, 12 if crit else 7)
        if enemy.hp > 0.0:
            if not from_burn:
                self.emit_sound("crit" if crit else "hit")
            if crit:
                self.add_shake(3.4, 0.18)
                self.spawn_text(enemy.dx, -42.0, f"CRIT -{int(round(final_dmg))}!", (1.0, 0.78, 0.22))
            else:
                col = (1.0, 0.58, 0.24) if from_burn else (1.0, 0.88, 0.72)
                self.spawn_text(enemy.dx, -38.0, f"-{int(round(final_dmg))}", col)

        if enemy.hp <= 0.0 and not enemy.sinking:
            self._finalize_enemy_defeat(enemy, boarded=False)

    def _finalize_enemy_defeat(self, enemy: EnemyShip, boarded: bool = False) -> None:
        enemy.hp = 0.0
        enemy.sinking = True
        enemy.telegraph_timer = 0.0
        st = self.state
        st.ships_sunk += 1
        st.kill_streak += 1
        self.hall_of_fame.best_streak = max(self.hall_of_fame.best_streak, st.kill_streak)
        fever_mult = 1.35 if st.fever_timer > 0.0 else 1.0
        board_mult = 1.40 if boarded else 1.0
        rush_mult = 1.50 if st.gold_rush_timer > 0.0 else 1.0
        relic_gold_mult = 1.25 ** self.relic_count("sea_wolves")
        bounty = int(round(enemy.reward_gold * self.weather_loot_multiplier() * fever_mult * board_mult * rush_mult * relic_gold_mult))
        self.add_gold(bounty)
        self.add_xp(int(round(enemy.reward_xp * (1.25 if boarded else 1.0))))
        self.bump_combo()
        if st.kill_streak == 3:
            self.add_gold(15)
            self.spawn_text(st.player_dx, st.player_dy - 54.0, "STREAK x3: SEA TERROR! +15g", (1.0, 0.86, 0.30))
        elif st.kill_streak == 5:
            st.gold_rush_timer = 18.0
            self.emit_sound("level_up")
            self.spawn_text(st.player_dx, st.player_dy - 58.0, "STREAK x5: GOLDEN TIDE! 2x LOOT!", (1.0, 0.90, 0.25))
        elif st.kill_streak > 0 and st.kill_streak % 8 == 0:
            self.hall_of_fame.doubloons += 2
            st.fever_timer = max(st.fever_timer, 16.0)
            self.emit_sound("level_up")
            self.spawn_text(st.player_dx, st.player_dy - 62.0, "PIRATE KING STREAK! +2d + FEVER!", (1.0, 0.92, 0.35))
        lifesteal = self.starter_ship().hull_on_kill
        if lifesteal > 0.0:
            max_hp = self.effective_max_hp()
            st.hp = min(max_hp, st.hp + lifesteal)
            self.spawn_text(st.player_dx, st.player_dy - 36.0, f"+{int(lifesteal)} Hull", (0.45, 0.96, 0.78))
        self.add_shake(5.5 if boarded else 5.2, 0.28)
        self.emit_sound("coin" if boarded else "sink")
        verb = (
            "BOARDED!"
            if boarded
            else ("Slain!" if enemy.kind in ("kraken", "serpent", "boss_kraken", "boss_serpent") else "Sunk!")
        )
        self.spawn_text(enemy.dx, -46.0, f"{verb} +{bounty}g", (1.0, 0.88, 0.26))
        self.spawn_burst(enemy.dx, -18.0, 18, (1.0, 0.65, 0.2), "spark")
        self.spawn_burst(enemy.dx, -16.0, 12 if (boarded or st.fever_timer > 0.0 or enemy.is_prize) else 6, (1.0, 0.88, 0.24), "gold")
        self.spawn_debris(enemy.dx, -14.0, 14 if boarded else 18)
        self.ambience.on_enemy_sunk(enemy.dx)
        if enemy.is_boss or enemy.is_prize or boarded or self.rng.random() < 0.55:
            st.loot.append(
                FloatingLoot(
                    uid=self._next_id(),
                    kind="chest" if (enemy.is_boss or enemy.is_prize or boarded) else "crate",
                    dx=enemy.dx,
                    gold=max(14, bounty // 2),
                )
            )
        if enemy.is_boss:
            self._on_boss_defeated()
        else:
            st.phase = "sailing"
            if enemy.is_pvp:
                self.hall_of_fame.doubloons += 3
                self.spawn_text(enemy.dx, -62.0, "PvP Victory! +3 Doubloons", (1.0, 0.90, 0.35))
            elif enemy.is_prize:
                self.hall_of_fame.doubloons += 2
                self.spawn_text(enemy.dx, -62.0, "Prize Jackpot! +2 Doubloons", (1.0, 0.90, 0.35))
            elif st.ships_sunk % 4 == 0:
                self.hall_of_fame.doubloons += 1
                self.spawn_text(enemy.dx, -62.0, "Plunder Bounty! +1 Doubloon", (1.0, 0.88, 0.35))
        self._record_bounty_event("sink", 1)

    def _on_boss_defeated(self) -> None:
        st = self.state
        self.hall_of_fame.doubloons += 6
        self._record_bounty_event("boss", 1)
        if st.region_index >= len(REGIONS) - 1:
            st.phase = "victory"
            self._record_hall_of_fame(victory=True)
            self.emit_sound("level_up")
            self.spawn_text(0.0, -60.0, "SEAS CONQUERED!", (1.0, 0.92, 0.35))
            self.save()
        else:
            # Keep sailing in the current sea (loops smoothly), while unlocking the next sea for Port
            st.phase = "sailing"
            st.region_progress = 0.0
            if st.unlocked_region_index < st.region_index + 1:
                st.unlocked_region_index = st.region_index + 1
                next_name = REGIONS[st.unlocked_region_index].name
                self.spawn_text(0.0, -62.0, f"Unlocked {next_name} at Port! +6 Doubloons", (1.0, 0.90, 0.35))
            else:
                self.spawn_text(0.0, -60.0, "Boss Cleared! +6 Doubloons", (0.78, 0.95, 0.72))
            self.save()

    def _damage_player(self, dmg: float, cause: str) -> None:
        st = self.state
        if st.phase in ("sunk", "victory", "port") or st.godmode:
            return
        mitigated = dmg * (1.0 - self.effective_armor())
        st.hp = max(0.0, st.hp - mitigated)
        st.player_recoil = max(st.player_recoil, 0.75)
        st.player_hit_flash = 1.0
        self.add_shake(3.8, 0.22)
        self.spawn_burst(st.player_dx, st.player_dy - 10.0, 9, (1.0, 0.45, 0.2), "spark")
        self.spawn_debris(st.player_dx, st.player_dy - 8.0, 10)
        self.emit_sound("player_hit")
        if st.hp <= 0.0:
            st.hp = 0.0
            st.phase = "sunk"
            st.port_heading = False
            st.sunk_reason = cause
            st.sink_progress = 0.0
            self.add_shake(6.0, 0.35)
            self.emit_sound("sunk")
            self.spawn_text(0.0, -52.0, "SHIP SUNK!", (1.0, 0.32, 0.28))
            self._record_hall_of_fame(victory=False)
            self.save()

    def _record_hall_of_fame(self, victory: bool) -> None:
        hof = self.hall_of_fame
        st = self.state
        hof.voyages += 1
        if victory:
            hof.victories += 1
        hof.best_region = max(hof.best_region, st.region_index + 1)
        hof.best_gold = max(hof.best_gold, int(round(st.total_gold)))
        hof.best_sunk = max(hof.best_sunk, st.ships_sunk)
        hof.best_streak = max(hof.best_streak, st.kill_streak)
        earned = max(
            4,
            st.ships_sunk * 2
            + st.crates_collected // 2
            + st.region_index * 5
            + (15 if victory else 0),
        )
        hof.doubloons += earned
        st.last_run_doubloons = earned

    def _update_particles_and_texts(self, dt: float) -> None:
        st = self.state
        for p in st.particles:
            p.dx += p.vx * dt
            p.dy += p.vy * dt
            if p.kind == "splash":
                p.vy += 150.0 * dt
            elif p.kind == "geyser":
                p.vy += 95.0 * dt
                p.vx *= max(0.0, 1.0 - 1.2 * dt)
            elif p.kind == "debris":
                p.vy += 135.0 * dt
                p.vx *= max(0.0, 1.0 - 0.55 * dt)
            p.life -= dt
        st.particles = [p for p in st.particles if p.life > 0.0]

        for txt in st.texts:
            txt.dy += txt.vy * dt
            txt.life -= dt
        st.texts = [t for t in st.texts if t.life > 0.0]

    def spawn_debris(
        self,
        dx: float,
        dy: float,
        count: int,
        tint: Tuple[float, float, float] = (0.56, 0.34, 0.16),
    ) -> None:
        """Spawn flying wooden hull splinters, charred planks, and iron shards on impact."""
        for i in range(count):
            ang = self.rng.uniform(-math.pi * 0.92, -0.08)
            spd = self.rng.uniform(28.0, 92.0)
            is_iron = (i % 4 == 0)
            col = (0.28, 0.30, 0.34) if is_iron else (
                max(0.08, min(1.0, tint[0] + self.rng.uniform(-0.10, 0.10))),
                max(0.06, min(1.0, tint[1] + self.rng.uniform(-0.08, 0.08))),
                max(0.04, min(1.0, tint[2] + self.rng.uniform(-0.05, 0.05))),
            )
            life = self.rng.uniform(0.55, 1.25)
            self.state.particles.append(
                Particle(
                    dx=dx + self.rng.uniform(-6.0, 6.0),
                    dy=dy + self.rng.uniform(-4.0, 3.0),
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd - 14.0,
                    life=life,
                    max_life=life,
                    size=self.rng.uniform(3.2, 6.4),
                    color=col,
                    kind="debris",
                )
            )

    def spawn_burst(
        self,
        dx: float,
        dy: float,
        count: int,
        color: Tuple[float, float, float],
        kind: str,
    ) -> None:
        for _ in range(count):
            ang = self.rng.uniform(0.0, math.tau)
            spd = self.rng.uniform(16.0, 68.0)
            vy = math.sin(ang) * spd - (30.0 if kind == "splash" else 10.0)
            life = self.rng.uniform(0.40, 0.90)
            self.state.particles.append(
                Particle(
                    dx=dx,
                    dy=dy,
                    vx=math.cos(ang) * spd,
                    vy=vy,
                    life=life,
                    max_life=life,
                    size=self.rng.uniform(2.2, 5.2),
                    color=color,
                    kind=kind,
                )
            )

    def spawn_text(
        self, dx: float, dy: float, text: str, color: Tuple[float, float, float]
    ) -> None:
        adj_y = dy
        for existing in self.state.texts:
            if abs(existing.dx - dx) < 75.0 and abs(existing.dy - adj_y) < 12.0:
                adj_y = min(adj_y, existing.dy - 13.0)
        self.state.texts.append(
            FloatingText(
                dx=dx,
                dy=adj_y,
                vy=-20.0,
                text=text,
                color=color,
                life=1.5,
                max_life=1.5,
            )
        )

    # ------------------------------------------------------------------
    # Player Click / Keyboard Actions
    # ------------------------------------------------------------------
    def handle_click(self, screen_x: float, screen_y: float) -> str:
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return "none"

        dx, dy = self.screen_to_world(screen_x, screen_y)

        for item in st.loot:
            if not item.collected and abs(dx - item.dx) <= 32.0 and abs(dy) <= 36.0:
                self._collect_loot(item, click_bonus=True)
                return "loot"

        # Clickable ambient sea curiosities (#53 pearl_glint, #56 crab_plank)
        for c in self.ambience.state.creatures:
            if c.clicked:
                continue
            if c.kind == "pearl_glint" and abs(dx - c.dx) <= 28.0 and abs(dy - c.depth) <= 28.0:
                self._collect_pearl_glint(c)
                return "curiosity"
            if c.kind == "crab_plank" and abs(dx - c.dx) <= 26.0 and abs(dy) <= 26.0:
                self._collect_crab_plank(c)
                return "curiosity"

        active = [e for e in st.enemies if not e.sinking]
        for enemy in active:
            if abs(dx - enemy.dx) <= 48.0 and -60.0 <= dy <= 25.0:
                if self.can_board_enemy(enemy) and st.board_cooldown <= 0.0:
                    return self.trigger_board(enemy)
                return self.trigger_manual_broadside(enemy)

        if abs(dx - st.player_dx) <= 32.0 and (st.player_dy - 48.0) <= dy <= (st.player_dy + 18.0):
            st.boost_timer = 3.2
            self.bump_combo()
            self.spawn_text(st.player_dx, st.player_dy - 40.0, "Full Sail!", (0.65, 0.92, 1.0))
            self.spawn_burst(st.player_dx - 16.0, st.player_dy - 4.0, 8, (0.85, 0.95, 1.0), "foam")
            return "boost"

        if dx > st.player_dx + 32.0 and active:
            nearest = min(active, key=lambda e: abs(e.dx - dx))
            return self.trigger_manual_broadside(nearest)

        return "none"

    def trigger_manual_broadside(self, target: Optional[EnemyShip] = None) -> str:
        st = self.state
        if st.phase in ("sunk", "victory", "port", "fleeing"):
            return "invalid"
        if st.manual_fire_timer > 0.0:
            return "cooldown"
        if target is None:
            active = [e for e in st.enemies if not e.sinking]
            target = min(active, key=lambda e: abs(e.dx - st.player_dx)) if active else None
        self._fire_player_volley(target, manual=True)
        st.manual_fire_timer = max(0.70, self.effective_reload() * 0.25)
        if target is not None:
            self.bump_combo()
        return "fire"

    def trigger_barrage(self) -> str:
        st = self.state
        if st.phase in ("sunk", "victory", "port", "fleeing"):
            return "invalid"
        if st.barrage_cooldown > 0.0:
            return "cooldown"
        active = [e for e in st.enemies if not e.sinking]
        target = min(active, key=lambda e: abs(e.dx - st.player_dx)) if active else None
        self._fire_player_volley(target, manual=True, extra_shots=3)
        st.barrage_cooldown = self.barrage_cooldown_max()
        self.add_shake(5.0, 0.25)
        self.bump_combo()
        self.spawn_text(st.player_dx, st.player_dy - 42.0, "BARRAGE!", (1.0, 0.72, 0.25))
        return "barrage"

    def trigger_board(self, target: Optional[EnemyShip] = None) -> str:
        """Launch grappling hooks onto a weakened nearby ship to capture extra cargo & gold."""
        st = self.state
        if st.phase in ("sunk", "victory", "port", "fleeing"):
            return "invalid"
        if st.board_cooldown > 0.0:
            return "cooldown"
        if target is None:
            cand = [e for e in st.enemies if self.can_board_enemy(e)]
            if not cand:
                return "no_target"
            target = min(cand, key=lambda e: abs(e.dx - st.player_dx))
        elif not self.can_board_enemy(target):
            return "out_of_range"

        st.board_cooldown = 4.5
        st.board_line_timer = 0.75
        st.board_target_dx = target.dx
        st.barrage_cooldown = max(0.0, st.barrage_cooldown * 0.45)
        st.food = min(st.upgrades.max_food, st.food + 14.0)
        self.add_cargo("treasure", 1)
        self.add_cargo("crate", 1)
        self.ambience.spawn_crew_cheer("BOARD 'EM!")
        self._finalize_enemy_defeat(target, boarded=True)
        return "boarded"

    # ------------------------------------------------------------------
    # Cheat / Sandbox Testing Helpers
    # ------------------------------------------------------------------
    def cheat_add_gold(self, amount: int = 250) -> None:
        self.add_gold(float(amount))
        self.spawn_text(self.state.player_dx, self.state.player_dy - 42.0, f"+{amount}g (Cheat)", (1.0, 0.88, 0.30))
        self.save()

    def cheat_add_doubloons(self, amount: int = 25) -> None:
        self.hall_of_fame.doubloons += amount
        self.spawn_text(self.state.player_dx, self.state.player_dy - 42.0, f"+{amount} Doubloons!", (1.0, 0.86, 0.38))
        self.save()

    def cheat_refill(self) -> None:
        st = self.state
        st.hp = self.effective_max_hp()
        st.food = st.upgrades.max_food
        self.spawn_text(st.player_dx, st.player_dy - 42.0, "Full Hull & Food!", (0.55, 0.96, 0.68))
        self.save()

    def cheat_level_up(self, levels: int = 1) -> None:
        st = self.state
        for _ in range(max(1, levels)):
            st.level += 1
        self.spawn_text(st.player_dx, st.player_dy - 48.0, f"{ship_class_name(st.level)} Lv.{st.level}!", (1.0, 0.92, 0.35))
        self.spawn_burst(st.player_dx, st.player_dy - 20.0, 12, (1.0, 0.86, 0.28), "gold")
        self.save()

    def cheat_upgrade_all(self, step: int = 1, max_out: bool = False) -> None:
        st = self.state
        prev_max_hp = self.effective_max_hp()
        if max_out:
            st.level = max(st.level, 10)
        for key in UPGRADE_META:
            cur = st.upgrades.level_of(key)
            nxt = MAX_UPGRADE_LEVEL if max_out else min(MAX_UPGRADE_LEVEL, cur + step)
            setattr(st.upgrades, key, nxt)
        st.hp = min(self.effective_max_hp(), st.hp + max(0.0, self.effective_max_hp() - prev_max_hp))
        st.food = st.upgrades.max_food
        tag = f"Max Dreadnought (Lv.{MAX_UPGRADE_LEVEL})!" if max_out else f"All Upgrades +{step}!"
        self.spawn_text(st.player_dx, st.player_dy - 48.0, tag, (0.55, 0.96, 0.72))
        self.spawn_burst(st.player_dx, st.player_dy - 18.0, 14, (0.55, 0.96, 0.72), "gold")
        self.save()

    def cheat_cycle_weather(self) -> str:
        order = ["clear", "tailwind", "storm"]
        prev = self.state.weather
        nxt = order[(order.index(prev) + 1) % len(order)] if prev in order else "clear"
        self.state.weather = nxt
        self.state.weather_timer = 60.0
        self.ambience.on_weather_changed(prev, nxt)
        self.spawn_text(self.state.player_dx, -54.0, f"Weather: {nxt.title()}", (0.72, 0.92, 1.0))
        return nxt

    def cheat_advance_time(self, frac: float = 0.25) -> None:
        self.state.time_of_day = (self.state.time_of_day + frac) % 1.0
        tod = self.state.time_of_day
        label = "Day" if 0.25 <= tod <= 0.68 else ("Dusk/Dawn" if 0.16 <= tod <= 0.82 else "Night")
        self.spawn_text(self.state.player_dx, -54.0, f"Sky: {label}", (0.88, 0.92, 1.0))

    def cheat_spawn_enemy(self, kind: str = "sloop") -> None:
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return
        region = self.current_region()
        hp_base, speed, dmg_base, volleys, gold_base, xp_base, label = ENEMY_TEMPLATES.get(
            kind, ENEMY_TEMPLATES["sloop"]
        )
        scale = region.enemy_scale
        spawn_x = min(self.visible_right_dx() - 60.0, max(180.0, st.player_dx + 180.0))
        st.enemies.append(
            EnemyShip(
                uid=self._next_id(),
                kind=kind,
                dx=spawn_x,
                hp=hp_base * scale,
                max_hp=hp_base * scale,
                speed=speed,
                damage=dmg_base * (1.0 + st.region_index * 0.28),
                fire_cooldown=3.2,
                reward_gold=int(round(gold_base * region.loot_mult * st.upgrades.loot_multiplier)),
                reward_xp=int(round(xp_base * (1.0 + st.region_index * 0.25))),
                volley_count=volleys,
                name=label,
            )
        )
        st.phase = "combat"

    def cheat_spawn_boss(self) -> None:
        st = self.state
        if st.phase in ("sunk", "victory", "port"):
            return
        st.region_progress = self.current_region().length
        if not any(e.is_boss and not e.sinking for e in st.enemies):
            self._spawn_boss()

    def cheat_spawn_loot(self, kind: str = "chest") -> None:
        st = self.state
        spawn_x = min(self.visible_right_dx() - 40.0, st.player_dx + 140.0)
        st.loot.append(
            FloatingLoot(
                uid=self._next_id(),
                kind=kind,
                dx=spawn_x,
                gold=35 if kind == "chest" else 15,
                bob_phase=0.0,
            )
        )

    def cheat_clear_enemies(self) -> None:
        for e in list(self.state.enemies):
            if not e.sinking:
                self._damage_enemy(e, e.hp + 9999.0, crit=True)

    def cheat_unlock_all_seas(self) -> None:
        self.state.unlocked_region_index = len(REGIONS) - 1
        self.spawn_text(self.state.player_dx, -54.0, "All 5 Seas Unlocked!", (1.0, 0.90, 0.35))
        self.save()

    def cheat_warp_region(self, index: int) -> None:
        if 0 <= index < len(REGIONS):
            self.state.region_index = index
            self.state.unlocked_region_index = max(self.state.unlocked_region_index, index)
            self.state.region_progress = 0.0
            self.spawn_text(self.state.player_dx, -54.0, f"Warped: {REGIONS[index].name}", (0.72, 0.92, 1.0))
            self.save()

    def cheat_toggle_godmode(self) -> bool:
        self.state.godmode = not self.state.godmode
        if self.state.godmode:
            self.state.hp = self.effective_max_hp()
            self.state.food = self.state.upgrades.max_food
        msg = "Godmode ON" if self.state.godmode else "Godmode OFF"
        self.spawn_text(self.state.player_dx, self.state.player_dy - 42.0, msg, (1.0, 0.88, 0.35))
        return self.state.godmode
