"""Data models, sea regions, crew officers, and progression formulas."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class SeaRegion:
    """Configuration for a charted sea region and its boss."""

    name: str
    length: float
    water_rgb: Tuple[float, float, float]
    sky_tint: Tuple[float, float, float]
    enemy_scale: float
    loot_mult: float
    boss_kind: str
    boss_name: str


REGIONS: List[SeaRegion] = [
    SeaRegion(
        name="Emerald Shallows",
        length=18000.0,
        water_rgb=(0.05, 0.25, 0.32),
        sky_tint=(0.0, 0.0, 0.0),
        enemy_scale=1.0,
        loot_mult=1.0,
        boss_kind="boss_crimson",
        boss_name="The Crimson Queen",
    ),
    SeaRegion(
        name="Merchant Strait",
        length=34000.0,
        water_rgb=(0.05, 0.21, 0.38),
        sky_tint=(0.02, 0.02, 0.05),
        enemy_scale=1.65,
        loot_mult=1.45,
        boss_kind="boss_ironclad",
        boss_name="Ironclad Leviathan",
    ),
    SeaRegion(
        name="Stormbreaker Reef",
        length=58000.0,
        water_rgb=(0.06, 0.18, 0.28),
        sky_tint=(-0.05, -0.02, 0.04),
        enemy_scale=2.55,
        loot_mult=2.05,
        boss_kind="boss_serpent",
        boss_name="Elder Storm Serpent",
    ),
    SeaRegion(
        name="Cursed Foglands",
        length=95000.0,
        water_rgb=(0.07, 0.19, 0.24),
        sky_tint=(-0.04, 0.03, 0.02),
        enemy_scale=3.65,
        loot_mult=2.80,
        boss_kind="boss_ghost",
        boss_name="The Spectral Sovereign",
    ),
    SeaRegion(
        name="Kraken's Abyss",
        length=145000.0,
        water_rgb=(0.05, 0.11, 0.22),
        sky_tint=(-0.06, -0.04, 0.04),
        enemy_scale=5.10,
        loot_mult=3.75,
        boss_kind="boss_kraken",
        boss_name="The Dread Kraken",
    ),
]

MAX_UPGRADE_LEVEL = 10

UPGRADE_META: Dict[str, Dict[str, object]] = {
    "sails": {
        "label": "Sails",
        "desc": "Cruising speed & flee burst",
        "base_cost": 90,
        "growth": 2.15,
    },
    "cannons": {
        "label": "Cannons",
        "desc": "Broadside punch & volley count",
        "base_cost": 95,
        "growth": 2.20,
    },
    "crew": {
        "label": "Berths & Rig",
        "desc": "Reload speed & passive fishing",
        "base_cost": 92,
        "growth": 2.15,
    },
    "hull": {
        "label": "Hull & Hold",
        "desc": "Max HP, armor, crew berths & hold",
        "base_cost": 88,
        "growth": 2.12,
    },
    "luck": {
        "label": "Plunder & Luck",
        "desc": "Crit chance, cargo value & kegs",
        "base_cost": 100,
        "growth": 2.18,
    },
}


OFFICER_META: Dict[str, Dict[str, object]] = {
    "cook": {
        "label": "Ship's Cook",
        "desc": "-35% food drain, stronger hull patches",
        "cost": 85,
    },
    "gunner": {
        "label": "Master Gunner",
        "desc": "+28% broadside damage, slower enemy aim",
        "cost": 130,
    },
    "quartermaster": {
        "label": "Quartermaster",
        "desc": "+8 cargo slots, +25% port cargo prices",
        "cost": 110,
    },
    "powder_monkey": {
        "label": "Powder Monkey",
        "desc": "-30% Barrage cooldown, more powder kegs",
        "cost": 145,
    },
}


DECKHAND_META: Dict[str, Dict[str, object]] = {
    "gunners": {
        "label": "Cannoneers",
        "desc": "+6% DMG, -5% reload per hand (+food drain)",
        "base_cost": 45,
    },
    "riggers": {
        "label": "Topmen",
        "desc": "+5% sail & helm speed per hand (+food drain)",
        "base_cost": 40,
    },
    "carpenters": {
        "label": "Carpenters",
        "desc": "+0.35 HP/s slow sea repair (+food drain)",
        "base_cost": 50,
    },
    "lookouts": {
        "label": "Lookouts",
        "desc": "+4% crit & +8% cargo value per hand (+food drain)",
        "base_cost": 45,
    },
}


CARGO_PRICES: Dict[str, int] = {
    "fish": 5,
    "crate": 9,
    "treasure": 26,
}

RELIC_BOONS: Dict[str, Tuple[str, str]] = {
    "twin_breech": ("Twin Breech", "-14% Reload"),
    "black_powder": ("Corsair Powder", "+12% DMG & +8% Crit"),
    "sea_wolves": ("Sea Wolves", "+25% Plunder Gold"),
    "iron_ribs": ("Ironwood Ribs", "+25 Max HP & +8% Armor"),
    "gale_sails": ("Gale Rigging", "+14% Speed"),
}


@dataclass(frozen=True)
class StarterShip:
    """Roguelite starting hull with unique visual style, base gear, and perks."""

    ship_id: str
    name: str
    tagline: str
    cost: int
    start_level: int = 1
    start_gold: float = 30.0
    start_sails: int = 1
    start_cannons: int = 1
    start_crew: int = 1
    start_hull: int = 1
    start_luck: int = 1
    speed_mult: float = 1.0
    damage_mult: float = 1.0
    reload_mult: float = 1.0
    hp_mult: float = 1.0
    crit_bonus: float = 0.0
    cargo_bonus: int = 0
    cargo_value_mult: float = 1.0
    food_drain_mult: float = 1.0
    hull_on_kill: float = 0.0
    hull_top_rgb: Tuple[float, float, float] = (0.38, 0.21, 0.12)
    hull_bot_rgb: Tuple[float, float, float] = (0.18, 0.10, 0.06)
    trim_rgb: Tuple[float, float, float] = (0.82, 0.64, 0.26)
    sail_tint_rgb: Tuple[float, float, float] = (0.94, 0.90, 0.80)
    stripe_rgb: Tuple[float, float, float] = (0.68, 0.20, 0.18)


STARTER_SHIPS: Dict[str, StarterShip] = {
    "sloop": StarterShip(
        ship_id="sloop",
        name="Wanderer Sloop",
        tagline="Balanced timber hull. Reliable all-rounder.",
        cost=0,
    ),
    "cutter": StarterShip(
        ship_id="cutter",
        name="Razor Cutter",
        tagline="Sails Lv.2, Luck Lv.2, +22% speed, +10% crit (-15% Max HP).",
        cost=18,
        start_sails=2,
        start_luck=2,
        speed_mult=1.22,
        hp_mult=0.85,
        crit_bonus=0.10,
        hull_top_rgb=(0.18, 0.38, 0.50),
        hull_bot_rgb=(0.10, 0.21, 0.30),
        trim_rgb=(0.45, 0.90, 0.95),
        sail_tint_rgb=(0.92, 0.97, 1.0),
        stripe_rgb=(0.16, 0.72, 0.84),
    ),
    "bombard": StarterShip(
        ship_id="bombard",
        name="Crimson Bombard",
        tagline="Cannons Lv.2, +25% cannon dmg, 50g start (-12% speed).",
        cost=30,
        start_gold=50.0,
        start_cannons=2,
        speed_mult=0.88,
        damage_mult=1.25,
        hull_top_rgb=(0.48, 0.15, 0.16),
        hull_bot_rgb=(0.24, 0.07, 0.08),
        trim_rgb=(0.95, 0.70, 0.22),
        sail_tint_rgb=(0.95, 0.90, 0.86),
        stripe_rgb=(0.82, 0.16, 0.16),
    ),
    "corsair": StarterShip(
        ship_id="corsair",
        name="Gilded Corsair",
        tagline="Hull Lv.2, Luck Lv.2, +8 cargo slots, +35% cargo gold, 60g.",
        cost=45,
        start_gold=60.0,
        start_hull=2,
        start_luck=2,
        cargo_bonus=8,
        cargo_value_mult=1.35,
        hull_top_rgb=(0.18, 0.24, 0.42),
        hull_bot_rgb=(0.10, 0.13, 0.24),
        trim_rgb=(0.98, 0.82, 0.26),
        sail_tint_rgb=(0.99, 0.95, 0.84),
        stripe_rgb=(0.22, 0.68, 0.46),
    ),
    "phantom": StarterShip(
        ship_id="phantom",
        name="Phantom Brigantine",
        tagline="Brigantine Lv.3, Cannons/Crew Lv.2, +8 HP/kill (+20% food drain).",
        cost=75,
        start_level=3,
        start_gold=45.0,
        start_cannons=2,
        start_crew=2,
        reload_mult=0.88,
        food_drain_mult=1.20,
        hull_on_kill=8.0,
        hull_top_rgb=(0.14, 0.24, 0.24),
        hull_bot_rgb=(0.07, 0.12, 0.14),
        trim_rgb=(0.40, 0.96, 0.78),
        sail_tint_rgb=(0.74, 0.90, 0.88),
        stripe_rgb=(0.24, 0.84, 0.68),
    ),
    "xebec": StarterShip(
        ship_id="xebec",
        name="Tempest Xebec",
        tagline="Lateen corsair. Sails/Crew Lv.2, +18% speed, -15% reload.",
        cost=38,
        start_gold=40.0,
        start_sails=2,
        start_crew=2,
        speed_mult=1.18,
        reload_mult=0.85,
        hull_top_rgb=(0.42, 0.24, 0.14),
        hull_bot_rgb=(0.22, 0.12, 0.08),
        trim_rgb=(0.96, 0.78, 0.24),
        sail_tint_rgb=(0.98, 0.94, 0.86),
        stripe_rgb=(0.82, 0.20, 0.18),
    ),
    "turtle": StarterShip(
        ship_id="turtle",
        name="Dragon Turtle",
        tagline="Spiked shell & dragon prow. Hull/Cannons Lv.2, +35% HP, +25% dmg (-16% spd).",
        cost=60,
        start_gold=40.0,
        start_hull=2,
        start_cannons=2,
        speed_mult=0.84,
        damage_mult=1.25,
        hp_mult=1.35,
        hull_top_rgb=(0.22, 0.42, 0.26),
        hull_bot_rgb=(0.11, 0.22, 0.15),
        trim_rgb=(0.96, 0.74, 0.20),
        sail_tint_rgb=(0.78, 0.20, 0.18),
        stripe_rgb=(0.96, 0.78, 0.24),
    ),
}

HARBOR_NAMES: List[str] = [
    "Port Nassau",
    "Ironhaven Pier",
    "Stormwatch Quay",
    "Gallow's Cove",
    "Abyssal Reach",
]


@dataclass(frozen=True)
class BountyContract:
    """Optional harbor contract chosen before setting sail for bonus Doubloons."""

    bounty_id: str
    title: str
    desc: str
    kind: str  # "sink", "loot", "boss"
    target: int
    reward_doubloons: int


BOUNTY_CONTRACTS: Dict[str, BountyContract] = {
    "corsair_hunt": BountyContract(
        bounty_id="corsair_hunt",
        title="Corsair Hunt",
        desc="Sink 3 enemy vessels (+8d)",
        kind="sink",
        target=3,
        reward_doubloons=8,
    ),
    "salvage_run": BountyContract(
        bounty_id="salvage_run",
        title="Charter Salvage",
        desc="Haul 5 floating crates or chests (+7d)",
        kind="loot",
        target=5,
        reward_doubloons=7,
    ),
    "boss_slayer": BountyContract(
        bounty_id="boss_slayer",
        title="Leviathan Bounty",
        desc="Defeat a Sea Boss (+12d)",
        kind="boss",
        target=1,
        reward_doubloons=12,
    ),
}


@dataclass
class DialogueLine:
    """A portrait-backed maritime dialogue beat with optional choices."""

    speaker: str
    portrait: str  # "harbor_master", "captain", "gunner", "cook", "quartermaster", "boss", "mystery"
    text: str
    choices: Tuple[Tuple[str, str], ...] = ()
    ttl: float = 8.5


def ship_class_name(level: int) -> str:
    """Return ship class title based on captain level."""
    if level >= 10:
        return "Dreadnought"
    if level >= 6:
        return "Galleon"
    if level >= 3:
        return "Brigantine"
    return "Sloop"


def ship_upgrade_cap(level: int) -> int:
    """Strict per-class gear cap so ship progression unfolds across a multi-day campaign."""
    if level >= 10:
        return 10
    if level >= 6:
        return 8
    if level >= 3:
        return 6
    return 4


@dataclass
class CrewRoster:
    """Hired deckhand sailors providing strict stat boosts & ration upkeep."""

    gunners: int = 0
    riggers: int = 0
    carpenters: int = 0
    lookouts: int = 0

    def total(self) -> int:
        return self.gunners + self.riggers + self.carpenters + self.lookouts

    def count_of(self, role: str) -> int:
        return int(getattr(self, role, 0))

    def to_dict(self) -> Dict[str, int]:
        return {
            "gunners": self.gunners,
            "riggers": self.riggers,
            "carpenters": self.carpenters,
            "lookouts": self.lookouts,
        }

    @classmethod
    def from_dict(cls, data: object) -> "CrewRoster":
        if not isinstance(data, dict):
            return cls()
        return cls(
            gunners=max(0, int(data.get("gunners", 0))),
            riggers=max(0, int(data.get("riggers", 0))),
            carpenters=max(0, int(data.get("carpenters", 0))),
            lookouts=max(0, int(data.get("lookouts", 0))),
        )


@dataclass
class UpgradeState:
    """Tracks ship upgrade levels and computes derived ship stats."""

    sails: int = 1
    cannons: int = 1
    crew: int = 1
    hull: int = 1
    luck: int = 1

    def level_of(self, key: str) -> int:
        return int(getattr(self, key))

    def cost_of(self, key: str) -> int:
        meta = UPGRADE_META[key]
        lvl = self.level_of(key)
        return int(round(float(meta["base_cost"]) * (float(meta["growth"]) ** (lvl - 1))))

    @property
    def speed(self) -> float:
        return 15.5 + (self.sails - 1) * 3.8

    @property
    def cannon_damage(self) -> float:
        return 20.0 + (self.cannons - 1) * 11.0

    @property
    def volley_count(self) -> int:
        return 1 + (self.cannons - 1) // 3

    @property
    def reload_time(self) -> float:
        return max(2.2, 5.2 * (0.91 ** (self.crew - 1)))

    @property
    def max_hp(self) -> float:
        return 100.0 + (self.hull - 1) * 45.0

    @property
    def max_food(self) -> float:
        return 60.0 + (self.hull - 1) * 12.0

    @property
    def cargo_capacity(self) -> int:
        return 12 + (self.hull - 1) * 5

    @property
    def salvage_radius(self) -> float:
        return 36.0 + (self.hull - 1) * 10.0

    @property
    def crit_chance(self) -> float:
        return min(0.55, 0.08 + (self.luck - 1) * 0.05)

    @property
    def loot_multiplier(self) -> float:
        return 1.0 + (self.luck - 1) * 0.20

    def to_dict(self) -> Dict[str, int]:
        return {
            "sails": self.sails,
            "cannons": self.cannons,
            "crew": self.crew,
            "hull": self.hull,
            "luck": self.luck,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "UpgradeState":
        return cls(
            sails=max(1, int(data.get("sails", 1))),
            cannons=max(1, int(data.get("cannons", 1))),
            crew=max(1, int(data.get("crew", 1))),
            hull=max(1, int(data.get("hull", 1))),
            luck=max(1, int(data.get("luck", 1))),
        )


@dataclass
class EnemyShip:
    """An enemy vessel or sea monster."""

    uid: int
    kind: str  # gunboat, sloop, corvette, brig, frigate, galleon, serpent, kraken, boss_*
    dx: float
    hp: float
    max_hp: float
    speed: float
    damage: float
    fire_cooldown: float
    reward_gold: int
    reward_xp: int
    volley_count: int = 1
    is_boss: bool = False
    name: str = ""
    telegraph_timer: float = 0.0
    telegraph_duration: float = 2.1
    recoil: float = 0.0
    hit_flash: float = 0.0
    sinking: bool = False
    sink_progress: float = 0.0
    muzzle_flash: float = 0.0
    is_pvp: bool = False
    pvp_code: str = ""
    pvp_livery: Optional["ShipLivery"] = None
    is_prize: bool = False
    slow_timer: float = 0.0
    burn_timer: float = 0.0
    burn_accum: float = 0.0


@dataclass
class FloatingLoot:
    """Salvageable flotsam, provisions barrel, or clickable powder keg."""

    uid: int
    kind: str  # "crate", "barrel", "chest", "bottle", "keg"
    dx: float
    gold: int
    bob_phase: float = 0.0
    collected: bool = False


@dataclass
class Cannonball:
    """Projectile moving in world-relative (dx, dy) coordinates."""

    dx: float
    dy: float
    vx: float
    vy: float
    from_player: bool
    damage: float
    gravity: float = 95.0
    target_dy: float = 0.0
    crit: bool = False
    alive: bool = True
    ammo_kind: str = "iron"
    trail: List[Tuple[float, float]] = field(default_factory=list)


@dataclass
class Particle:
    """Visual particle in world-relative (dx, dy) coordinates."""

    dx: float
    dy: float
    vx: float
    vy: float
    life: float
    max_life: float
    size: float
    color: Tuple[float, float, float]
    kind: str = "smoke"


@dataclass
class FloatingText:
    """Transient status/reward text floating above world-relative (dx, dy)."""

    dx: float
    dy: float
    vy: float
    text: str
    color: Tuple[float, float, float]
    life: float
    max_life: float


@dataclass
class Cloud:
    """Background sky cloud positioned in normalized screen coordinates."""

    x_frac: float
    y_frac: float
    scale: float
    speed: float


@dataclass
class Landmark:
    """Distant horizon island or lighthouse."""

    dx: float
    kind: str  # "island", "lighthouse"
    scale: float
    seed: int


LIVERY_PALETTE: List[Tuple[str, Tuple[float, float, float]]] = [
    ("Obsidian", (0.12, 0.13, 0.17)),
    ("Crimson", (0.78, 0.16, 0.18)),
    ("Royal Gold", (0.96, 0.78, 0.22)),
    ("Bone White", (0.96, 0.94, 0.88)),
    ("Navy", (0.14, 0.24, 0.46)),
    ("Emerald", (0.16, 0.56, 0.34)),
    ("Seafoam", (0.28, 0.86, 0.76)),
    ("Purple", (0.48, 0.22, 0.56)),
    ("Ember", (0.92, 0.44, 0.16)),
    ("Teal", (0.12, 0.52, 0.64)),
    ("Slate", (0.34, 0.40, 0.48)),
    ("Tan", (0.82, 0.70, 0.50)),
]

FLAG_SHAPES: Tuple[str, ...] = ("swallowtail", "rect", "pennant", "banner")
FLAG_PATTERNS: Tuple[str, ...] = ("solid", "hsplit", "vsplit", "quarters", "cross", "stripes")
FLAG_EMBLEMS: Tuple[str, ...] = ("skull", "dragon", "turtle", "anchor", "trident", "kraken", "crown", "none")
SAIL_PATTERNS: Tuple[str, ...] = ("seams", "stripes", "band", "cross", "emblem")


def default_flag_pixel_grid() -> List[List[int]]:
    """Return an editable 8x12 Jolly Roger template (-1 = flag field/pattern)."""
    art = [
        "............",
        "....3333....",
        "...333333...",
        "...303303...",
        "....3333....",
        "..2..33..2..",
        "....2..2....",
        "............",
    ]
    return [[int(ch) if ch.isdigit() else -1 for ch in row] for row in art]


@dataclass
class ShipLivery:
    """Customizable player ship flag & sail heraldry + 12x8 pixel canvas."""

    flag_shape: str = "swallowtail"
    flag_pattern: str = "solid"
    flag_bg: int = 0
    flag_fg: int = 1
    flag_emblem_col: int = 3
    flag_emblem: str = "skull"
    flag_use_pixels: bool = False
    flag_pixels: List[List[int]] = field(default_factory=default_flag_pixel_grid)
    sail_color: int = 3
    sail_pattern: str = "stripes"
    sail_trim: int = 1

    def to_dict(self) -> Dict[str, object]:
        return {
            "flag_shape": self.flag_shape,
            "flag_pattern": self.flag_pattern,
            "flag_bg": self.flag_bg,
            "flag_fg": self.flag_fg,
            "flag_emblem_col": self.flag_emblem_col,
            "flag_emblem": self.flag_emblem,
            "flag_use_pixels": self.flag_use_pixels,
            "flag_pixels": [list(r) for r in self.flag_pixels],
            "sail_color": self.sail_color,
            "sail_pattern": self.sail_pattern,
            "sail_trim": self.sail_trim,
        }

    @classmethod
    def from_dict(cls, data: object) -> "ShipLivery":
        if not isinstance(data, dict):
            return cls()
        n = len(LIVERY_PALETTE)
        raw_px = data.get("flag_pixels")
        grid = default_flag_pixel_grid()
        if isinstance(raw_px, list) and len(raw_px) == 8:
            parsed: List[List[int]] = []
            valid = True
            for row in raw_px:
                if not isinstance(row, list) or len(row) != 12:
                    valid = False
                    break
                parsed.append([max(-1, min(n - 1, int(v))) for v in row])
            if valid:
                grid = parsed

        def idx(k: str, dflt: int) -> int:
            return max(0, min(n - 1, int(data.get(k, dflt))))

        shape = str(data.get("flag_shape", "swallowtail"))
        pattern = str(data.get("flag_pattern", "solid"))
        emblem = str(data.get("flag_emblem", "skull"))
        spat = str(data.get("sail_pattern", "stripes"))
        return cls(
            flag_shape=shape if shape in FLAG_SHAPES else "swallowtail",
            flag_pattern=pattern if pattern in FLAG_PATTERNS else "solid",
            flag_bg=idx("flag_bg", 0),
            flag_fg=idx("flag_fg", 1),
            flag_emblem_col=idx("flag_emblem_col", 3),
            flag_emblem=emblem if emblem in FLAG_EMBLEMS else "skull",
            flag_use_pixels=bool(data.get("flag_use_pixels", False)),
            flag_pixels=grid,
            sail_color=idx("sail_color", 3),
            sail_pattern=spat if spat in SAIL_PATTERNS else "stripes",
            sail_trim=idx("sail_trim", 1),
        )


def default_fleet_code() -> str:
    """Generate a compact 6-character pirate fleet raid code (e.g. KRK-482)."""
    prefix = random.choice(["KRK", "SUN", "BLD", "GUL", "COR", "TRD", "FRG", "DRG"])
    num = random.randint(100, 999)
    return f"{prefix}-{num}"


@dataclass
class HallOfFame:
    """Persistent roguelite meta-progression & high-score record across voyages."""

    voyages: int = 0
    victories: int = 0
    best_region: int = 1
    best_gold: int = 0
    best_sunk: int = 0
    best_streak: int = 0
    doubloons: int = 0
    unlocked_ships: List[str] = field(default_factory=lambda: ["sloop"])
    selected_ship: str = "sloop"
    sound_enabled: bool = True
    autopirate_pvp: bool = True
    always_on_top: bool = True
    fleet_code: str = field(default_factory=default_fleet_code)
    stats_position: str = "top_center"
    livery: ShipLivery = field(default_factory=ShipLivery)

    def to_dict(self) -> Dict[str, object]:
        return {
            "voyages": self.voyages,
            "victories": self.victories,
            "best_region": self.best_region,
            "best_gold": self.best_gold,
            "best_sunk": self.best_sunk,
            "best_streak": self.best_streak,
            "doubloons": self.doubloons,
            "unlocked_ships": list(self.unlocked_ships),
            "selected_ship": self.selected_ship,
            "sound_enabled": self.sound_enabled,
            "autopirate_pvp": self.autopirate_pvp,
            "always_on_top": self.always_on_top,
            "fleet_code": self.fleet_code,
            "stats_position": self.stats_position,
            "livery": self.livery.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "HallOfFame":
        raw_unlocked = data.get("unlocked_ships", ["sloop"])
        unlocked = [
            str(s) for s in raw_unlocked if str(s) in STARTER_SHIPS
        ] if isinstance(raw_unlocked, list) else ["sloop"]
        if "sloop" not in unlocked:
            unlocked.insert(0, "sloop")
        sel = str(data.get("selected_ship", "sloop"))
        if sel not in unlocked:
            sel = "sloop"
        raw_code = str(data.get("fleet_code", "")).strip().upper()
        code = raw_code if len(raw_code) >= 3 else default_fleet_code()
        pos = str(data.get("stats_position", "top_center"))
        if pos not in ("top_center", "bottom_left", "bottom_right"):
            pos = "top_center"
        return cls(
            voyages=max(0, int(data.get("voyages", 0))),
            victories=max(0, int(data.get("victories", 0))),
            best_region=max(1, int(data.get("best_region", 1))),
            best_gold=max(0, int(data.get("best_gold", 0))),
            best_sunk=max(0, int(data.get("best_sunk", 0))),
            best_streak=max(0, int(data.get("best_streak", 0))),
            doubloons=max(0, int(data.get("doubloons", 0))),
            unlocked_ships=unlocked,
            selected_ship=sel,
            sound_enabled=bool(data.get("sound_enabled", True)),
            autopirate_pvp=bool(data.get("autopirate_pvp", True)),
            always_on_top=bool(data.get("always_on_top", True)),
            fleet_code=code,
            stats_position=pos,
            livery=ShipLivery.from_dict(data.get("livery")),
        )


@dataclass
class GameState:
    """Full simulation and persistent progression state."""

    phase: str = "sailing"  # "sailing", "combat", "fleeing", "port", "sunk", "victory"
    ship_id: str = "sloop"
    last_run_doubloons: int = 0
    gold: float = 30.0
    total_gold: float = 30.0
    xp: int = 0
    level: int = 1
    hp: float = 100.0
    food: float = 60.0
    distance: float = 0.0
    region_index: int = 0
    unlocked_region_index: int = 0
    region_progress: float = 0.0
    ships_sunk: int = 0
    crates_collected: int = 0
    sunk_reason: str = ""
    sink_progress: float = 0.0

    port_heading: bool = False
    port_timer: float = 0.0
    intercept_code: str = ""
    intercept_timer: float = 0.0

    time_of_day: float = 0.28
    ocean_time: float = 0.0
    paused: bool = False
    godmode: bool = False
    menu_open: bool = False
    depart_slide: float = 0.0
    kite_enabled: bool = True
    kite_deploy: float = 1.0
    bounty_id: str = "corsair_hunt"
    bounty_progress: int = 0
    bounty_claimed: bool = False
    autopirate: bool = False
    autopirate_flash_timer: float = 0.0
    player_dx: float = 0.0
    player_dy: float = 0.0
    ship_vel_x: float = 0.0
    ship_vel_y: float = 0.0
    ship_heel: float = 0.0
    upgrades: UpgradeState = field(default_factory=UpgradeState)
    officers: List[str] = field(default_factory=list)
    crew_roster: CrewRoster = field(default_factory=CrewRoster)
    cargo: Dict[str, int] = field(
        default_factory=lambda: {"fish": 0, "crate": 0, "treasure": 0}
    )

    weather: str = "clear"  # "clear", "tailwind", "storm"
    weather_timer: float = 48.0
    lightning_flash: float = 0.0
    shake_timer: float = 0.0
    shake_strength: float = 0.0

    combo: int = 0
    combo_timer: float = 0.0
    fever_timer: float = 0.0
    gold_rush_timer: float = 0.0
    kill_streak: int = 0
    ammo_kind: str = "iron"  # "iron", "chain", "blaze"
    port_hot_cargo: str = "treasure"
    board_cooldown: float = 0.0
    board_line_timer: float = 0.0
    board_target_dx: float = 0.0
    barrage_cooldown: float = 0.0
    flee_timer: float = 0.0
    patch_cooldown: float = 0.0

    boost_timer: float = 0.0
    player_recoil: float = 0.0
    player_hit_flash: float = 0.0
    muzzle_flash: float = 0.0
    auto_fire_timer: float = 2.6
    manual_fire_timer: float = 0.0
    passive_fish_timer: float = 0.0
    loot_spawn_timer: float = 24.0
    enemy_spawn_timer: float = 34.0
    landmark_spawn_timer: float = 24.0
    next_uid: int = 1

    relics: List[str] = field(default_factory=list)
    enemies: List[EnemyShip] = field(default_factory=list)
    loot: List[FloatingLoot] = field(default_factory=list)
    cannonballs: List[Cannonball] = field(default_factory=list)
    particles: List[Particle] = field(default_factory=list)
    texts: List[FloatingText] = field(default_factory=list)
    clouds: List[Cloud] = field(default_factory=list)
    landmarks: List[Landmark] = field(default_factory=list)
    dialogue_queue: List[DialogueLine] = field(default_factory=list)
    dialogue_log: List[str] = field(default_factory=list)
