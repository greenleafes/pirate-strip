"""Living sea eye-candy system: marine life, sky phenomena, and curiosities."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class SeaCreature:
    """Animated marine creature or clickable sea curiosity."""

    uid: int
    kind: str  # dolphin, whale_shadow, breaching_whale, shark, flying_fish, jellyfish, manta, turtle, octopus, bait_ball, narwhal, hammerhead, abyssal_eye, pelican, pearl_glint, crab_plank, reef_patch
    dx: float
    depth: float  # 0 = surface, >0 = deeper underwater
    vx: float
    phase: float
    life: float
    max_life: float
    scale: float = 1.0
    clicked: bool = False


@dataclass
class SkyEffect:
    """Transient atmospheric event in normalized/world coordinates."""

    kind: str  # shooting_star, albatross, lightning_bolt, waterspout, sky_lantern
    x_frac: float
    y_frac: float
    vx: float
    vy: float
    life: float
    max_life: float
    seed: int = 0


@dataclass
class AmbientProp:
    """Water surface prop, wreck debris, buoy, shanty note, or cheering bubble."""

    kind: str  # fishing_skiff, buoy, kelp, wreck_debris, candle_raft, shanty_note, crew_cheer
    dx: float
    dy: float
    vx: float
    vy: float
    life: float
    max_life: float
    text: str = ""
    seed: int = 0


@dataclass
class HarpoonCast:
    """Brief animated harpoon line down to a clicked deep-sea glint."""

    target_dx: float
    target_dy: float
    timer: float = 0.65


@dataclass
class AmbienceState:
    """Holds all transient living-sea entities and spawn timers."""

    creatures: List[SeaCreature] = field(default_factory=list)
    sky_effects: List[SkyEffect] = field(default_factory=list)
    props: List[AmbientProp] = field(default_factory=list)
    harpoons: List[HarpoonCast] = field(default_factory=list)

    rainbow_timer: float = 0.0
    green_flash_timer: float = 0.0
    last_tod: float = 0.28
    fish_catch_anim: float = 0.0

    creature_timer: float = 10.0
    sky_timer: float = 12.0
    prop_timer: float = 14.0
    cheer_timer: float = 26.0
    next_uid: int = 1


class AmbienceSystem:
    """Spawns and updates all 60+ living-sea visual details smoothly."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.state = AmbienceState()

    def _uid(self) -> int:
        uid = self.state.next_uid
        self.state.next_uid += 1
        return uid

    def on_weather_changed(self, prev_weather: str, new_weather: str) -> None:
        if prev_weather == "storm" and new_weather in ("clear", "tailwind"):
            self.state.rainbow_timer = 32.0

    def on_enemy_sunk(self, dx: float) -> None:
        # #4 Sharks gather & #55 Lingering wreck debris
        for i in range(3):
            self.state.props.append(
                AmbientProp(
                    kind="wreck_debris",
                    dx=dx + self.rng.uniform(-28.0, 28.0),
                    dy=0.0,
                    vx=self.rng.uniform(-8.0, 8.0),
                    vy=0.0,
                    life=11.0,
                    max_life=11.0,
                    seed=self.rng.randint(1, 999),
                )
            )
        self.state.creatures.append(
            SeaCreature(
                uid=self._uid(),
                kind="shark",
                dx=dx + self.rng.uniform(-18.0, 24.0),
                depth=0.0,
                vx=self.rng.uniform(-10.0, 10.0),
                phase=self.rng.uniform(0.0, math.tau),
                life=14.0,
                max_life=14.0,
                scale=0.95,
            )
        )
        self.spawn_crew_cheer("Huzzah!")

    def on_fish_caught(self) -> None:
        self.state.fish_catch_anim = 1.6

    def spawn_crew_cheer(self, text: str) -> None:
        self.state.props.append(
            AmbientProp(
                kind="crew_cheer",
                dx=self.rng.uniform(-16.0, 14.0),
                dy=-26.0,
                vx=0.0,
                vy=-9.0,
                life=2.2,
                max_life=2.2,
                text=text,
            )
        )

    def step(
        self,
        dt: float,
        cruise_speed: float,
        phase: str,
        weather: str,
        tod: float,
        region_index: int,
        right_dx: float,
        left_dx: float,
    ) -> None:
        st = self.state
        day_dist = abs(((tod - 0.45 + 0.5) % 1.0) - 0.5)
        is_night = day_dist > 0.25
        is_sunny = weather != "storm" and not is_night

        # #35 Rare Sunset Green Flash as sun dips around tod ~ 0.79
        if st.last_tod < 0.79 <= tod and weather != "storm":
            st.green_flash_timer = 1.4
        st.last_tod = tod

        if st.rainbow_timer > 0.0:
            st.rainbow_timer = max(0.0, st.rainbow_timer - dt)
        if st.green_flash_timer > 0.0:
            st.green_flash_timer = max(0.0, st.green_flash_timer - dt)
        if st.fish_catch_anim > 0.0:
            st.fish_catch_anim = max(0.0, st.fish_catch_anim - dt)

        for h in st.harpoons:
            h.timer -= dt
        st.harpoons = [h for h in st.harpoons if h.timer > 0.0]

        # Update creatures (unhurried oceanic cadence)
        for c in st.creatures:
            c.life -= dt
            c.phase += dt * 1.45
            if c.kind == "dolphin":
                c.dx += c.vx * dt
            elif c.kind == "hammerhead" and phase == "combat":
                c.dx = math.sin(c.phase * 0.4) * 55.0
            else:
                c.dx += (c.vx - cruise_speed * 0.72) * dt

        st.creatures = [
            c
            for c in st.creatures
            if c.life > 0.0 and not c.clicked and c.dx > left_dx - 160.0
        ]

        # Update sky effects
        for se in st.sky_effects:
            se.life -= dt
            se.x_frac += se.vx * dt
            se.y_frac += se.vy * dt
        st.sky_effects = [se for se in st.sky_effects if se.life > 0.0]

        # Update water/deck props
        for p in st.props:
            p.life -= dt
            if p.kind in ("crew_cheer", "shanty_note"):
                p.dx += p.vx * dt
                p.dy += p.vy * dt
            else:
                p.dx += (p.vx - cruise_speed * 0.85) * dt
        st.props = [p for p in st.props if p.life > 0.0 and p.dx > left_dx - 160.0]

        if phase == "port":
            return

        # Spawn marine life & clickables
        st.creature_timer -= dt
        if st.creature_timer <= 0.0 and len(st.creatures) < 2:
            st.creature_timer = self.rng.uniform(24.0, 40.0)
            self._spawn_creature(
                phase, weather, is_night, is_sunny, region_index, right_dx
            )

        # Spawn sky phenomena
        st.sky_timer -= dt
        if st.sky_timer <= 0.0 and len(st.sky_effects) < 2:
            st.sky_timer = self.rng.uniform(26.0, 44.0)
            self._spawn_sky_effect(weather, is_night, region_index)

        # Spawn water props & sea shanty notes
        st.prop_timer -= dt
        if st.prop_timer <= 0.0 and len(st.props) < 2:
            st.prop_timer = self.rng.uniform(26.0, 44.0)
            self._spawn_prop(weather, is_night, region_index, right_dx)

        # Occasional crew idle cheer / sea shanty
        st.cheer_timer -= dt
        if st.cheer_timer <= 0.0:
            st.cheer_timer = self.rng.uniform(34.0, 58.0)
            if weather == "tailwind":
                for ni in range(3):
                    st.props.append(
                        AmbientProp(
                            kind="shanty_note",
                            dx=-12.0 + ni * 10.0,
                            dy=-24.0 - ni * 5.0,
                            vx=4.0,
                            vy=-10.0,
                            life=2.4,
                            max_life=2.4,
                            seed=ni,
                        )
                    )
            elif phase == "sailing" and self.rng.random() < 0.5:
                line = self.rng.choice(["Steady...", "Fair seas!", "Watch the horizon", "Aye, Cap'n!"])
                self.spawn_crew_cheer(line)

    def _spawn_creature(
        self,
        phase: str,
        weather: str,
        is_night: bool,
        is_sunny: bool,
        region_index: int,
        right_dx: float,
    ) -> None:
        pool: List[Tuple[str, float]] = [
            ("flying_fish", 1.2),
            ("manta", 1.0),
            ("turtle", 1.0),
            ("octopus", 0.7),
            ("bait_ball", 0.9),
            ("whale_shadow", 0.8),
            ("pearl_glint", 0.75),
            ("crab_plank", 0.7),
        ]
        if is_sunny:
            pool.extend([("dolphin", 1.5), ("pelican", 1.0), ("breaching_whale", 0.45)])
        if is_night:
            pool.extend([("jellyfish", 1.8), ("narwhal", 0.55)])
        if phase == "combat":
            pool.extend([("hammerhead", 1.4), ("shark", 1.2)])
        if region_index == 0:
            pool.append(("reef_patch", 1.4))
        if region_index >= 3:
            pool.append(("abyssal_eye", 0.9))

        kinds, weights = zip(*pool)
        kind = self.rng.choices(kinds, weights=weights)[0]
        spawn_x = max(right_dx + 50.0, 320.0)

        if kind == "dolphin":
            # Pod of 3 dolphins gliding smoothly near bow wake
            for i in range(3):
                self.state.creatures.append(
                    SeaCreature(
                        uid=self._uid(),
                        kind="dolphin",
                        dx=42.0 + i * 26.0,
                        depth=0.0,
                        vx=12.0,
                        phase=i * 1.1,
                        life=18.0,
                        max_life=18.0,
                        scale=0.95,
                    )
                )
            return

        if kind == "hammerhead":
            self.state.creatures.append(
                SeaCreature(
                    uid=self._uid(),
                    kind="hammerhead",
                    dx=0.0,
                    depth=14.0,
                    vx=0.0,
                    phase=0.0,
                    life=22.0,
                    max_life=22.0,
                )
            )
            return

        if kind == "abyssal_eye":
            self.state.creatures.append(
                SeaCreature(
                    uid=self._uid(),
                    kind="abyssal_eye",
                    dx=self.rng.uniform(70.0, max(160.0, right_dx * 0.7)),
                    depth=20.0,
                    vx=0.0,
                    phase=0.0,
                    life=12.0,
                    max_life=12.0,
                )
            )
            return

        depth_map = {
            "whale_shadow": 18.0,
            "manta": 14.0,
            "jellyfish": 14.0,
            "bait_ball": 10.0,
            "pearl_glint": 12.0,
            "reef_patch": 16.0,
        }
        vx_map = {
            "flying_fish": -12.0,
            "whale_shadow": 4.0,
            "manta": -7.0,
            "pelican": -4.5,
        }
        self.state.creatures.append(
            SeaCreature(
                uid=self._uid(),
                kind=kind,
                dx=spawn_x,
                depth=depth_map.get(kind, 0.0),
                vx=vx_map.get(kind, 0.0),
                phase=self.rng.uniform(0.0, math.tau),
                life=34.0,
                max_life=34.0,
                scale=self.rng.uniform(0.85, 1.20),
            )
        )

    def _spawn_sky_effect(
        self, weather: str, is_night: bool, region_index: int
    ) -> None:
        if weather == "storm":
            kind = self.rng.choices(["lightning_bolt", "waterspout"], weights=[0.65, 0.35])[0]
            self.state.sky_effects.append(
                SkyEffect(
                    kind=kind,
                    x_frac=self.rng.uniform(0.18, 0.88),
                    y_frac=self.rng.uniform(0.10, 0.45),
                    vx=-0.02 if kind == "waterspout" else 0.0,
                    vy=0.0,
                    life=0.45 if kind == "lightning_bolt" else 9.0,
                    max_life=0.45 if kind == "lightning_bolt" else 9.0,
                    seed=self.rng.randint(1, 999),
                )
            )
            return

        if is_night:
            roll = self.rng.random()
            if roll < 0.65:
                self.state.sky_effects.append(
                    SkyEffect(
                        kind="shooting_star",
                        x_frac=self.rng.uniform(0.25, 0.90),
                        y_frac=self.rng.uniform(0.08, 0.35),
                        vx=-0.38,
                        vy=0.18,
                        life=0.9,
                        max_life=0.9,
                    )
                )
            elif region_index == 1:
                self.state.sky_effects.append(
                    SkyEffect(
                        kind="sky_lantern",
                        x_frac=self.rng.uniform(0.35, 0.85),
                        y_frac=0.92,
                        vx=-0.015,
                        vy=-0.075,
                        life=10.0,
                        max_life=10.0,
                        seed=self.rng.randint(1, 999),
                    )
                )
        else:
            self.state.sky_effects.append(
                SkyEffect(
                    kind="albatross",
                    x_frac=1.08,
                    y_frac=self.rng.uniform(0.16, 0.44),
                    vx=-0.016,
                    vy=0.0,
                    life=42.0,
                    max_life=42.0,
                    seed=self.rng.randint(1, 999),
                )
            )

    def _spawn_prop(
        self, weather: str, is_night: bool, region_index: int, right_dx: float
    ) -> None:
        pool: List[Tuple[str, float]] = [
            ("kelp", 1.5),
            ("buoy", 0.9),
            ("fishing_skiff", 0.8),
        ]
        if is_night and weather != "storm":
            pool.append(("candle_raft", 1.3))
        kinds, weights = zip(*pool)
        kind = self.rng.choices(kinds, weights=weights)[0]
        self.state.props.append(
            AmbientProp(
                kind=kind,
                dx=max(right_dx + 60.0, 360.0),
                dy=0.0,
                vx=-3.0 if kind == "fishing_skiff" else 0.0,
                vy=0.0,
                life=36.0,
                max_life=36.0,
                seed=self.rng.randint(1, 999),
            )
        )
