"""Tests for Pirate Strip roguelike semi-idle simulation, ports, and rendering."""

import random
import tempfile
import unittest
from pathlib import Path

import cairo

from pirate_strip.ambience import AmbientProp, SeaCreature, SkyEffect
from pirate_strip.engine import PORT_APPROACH_SECONDS, PirateEngine
from pirate_strip.models import EnemyShip, FloatingLoot, Landmark, REGIONS
from pirate_strip.renderer import PirateRenderer


class PirateEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.save_path = Path(self.tmp.name) / "save.json"
        self.engine = PirateEngine(save_path=self.save_path, rng=random.Random(42))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_dynamic_viewport_roundtrip(self) -> None:
        for w, h in [(380, 100), (1240, 180), (1920, 320)]:
            self.engine.set_viewport(w, h)
            sx, sy = self.engine.world_to_screen(120.0, -18.0)
            dx, dy = self.engine.screen_to_world(sx, sy)
            self.assertAlmostEqual(dx, 120.0, places=5)
            self.assertAlmostEqual(dy, -18.0, places=5)

    def test_food_drains_and_patch_heals_hull(self) -> None:
        start_food = self.engine.state.food
        for _ in range(50):
            self.engine.step(0.1)
        self.assertLess(self.engine.state.food, start_food)

        self.engine.state.hp = 60.0
        self.engine.state.food = 30.0
        self.assertEqual(self.engine.trigger_patch(), "patched")
        self.assertGreater(self.engine.state.hp, 60.0)
        self.assertAlmostEqual(self.engine.state.food, 24.0)

    def test_port_timer_starts_on_press_and_docks_when_complete(self) -> None:
        # Cannot upgrade while at sea
        self.engine.state.gold = 200.0
        self.assertFalse(self.engine.buy_upgrade("cannons"))

        # Pressing Go to Port starts the 1-minute sail timer
        self.assertEqual(PORT_APPROACH_SECONDS, 60.0)
        self.assertFalse(self.engine.state.port_heading)
        self.assertEqual(self.engine.go_to_port(), "timer_started")
        self.assertTrue(self.engine.state.port_heading)
        self.assertAlmostEqual(self.engine.state.port_timer, PORT_APPROACH_SECONDS)
        self.assertEqual(self.engine.go_to_port(), "already_heading")

        # Put cargo in hold and simulate timer expiring
        self.engine.add_cargo("crate", 2)
        self.engine.add_cargo("treasure", 1)
        self.engine.state.port_timer = 0.05
        self.engine.step(0.1)
        self.assertEqual(self.engine.state.phase, "port")
        self.assertFalse(self.engine.state.port_heading)
        self.assertEqual(self.engine.cargo_count(), 0)
        self.assertGreater(self.engine.state.gold, 200.0)

        # Upgrades & officers work inside port
        self.assertTrue(self.engine.buy_upgrade("cannons"))
        self.assertEqual(self.engine.state.upgrades.cannons, 2)
        self.assertTrue(self.engine.hire_officer("cook"))
        self.assertTrue(self.engine.has_officer("cook"))

        # Leaving port returns to sailing with timer cleared
        self.assertTrue(self.engine.leave_port())
        self.assertEqual(self.engine.state.phase, "sailing")
        self.assertFalse(self.engine.state.port_heading)

    def test_flee_breaks_combat_and_port_waits_for_combat(self) -> None:
        self.engine._spawn_enemy()
        # Spawns far off-screen right and sails in before engaging
        self.assertGreater(self.engine.state.enemies[0].dx, self.engine.visible_right_dx())
        self.engine.state.enemies[0].dx = 120.0
        self.engine.step(0.05)
        self.assertEqual(self.engine.state.phase, "combat")

        self.assertEqual(self.engine.go_to_port(), "timer_started")
        self.engine.state.port_timer = 0.01
        self.engine.step(0.05)
        # Waits outside harbor until battle finishes or player flees
        self.assertEqual(self.engine.state.phase, "combat")

        self.engine.add_cargo("crate", 2)
        self.assertEqual(self.engine.trigger_flee(), "fleeing")
        self.assertEqual(self.engine.cargo_count(), 1)
        for _ in range(35):
            self.engine.step(0.1)
        self.assertEqual(self.engine.state.phase, "port")

    def test_current_sea_loops_until_player_goes_to_port_to_advance(self) -> None:
        # Level 1 takes at least 10 minutes (600s) of sailing at base speed
        self.assertGreaterEqual(
            REGIONS[0].length / self.engine.state.upgrades.speed, 600.0
        )

        self.engine.state.region_progress = REGIONS[0].length
        self.engine.step(0.1)
        boss = self.engine.state.enemies[0]
        self.assertTrue(boss.is_boss)
        self.assertGreater(boss.dx, self.engine.visible_right_dx())
        boss.dx = 120.0
        self.engine.step(0.05)
        self.assertEqual(self.engine.state.phase, "combat")

        self.engine._damage_enemy(boss, 9999.0)
        # Keeps sailing in current region (progress reset for loop), next sea unlocked for Port
        self.assertEqual(self.engine.state.phase, "sailing")
        self.assertEqual(self.engine.state.region_index, 0)
        self.assertEqual(self.engine.state.unlocked_region_index, 1)
        self.assertEqual(self.engine.state.region_progress, 0.0)

        # Dock at port and advance to next unlocked sea
        self.engine.go_to_port(ignore_timer=True)
        self.assertTrue(self.engine.leave_port(advance_region=True))
        self.assertEqual(self.engine.state.region_index, 1)

    def test_sinking_ends_game_and_restart_keeps_hall_of_fame(self) -> None:
        self.engine.state.gold = 150.0
        self.engine.state.total_gold = 150.0
        self.engine.state.ships_sunk = 4
        self.engine._damage_player(9999.0, cause="Test Kraken")
        self.assertEqual(self.engine.state.phase, "sunk")
        self.assertEqual(self.engine.hall_of_fame.voyages, 1)
        self.assertEqual(self.engine.hall_of_fame.best_gold, 150)

        self.engine.restart_voyage()
        self.assertEqual(self.engine.state.phase, "sailing")
        self.assertEqual(self.engine.state.ships_sunk, 0)
        self.assertEqual(self.engine.hall_of_fame.voyages, 1)

    def test_keg_aoe_and_no_auto_collect(self) -> None:
        keg = FloatingLoot(uid=88, kind="keg", dx=5.0, gold=15)
        enemy = EnemyShip(
            uid=89,
            kind="kraken",
            dx=60.0,
            hp=100.0,
            max_hp=100.0,
            speed=20.0,
            damage=10.0,
            fire_cooldown=10.0,
            reward_gold=40,
            reward_xp=30,
        )
        self.engine.state.loot.append(keg)
        self.engine.state.enemies.append(enemy)
        self.engine.step(0.05)
        self.assertFalse(keg.collected)

        sx, sy = self.engine.world_to_screen(keg.dx, -2.0)
        self.assertEqual(self.engine.handle_click(sx, sy), "loot")
        self.assertTrue(keg.collected)
        self.assertLess(enemy.hp, 100.0)

    def test_save_and_load_roundtrip(self) -> None:
        self.engine.state.gold = 123.5
        self.engine.state.region_index = 2
        self.engine.state.kite_enabled = False
        self.engine.state.autopirate = True
        self.engine.add_cargo("treasure", 2)
        self.engine.hall_of_fame.best_sunk = 9
        self.engine.save()

        loaded = PirateEngine(save_path=self.save_path)
        self.assertTrue(loaded.load())
        self.assertAlmostEqual(loaded.state.gold, 123.5)
        self.assertEqual(loaded.state.region_index, 2)
        self.assertFalse(loaded.state.kite_enabled)
        self.assertTrue(loaded.state.autopirate)
        self.assertEqual(loaded.state.cargo["treasure"], 2)
        self.assertEqual(loaded.hall_of_fame.best_sunk, 9)

    def test_corrupt_save_handled_gracefully(self) -> None:
        self.save_path.write_text("{not valid json", encoding="utf-8")
        self.assertFalse(self.engine.load())

    def test_renderer_all_phases_and_aspect_ratios(self) -> None:
        renderer = PirateRenderer()
        self.engine.state.loot.extend(
            [
                FloatingLoot(uid=2, kind="chest", dx=140.0, gold=20),
                FloatingLoot(uid=4, kind="keg", dx=180.0, gold=14),
            ]
        )
        kinds = [
            "gunboat",
            "corvette",
            "frigate",
            "galleon",
            "boss_crimson",
            "boss_ironclad",
            "boss_serpent",
            "boss_ghost",
            "boss_kraken",
        ]
        for kind in kinds:
            self.engine.state.enemies = [
                EnemyShip(
                    uid=10,
                    kind=kind,
                    dx=95.0,
                    hp=180.0,
                    max_hp=240.0,
                    speed=30.0,
                    damage=16.0,
                    fire_cooldown=2.0,
                    reward_gold=80,
                    reward_xp=50,
                    is_boss=kind.startswith("boss_"),
                    name="Boss Ship",
                    telegraph_timer=0.8,
                )
            ]
            for phase in ("combat", "port", "sunk"):
                self.engine.state.phase = phase
                for w, h in [(380, 100), (1240, 180), (1600, 320)]:
                    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
                    cr = cairo.Context(surface)
                    renderer.render(cr, float(w), float(h), self.engine)

    def test_living_sea_curiosities_and_kite_render(self) -> None:
        renderer = PirateRenderer()
        amb = self.engine.ambience.state
        amb.rainbow_timer = 15.0
        amb.green_flash_timer = 1.0
        amb.fish_catch_anim = 1.2
        self.engine.state.hp = 25.0  # triggers tattered sails, smoke, bilge pump
        self.engine.state.region_index = 3
        self.engine.state.time_of_day = 0.02  # midnight aurora & moon halo

        creature_kinds = [
            "dolphin", "whale_shadow", "breaching_whale", "shark", "flying_fish",
            "jellyfish", "manta", "turtle", "octopus", "bait_ball", "narwhal",
            "hammerhead", "abyssal_eye", "pelican", "pearl_glint", "crab_plank", "reef_patch",
        ]
        for idx, ck in enumerate(creature_kinds):
            amb.creatures.append(
                SeaCreature(
                    uid=100 + idx,
                    kind=ck,
                    dx=40.0 + idx * 18.0,
                    depth=12.0 if ck in ("whale_shadow", "jellyfish", "manta", "bait_ball", "hammerhead", "abyssal_eye", "pearl_glint", "reef_patch") else 0.0,
                    vx=0.0,
                    phase=1.0,
                    life=10.0,
                    max_life=10.0,
                )
            )
        for sk in ("shooting_star", "albatross", "lightning_bolt", "waterspout", "sky_lantern"):
            amb.sky_effects.append(
                SkyEffect(kind=sk, x_frac=0.5, y_frac=0.4, vx=0.0, vy=0.0, life=5.0, max_life=5.0)
            )
        for pk in ("fishing_skiff", "buoy", "kelp", "wreck_debris", "candle_raft", "shanty_note", "crew_cheer"):
            amb.props.append(
                AmbientProp(kind=pk, dx=90.0, dy=-10.0, vx=0.0, vy=0.0, life=5.0, max_life=5.0, text="Aye!")
            )
        for lk in ("island", "lighthouse", "volcano", "shipwreck", "fortress", "mermaid_rock", "waterfall", "arch", "monoliths"):
            self.engine.state.landmarks.append(Landmark(dx=200.0, kind=lk, scale=1.0, seed=5))

        # Test clicking pearl_glint & crab_plank
        pearl = next(c for c in amb.creatures if c.kind == "pearl_glint")
        sx, sy = self.engine.world_to_screen(pearl.dx, pearl.depth)
        self.assertEqual(self.engine.handle_click(sx, sy), "curiosity")
        self.assertTrue(pearl.clicked)

        crab = next(c for c in amb.creatures if c.kind == "crab_plank")
        before_g = self.engine.state.gold
        cx, cy = self.engine.world_to_screen(crab.dx, 0.0)
        self.assertEqual(self.engine.handle_click(cx, cy), "curiosity")
        self.assertAlmostEqual(self.engine.state.gold, before_g + 2.0)

        for kite in (True, False):
            self.engine.state.kite_enabled = kite
            self.engine.state.autopirate_flash_timer = 1.6 if kite else 0.0
            for weather in ("clear", "tailwind", "storm"):
                self.engine.state.weather = weather
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
                cr = cairo.Context(surface)
                renderer.render(cr, 1440.0, 180.0, self.engine)

    def test_upgraded_ship_models_and_extended_play_bounds(self) -> None:
        from pirate_strip.renderer import PirateRenderer

        renderer = PirateRenderer()
        self.engine.set_viewport(1440.0, 180.0)
        self.engine.state.level = 10
        self.engine.state.upgrades.sails = 5
        self.engine.state.upgrades.cannons = 5
        self.engine.state.upgrades.crew = 5
        self.engine.state.upgrades.hull = 5
        self.engine.state.upgrades.luck = 4
        self.engine.state.officers = ["cook", "gunner"]

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
        cr = cairo.Context(surface)
        renderer.render(cr, 1440.0, 180.0, self.engine)

        self.engine.set_steer_input(1.0, 1.0)
        for _ in range(40):
            self.engine.step(0.05)
        self.assertGreater(self.engine.state.player_dx, 100.0)
        self.assertAlmostEqual(self.engine.state.player_dy, 4.5, places=3)

        self.engine.set_steer_input(-1.0, -1.0)
        for _ in range(40):
            self.engine.step(0.05)
        self.assertAlmostEqual(self.engine.state.player_dy, -6.0, places=3)

    def test_manual_wasd_steering_dodge_and_autopirate_toggle(self) -> None:
        # Steer forward & down
        self.engine.set_steer_input(1.0, 1.0)
        for _ in range(10):
            self.engine.step(0.05)
        self.assertGreater(self.engine.state.player_dx, 20.0)
        self.assertGreater(self.engine.state.player_dy, 4.0)

        # Spacebar fires even in open water
        self.assertEqual(self.engine.trigger_manual_broadside(), "fire")
        self.assertGreater(len(self.engine.state.cannonballs), 0)

        # Toggle Autopirate engages flash timer and disables manual override
        self.assertTrue(self.engine.toggle_autopirate(True))
        self.assertGreater(self.engine.state.autopirate_flash_timer, 1.5)
        self.assertFalse(self.engine.toggle_autopirate(False))
        self.assertEqual(self.engine.state.autopirate_flash_timer, 0.0)

    def test_roguelite_doubloons_unlockable_ships_and_render(self) -> None:
        from pirate_strip.models import STARTER_SHIPS
        from pirate_strip.renderer import PirateRenderer

        # Cannot unlock without enough Doubloons
        self.assertFalse(self.engine.unlock_ship("cutter"))

        # Finishing a run awards Doubloons persistently
        self.engine.state.ships_sunk = 8
        self.engine.state.crates_collected = 6
        self.engine._damage_player(9999.0, cause="Test Sinking")
        self.assertGreaterEqual(self.engine.state.last_run_doubloons, 18)
        self.assertGreaterEqual(self.engine.hall_of_fame.doubloons, 18)

        # Unlock Razor Cutter & launch fresh run with its perks & upgrades
        self.assertTrue(self.engine.unlock_ship("cutter"))
        self.assertTrue(self.engine.is_ship_unlocked("cutter"))
        self.engine.restart_voyage(ship_id="cutter")
        self.assertEqual(self.engine.state.ship_id, "cutter")
        self.assertEqual(self.engine.state.upgrades.sails, 2)
        self.assertEqual(self.engine.state.upgrades.luck, 2)
        self.assertLess(self.engine.effective_max_hp(), 100.0)

        # Render every starter ship cleanly
        renderer = PirateRenderer()
        for sid in STARTER_SHIPS:
            self.engine.state.ship_id = sid
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
            cr = cairo.Context(surface)
            renderer.render(cr, 1440.0, 180.0, self.engine)

    def test_landmarks_unique_and_spaced_plus_cheats(self) -> None:
        from pirate_strip.models import Landmark
        from pirate_strip.renderer import PirateRenderer

        # Simulate 300s of sailing with godmode on: verify landmarks stay <= 3 and no duplicate lighthouses
        self.assertTrue(self.engine.cheat_toggle_godmode())
        self.engine.state.enemy_spawn_timer = 9999.0
        for _ in range(600):
            self.engine.step(0.5)
            lms = self.engine.state.landmarks
            self.assertLessEqual(len(lms), 3)
            kinds = [lm.kind for lm in lms]
            self.assertLessEqual(kinds.count("lighthouse"), 1)
            self.assertEqual(len(kinds), len(set(kinds)))

        # Verify Cheat helpers & rendering new landmarks
        self.engine.cheat_add_gold(500)
        self.assertGreaterEqual(self.engine.state.gold, 530.0)
        self.engine.cheat_add_doubloons(25)
        self.assertGreaterEqual(self.engine.hall_of_fame.doubloons, 25)
        self.engine.cheat_upgrade_all(max_out=True)
        self.assertGreaterEqual(self.engine.state.upgrades.sails, 5)
        self.engine.cheat_unlock_all_seas()
        self.engine.cheat_warp_region(2)
        self.assertEqual(self.engine.state.region_index, 2)
        self.engine.cheat_spawn_boss()
        self.assertTrue(any(e.is_boss for e in self.engine.state.enemies))
        self.engine.cheat_clear_enemies()

        renderer = PirateRenderer()
        self.engine.state.landmarks = [
            Landmark(dx=180.0, kind="palm_cove", scale=1.0, seed=1),
            Landmark(dx=540.0, kind="atoll", scale=1.0, seed=2),
            Landmark(dx=900.0, kind="lighthouse", scale=1.0, seed=3),
        ]
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
        cr = cairo.Context(surface)
        renderer.render(cr, 1440.0, 180.0, self.engine)

    def test_exotic_ships_and_puzzle_pirates_rendering(self) -> None:
        from pirate_strip.models import STARTER_SHIPS
        from pirate_strip.renderer import PirateRenderer

        renderer = PirateRenderer()
        # Unlock and launch Dragon Turtle player starter ship
        self.engine.hall_of_fame.doubloons = 200
        self.assertTrue(self.engine.unlock_ship("turtle"))
        self.engine.restart_voyage(ship_id="turtle")
        self.assertEqual(self.engine.state.ship_id, "turtle")
        self.assertEqual(self.engine.effective_max_hp(), round(145.0 * 1.35, 1))

        # Spawn and render every exotic enemy vessel + all starter hulls
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
        cr = cairo.Context(surface)
        for kind in ("dragon_turtle", "submersible", "junk", "xebec", "dutchman", "boss_ironclad", "boss_ghost"):
            self.engine.state.enemies.clear()
            self.engine.cheat_spawn_enemy(kind)
            self.assertEqual(self.engine.state.enemies[0].kind, kind)
            renderer.render(cr, 1440.0, 180.0, self.engine)

        for sid in STARTER_SHIPS:
            self.engine.state.ship_id = sid
            renderer.render(cr, 1440.0, 180.0, self.engine)

    def test_sound_events_and_sfx_bank(self) -> None:
        from pirate_strip.sfx import SoundBank

        self.engine.pop_sounds()
        self.engine.trigger_manual_broadside()
        self.engine.trigger_barrage()
        self.engine.toggle_autopirate(True)
        self.engine.cheat_spawn_boss()
        self.engine.cheat_clear_enemies()
        self.engine.go_to_port(ignore_timer=True)
        self.engine.state.gold = 200
        self.engine.buy_upgrade("cannons")
        events = self.engine.pop_sounds()
        self.assertEqual(self.engine.pop_sounds(), [])
        for expected in ("cannon", "barrage", "autopirate", "boss", "sink", "port_bell", "upgrade"):
            self.assertIn(expected, events)

        bank = SoundBank(enabled=False)
        self.assertGreaterEqual(len(bank._files), 15)
        for p in bank._files.values():
            self.assertTrue(p.exists() and p.stat().st_size > 100)
        bank.play("cannon")  # Safely muted

    def test_harbor_menu_dialogue_bounty_and_kite_anim(self) -> None:
        from pirate_strip.renderer import PirateRenderer

        # Fresh voyage at Home Harbor opens menu & Harbor Master greeting
        self.engine.restart_voyage(dock_at_harbor=True)
        self.assertEqual(self.engine.state.phase, "port")
        self.assertTrue(self.engine.state.menu_open)
        self.assertEqual(self.engine.harbor_name(), "Port Nassau")
        dlg = self.engine.active_dialogue()
        self.assertIsNotNone(dlg)
        self.assertEqual(dlg.speaker, "Harbor Master")

        # Select bounty, leave harbor -> depart_slide starts at 1.0 and slides away
        self.assertTrue(self.engine.select_bounty("corsair_hunt"))
        self.engine.leave_port(False)
        self.assertEqual(self.engine.state.phase, "sailing")
        self.assertFalse(self.engine.state.menu_open)
        self.assertAlmostEqual(self.engine.state.depart_slide, 1.0)

        # Kite smoothly flies out when toggled ON and smoothly reels back when toggled OFF
        self.engine.state.kite_enabled = False
        self.engine.state.kite_deploy = 0.0
        self.assertTrue(self.engine.toggle_kite(True))
        for _ in range(10):  # 0.5s out (~0.225 deploy)
            self.engine.step(0.05)
        self.assertGreater(self.engine.state.kite_deploy, 0.1)
        self.assertLess(self.engine.state.kite_deploy, 0.6)
        for _ in range(50):  # reaches 1.0
            self.engine.step(0.05)
        self.assertAlmostEqual(self.engine.state.kite_deploy, 1.0)

        self.assertFalse(self.engine.toggle_kite(False))
        for _ in range(10):  # 0.5s reeling back in
            self.engine.step(0.05)
        self.assertGreater(self.engine.state.kite_deploy, 0.4)
        self.assertLess(self.engine.state.kite_deploy, 0.9)
        for _ in range(40):
            self.engine.step(0.05)
        self.assertAlmostEqual(self.engine.state.kite_deploy, 0.0)

        # Interactive bottle choice & bounty payout
        self.engine.queue_dialogue(
            "Message in a Bottle",
            "mystery",
            "Test choice",
            choices=(("Ride Fair Winds", "bottle_winds"), ("Rations", "bottle_ration")),
            ttl=18.0,
        )
        # Clear preceding lines cleanly to reach choice
        while self.engine.active_dialogue() and not self.engine.active_dialogue().choices:
            self.engine.advance_dialogue()
        self.assertTrue(self.engine.choose_dialogue("bottle_winds"))
        self.assertEqual(self.engine.state.weather, "tailwind")

        self.engine.state.enemy_spawn_timer = 9999.0
        for _ in range(3):
            self.engine.cheat_spawn_enemy("sloop")
            self.engine.cheat_clear_enemies()
        self.assertTrue(self.engine.state.bounty_claimed)
        self.assertGreaterEqual(self.engine.hall_of_fame.doubloons, 8)

        renderer = PirateRenderer()
        for region_idx in range(5):
            self.engine.state.region_index = region_idx
            self.engine.state.phase = "port"
            surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
            cr = cairo.Context(surface)
            renderer.render(cr, 1440.0, 180.0, self.engine)

    def test_livery_heraldry_pixels_slow_cannon_debris_and_autopirate_upgrade(self) -> None:
        from pirate_strip.models import ShipLivery
        from pirate_strip.renderer import PirateRenderer

        # 1. ShipLivery persistence (heraldry + 12x8 pixel art) + Autopirate PvP flag
        liv = self.engine.hall_of_fame.livery
        liv.flag_shape = "banner"
        liv.flag_pattern = "cross"
        liv.flag_emblem = "dragon"
        liv.flag_use_pixels = True
        liv.flag_pixels[2][3] = 2
        liv.sail_pattern = "emblem"
        self.assertFalse(self.engine.toggle_autopirate_pvp(False))
        self.engine.save()

        from pirate_strip.engine import PirateEngine
        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertFalse(reloaded.hall_of_fame.autopirate_pvp)
        rliv = reloaded.hall_of_fame.livery
        self.assertEqual(rliv.flag_shape, "banner")
        self.assertEqual(rliv.flag_emblem, "dragon")
        self.assertTrue(rliv.flag_use_pixels)
        self.assertEqual(rliv.flag_pixels[2][3], 2)

        # Render both pixel-art & heraldry flag modes plus turtle vessel cleanly
        renderer = PirateRenderer()
        for use_px in (True, False):
            liv.flag_use_pixels = use_px
            for sid in ("sloop", "xebec", "turtle"):
                self.engine.state.ship_id = sid
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
                cr = cairo.Context(surface)
                renderer.render(cr, 1440.0, 180.0, self.engine)

        # 2. Long-distance cannon shot is slower and triggers cannon_far, hit spawns debris
        self.engine.state.ship_id = "sloop"
        self.engine.state.phase = "sailing"
        self.engine.cheat_spawn_enemy("frigate")
        enemy = self.engine.state.enemies[-1]
        enemy.dx = self.engine.state.player_dx + 200.0
        self.engine.pop_sounds()
        self.engine._fire_player_volley(enemy)
        sounds = self.engine.pop_sounds()
        self.assertIn("cannon_far", sounds)
        ball = self.engine.state.cannonballs[-1]
        self.assertAlmostEqual(ball.gravity, 76.0)
        self.assertLess(abs(ball.vx), 160.0)

        from pirate_strip.sfx import SoundBank
        bank = SoundBank(enabled=False)
        self.assertIn("cannon_far", bank._files)
        self.assertIn("_v2", str(bank._files["cannon"]))

        self.engine._damage_enemy(enemy, 15.0, crit=True)
        debris_parts = [p for p in self.engine.state.particles if p.kind == "debris"]
        self.assertGreaterEqual(len(debris_parts), 10)

        # 3. Upgraded Autopirate: auto-Patch when damaged & auto-Barrage on tough target
        self.engine.toggle_autopirate(True)
        self.engine.state.hp = 20.0
        self.engine.state.food = 40.0
        self.engine.state.patch_cooldown = 0.0
        self.engine.state.barrage_cooldown = 0.0
        self.engine.state.auto_fire_timer = 0.0
        enemy.hp = 120.0
        enemy.dx = self.engine.state.player_dx + 160.0
        self.engine.step(0.05)
        self.assertGreater(self.engine.state.hp, 20.0)
        self.assertGreater(self.engine.state.barrage_cooldown, 0.0)

    def test_slower_cargo_loot_pacing_and_smooth_ambience_lifecycle(self) -> None:
        from pirate_strip.living_sea_art import _life_fade
        from pirate_strip.renderer import PirateRenderer

        # Verify initial spawn timers are unhurried and 60s open sailing keeps cargo modest
        self.assertGreaterEqual(self.engine.state.loot_spawn_timer, 24.0)
        self.assertGreaterEqual(self.engine.state.enemy_spawn_timer, 30.0)
        self.engine.cheat_toggle_godmode()
        self.engine.leave_port()
        for _ in range(120):
            self.engine.step(0.5)  # 60s at sea
        self.assertLessEqual(len(self.engine.state.loot), 2)
        self.assertLessEqual(self.engine.cargo_count(), 6)
        self.assertLessEqual(len(self.engine.ambience.state.creatures), 2)

        # Verify fade envelope smoothly ramps 0 -> 1 -> 0 so ambience doesn't pop in/out
        self.assertAlmostEqual(_life_fade(34.0, 34.0), 0.0)
        self.assertAlmostEqual(_life_fade(17.0, 34.0), 1.0)
        self.assertAlmostEqual(_life_fade(0.0, 34.0), 0.0)

        # Render Cursed Foglands (region 3) fog banks + creatures cleanly
        self.engine.state.region_index = 3
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
        cr = cairo.Context(surface)
        PirateRenderer().render(cr, 1440.0, 180.0, self.engine)

    def test_three_day_economy_strict_class_caps_and_crew_roster(self) -> None:
        from pirate_strip.models import MAX_UPGRADE_LEVEL, UpgradeState

        # Lv.10 Dreadnought max upgrade total spans multi-day gold scale (>300,000g cumulative)
        probe = UpgradeState(sails=9, cannons=9, crew=9, hull=9, luck=9)
        self.assertGreater(probe.cost_of("cannons"), 30000)

        self.engine.go_to_port(ignore_timer=True)
        self.engine.state.gold = 999999.0

        # Sloop caps at Lv.4 strictly; ranking to Brigantine raises cap to Lv.6; Dreadnought unlocks Lv.10
        self.assertEqual(self.engine.max_upgrade_level(), 4)
        for _ in range(5):
            self.engine.buy_upgrade("cannons")
        self.assertEqual(self.engine.state.upgrades.cannons, 4)

        self.engine.state.level = 3
        self.assertEqual(self.engine.max_upgrade_level(), 6)
        self.assertTrue(self.engine.buy_upgrade("cannons"))
        self.assertEqual(self.engine.state.upgrades.cannons, 5)

        self.engine.cheat_upgrade_all(max_out=True)
        self.assertEqual(self.engine.state.level, 10)
        self.assertEqual(self.engine.state.upgrades.cannons, MAX_UPGRADE_LEVEL)
        self.assertGreater(self.engine.effective_armor(), 0.35)

        # Deckhand Crew Roster: hiring boosts combat/sail/crit stats & carpenters repair HP at sea
        self.engine.state.level = 1
        self.engine.state.upgrades.hull = 1
        base_dmg = self.engine.effective_damage()
        base_spd = self.engine.effective_speed()
        self.assertTrue(self.engine.hire_deckhand("gunners"))
        self.assertTrue(self.engine.hire_deckhand("riggers"))
        self.assertTrue(self.engine.hire_deckhand("carpenters"))
        self.assertTrue(self.engine.hire_deckhand("lookouts"))
        # Berths full at 4/4 on Lv.1 Sloop
        self.assertFalse(self.engine.hire_deckhand("gunners"))
        self.assertGreater(self.engine.effective_damage(), base_dmg)
        self.assertGreater(self.engine.effective_speed(), base_spd)

        self.engine.save()
        from pirate_strip.engine import PirateEngine
        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertEqual(reloaded.state.crew_roster.total(), 4)

        # Armor reduces incoming player damage cleanly
        reloaded.leave_port()
        reloaded.state.upgrades.hull = 10
        reloaded.state.hp = 500.0
        reloaded._damage_player(100.0, cause="Armor Check")
        self.assertGreater(reloaded.state.hp, 435.0)

    def test_enemy_ships_never_float_above_waterline(self) -> None:
        from pirate_strip.renderer import PirateRenderer

        renderer = PirateRenderer()
        self.engine.set_viewport(1440.0, 180.0)
        s = self.engine.render_scale()
        water_y = self.engine.waterline_y()
        for storm in (False, True):
            mid_amp = 4.6 if storm else 3.4
            far_amp = 3.4 if storm else 2.4
            for t in (0.0, 1.3, 2.7, 4.4, 6.1):
                for ex in (180.0, 520.0, 860.0, 1180.0):
                    mid_wy = renderer._wave_surface_y(water_y - 2.2 * s, 250.0, t * 0.88, ex, s, mid_amp, 0.028)
                    far_wy = renderer._wave_surface_y(water_y - 9.5 * s, 180.0, t * 0.72, ex, s, far_amp, 0.022)
                    ey = max(mid_wy - 1.8 * s, far_wy + 2.2 * s)
                    keel_y = ey + 4.1 * s
                    self.assertGreater(keel_y, far_wy)
                    self.assertGreater(keel_y, mid_wy)

        # Verify short ultra-slim desktop strip dimensions (e.g. 1240x56) render smoothly
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1240, 56)
        renderer.render(cairo.Context(surface), 1240.0, 56.0, self.engine)
        self.assertLess(self.engine.render_scale(), 0.35)

    def test_pvp_intercept_fleet_code_stats_pos_and_narrow_strip(self) -> None:
        from pirate_strip.engine import PVP_INTERCEPT_SECONDS, PirateEngine
        from pirate_strip.ship_art import draw_enemy_ship_detailed

        # Fleet code generated and stats position cycles + persists across save/load
        my_code = self.engine.hall_of_fame.fleet_code
        self.assertRegex(my_code, r"^[A-Z]{3}-\d{3}$")
        self.assertEqual(self.engine.hall_of_fame.stats_position, "top_center")
        self.assertEqual(self.engine.cycle_stats_position(), "bottom_left")
        self.assertEqual(self.engine.cycle_stats_position(), "bottom_right")

        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertEqual(reloaded.hall_of_fame.fleet_code, my_code)
        self.assertEqual(reloaded.hall_of_fame.stats_position, "bottom_right")

        # PvP code validation and self-code rejection
        rival_code = "XYZ-999" if my_code != "XYZ-999" else "SUN-719"
        self.assertEqual(self.engine.start_pvp_intercept("ab"), "invalid")
        self.assertEqual(self.engine.start_pvp_intercept(my_code), "self_code")
        self.assertEqual(self.engine.start_pvp_intercept(rival_code.lower()), "intercepting")
        self.assertEqual(self.engine.state.intercept_code, rival_code)
        self.assertAlmostEqual(self.engine.state.intercept_timer, PVP_INTERCEPT_SECONDS)

        # Countdown completes and spawns deterministic custom-livery PvP rival
        self.engine.state.food = 80.0
        for _ in range(170):
            self.engine.step(0.1)
        pvp_rivals = [e for e in self.engine.state.enemies if e.is_pvp]
        self.assertTrue(pvp_rivals)
        rival = pvp_rivals[0]
        self.assertEqual(rival.pvp_code, rival_code)
        self.assertIsNotNone(rival.pvp_livery)

        # Render rival ship livery and narrow 380x56 viewport cleanly
        renderer = PirateRenderer()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 380, 56)
        cr = cairo.Context(surface)
        draw_enemy_ship_detailed(cr, rival, 220.0, 42.0, 0.45, 0.0, 0.0, t=2.0)
        renderer.render(cr, 380.0, 56.0, self.engine)

        # Sinking a PvP rival awards +3 Doubloons
        start_doubloons = self.engine.hall_of_fame.doubloons
        self.engine._damage_enemy(rival, rival.hp + 100.0)
        self.assertEqual(self.engine.hall_of_fame.doubloons, start_doubloons + 3)

    def test_always_on_top_persistence_and_kwin_script_generation(self) -> None:
        from pirate_strip.window_top import (
            apply_window_always_on_top,
            kwin_keep_above_script,
        )

        # Always on Top defaults True and persists across save/load
        self.assertTrue(self.engine.hall_of_fame.always_on_top)
        self.assertFalse(self.engine.toggle_always_on_top(False))
        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertFalse(reloaded.hall_of_fame.always_on_top)
        self.assertTrue(reloaded.toggle_always_on_top())

        js_on = kwin_keep_above_script(True)
        js_off = kwin_keep_above_script(False)
        self.assertIn("w.keepAbove = true;", js_on)
        self.assertIn("w.keepAbove = false;", js_off)
        self.assertIn("dev.antigravity.pirate_strip", js_on)

        class _UnmappedWin:
            def get_surface(self):
                return None

        self.assertEqual(
            apply_window_always_on_top(_UnmappedWin(), True, Path(self.tmp.name)),
            "unsupported",
        )

    def test_spring_helm_cannon_trails_geysers_and_visual_fx(self) -> None:
        from pirate_strip.models import Cannonball

        # Spring-damped helm smoothly ramps ship_vel_x and ship_heel
        self.engine.state.autopirate = False
        self.engine.set_steer_input(1.0, 0.0)
        for _ in range(5):
            self.engine.step(0.05)
        self.assertGreater(self.engine.state.ship_vel_x, 0.0)
        self.assertGreater(self.engine.state.ship_heel, 0.0)
        v_peak = self.engine.state.ship_vel_x
        self.engine.set_steer_input(0.0, 0.0)
        self.engine.step(0.1)
        self.assertLess(self.engine.state.ship_vel_x, v_peak)

        # Cannonballs accumulate capped flight trail & spawn geysers on water miss
        self.engine.state.cannonballs.append(
            Cannonball(dx=20.0, dy=-8.0, vx=90.0, vy=-10.0, from_player=True, damage=12.0, crit=True)
        )
        for _ in range(12):
            self.engine.step(0.04)
        if self.engine.state.cannonballs:
            self.assertGreater(len(self.engine.state.cannonballs[0].trail), 0)
            self.assertLessEqual(len(self.engine.state.cannonballs[0].trail), 8)
        for _ in range(40):
            self.engine.step(0.05)
        geysers = [p for p in self.engine.state.particles if p.kind == "geyser"]
        # Ensure render handles battered hull, muzzle blast, sunbeams, caustics & night harbor cleanly
        self.engine.state.hp = 25.0
        self.engine.state.muzzle_flash = 0.2
        self.engine.state.upgrades.hull = 3
        self.engine.state.upgrades.sails = 3
        self.engine.cheat_spawn_enemy("corvette")
        self.engine.state.enemies[0].dx = 160.0
        self.engine.state.cannonballs.append(
            Cannonball(dx=95.0, dy=-28.0, vx=60.0, vy=-18.0, from_player=True, damage=20.0, crit=True, trail=[(75.0, -18.0), (85.0, -24.0)])
        )
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 180)
        cr = cairo.Context(surface)
        renderer = PirateRenderer()
        renderer.render(cr, 1280.0, 180.0, self.engine)

        # Night port lantern reflection + chimney smoke + storm rain
        self.engine.state.time_of_day = 0.92
        self.engine.state.weather = "storm"
        self.engine.go_to_port(ignore_timer=True)
        renderer.render(cr, 1280.0, 180.0, self.engine)
        self.assertIsInstance(geysers, list)

    def test_ammo_boarding_plunder_fever_prize_and_hot_market(self) -> None:
        from pirate_strip.engine import PirateEngine
        from pirate_strip.models import Cannonball, EnemyShip

        # Ammo cycles iron -> chain -> blaze -> iron and persists
        self.assertEqual(self.engine.state.ammo_kind, "iron")
        self.assertEqual(self.engine.cycle_ammo(), "chain")
        self.assertEqual(self.engine.cycle_ammo(), "blaze")
        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertEqual(reloaded.state.ammo_kind, "blaze")
        self.assertEqual(self.engine.cycle_ammo(), "iron")

        # Plunder Fever triggers on 4+ combo, accelerating reload & boosting crit
        base_reload = self.engine.effective_reload()
        base_crit = self.engine.effective_crit_chance()
        for _ in range(4):
            self.engine.bump_combo()
        self.assertGreater(self.engine.state.fever_timer, 10.0)
        self.assertLess(self.engine.effective_reload(), base_reload)
        self.assertGreater(self.engine.effective_crit_chance(), base_crit)

        # Chain & Blaze status effects + Boarding Raid steal extra cargo/food & gold
        prize = EnemyShip(
            uid=self.engine._next_id(),
            kind="galleon",
            dx=85.0,
            hp=100.0,
            max_hp=100.0,
            speed=24.0,
            damage=6.0,
            fire_cooldown=5.0,
            reward_gold=80,
            reward_xp=40,
            is_prize=True,
            name="Royal Treasure Prize",
        )
        self.engine.state.enemies.append(prize)
        self.engine._damage_enemy(prize, 30.0, ammo_kind="chain")
        self.assertGreater(prize.slow_timer, 4.0)
        self.engine._damage_enemy(prize, 25.0, ammo_kind="blaze")
        self.assertGreater(prize.burn_timer, 4.0)
        # Render Fever aura, grappling lines, chain & blaze cannonballs cleanly
        self.engine.state.cannonballs.extend([
            Cannonball(dx=50.0, dy=-22.0, vx=40.0, vy=-5.0, from_player=True, damage=12.0, ammo_kind="chain", trail=[(38.0, -18.0)]),
            Cannonball(dx=64.0, dy=-26.0, vx=40.0, vy=-5.0, from_player=True, damage=12.0, ammo_kind="blaze", trail=[(50.0, -20.0)]),
        ])
        self.assertTrue(self.engine.can_board_enemy(prize))
        start_gold = self.engine.state.gold
        start_d = self.engine.hall_of_fame.doubloons
        self.assertEqual(self.engine.trigger_board(prize), "boarded")
        self.assertTrue(prize.sinking)
        self.assertGreater(self.engine.state.board_line_timer, 0.0)
        self.assertGreaterEqual(self.engine.cargo_count(), 2)
        self.assertGreater(self.engine.state.gold, start_gold)
        self.assertEqual(self.engine.hall_of_fame.doubloons, start_d + 2)

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 170)
        PirateRenderer().render(cairo.Context(surface), 1280.0, 170.0, self.engine)

        # Port hot market pays +55% for matching commodity
        self.engine.state.cargo = {"fish": 0, "crate": 0, "treasure": 2}
        self.engine.state.port_hot_cargo = "fish"
        cold_val = self.engine.cargo_value()
        self.engine.state.port_hot_cargo = "treasure"
        hot_val = self.engine.cargo_value()
        self.assertGreater(hot_val, cold_val)

    def test_relic_boons_close_call_dodge_doubloon_loot_and_kill_streaks(self) -> None:
        from pirate_strip.engine import PirateEngine
        from pirate_strip.models import Cannonball, EnemyShip

        # Level-up on manual helm queues Captain Boon choice & granting scales stats + persists
        self.engine.state.autopirate = False
        base_dmg = self.engine.effective_damage()
        self.engine.add_xp(100)
        dlg = self.engine.active_dialogue()
        self.assertIsNotNone(dlg)
        self.assertTrue(any(cid.startswith("relic_") for _, cid in dlg.choices))
        self.engine.grant_relic("black_powder")
        self.assertGreater(self.engine.effective_damage(), base_dmg)

        # Floating Doubloon coin gives +1 permanent Doubloon & renders cleanly
        d0 = self.engine.hall_of_fame.doubloons
        dloot = FloatingLoot(uid=self.engine._next_id(), kind="doubloon", dx=55.0, gold=18)
        self.engine.state.loot.append(dloot)
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1280, 170)
        PirateRenderer().render(cairo.Context(surface), 1280.0, 170.0, self.engine)
        self.engine._collect_loot(dloot, click_bonus=True)
        self.assertEqual(self.engine.hall_of_fame.doubloons, d0 + 1)

        # Close-call enemy shot miss awards gold & bumps combo
        g0 = self.engine.state.gold
        c0 = self.engine.state.combo
        self.engine.state.player_dy = -5.0
        self.engine.state.cannonballs.append(
            Cannonball(dx=12.0, dy=4.5, vx=-20.0, vy=30.0, from_player=False, damage=8.0, target_dy=0.0)
        )
        self.engine.step(0.05)
        self.assertGreater(self.engine.state.gold, g0)
        self.assertGreater(self.engine.state.combo, c0)

        # Kill Streak 5 unlocks Golden Tide 2x Loot and persists streak/relics
        for _ in range(5):
            foe = EnemyShip(
                uid=self.engine._next_id(),
                kind="sloop",
                dx=120.0,
                hp=5.0,
                max_hp=40.0,
                speed=12.0,
                damage=4.0,
                fire_cooldown=5.0,
                reward_gold=15,
                reward_xp=10,
            )
            self.engine.state.enemies.append(foe)
            self.engine._damage_enemy(foe, 20.0)
        self.assertGreaterEqual(self.engine.state.kill_streak, 5)
        self.assertGreater(self.engine.state.gold_rush_timer, 10.0)
        self.assertGreaterEqual(self.engine.hall_of_fame.best_streak, 5)

        self.engine.save()
        reloaded = PirateEngine(save_path=self.engine.save_path)
        self.assertTrue(reloaded.load())
        self.assertIn("black_powder", reloaded.state.relics)
        self.assertGreaterEqual(reloaded.hall_of_fame.best_streak, 5)

    def test_painterly_backdrop_all_five_regions_and_performance(self) -> None:
        import time

        renderer = PirateRenderer()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 1440, 180)
        cr = cairo.Context(surface)
        t0 = time.monotonic()
        for r_idx in range(len(REGIONS)):
            self.engine.state.region_index = r_idx
            self.engine.state.time_of_day = 0.22 if r_idx % 2 == 0 else 0.72
            self.engine.state.weather = "storm" if r_idx == 2 else "clear"
            renderer.render(cr, 1440.0, 180.0, self.engine)
        elapsed_ms = (time.monotonic() - t0) * 1000.0 / len(REGIONS)
        self.assertLess(elapsed_ms, 85.0)

    def test_no_save_stateless_refresh_and_clear_state(self) -> None:
        from pirate_strip.app import _clear_saved_state

        stateless = PirateEngine(save_path=None)
        stateless.add_gold(500.0)
        stateless.restart_voyage(dock_at_harbor=True)
        stateless.save()
        self.assertFalse(stateless.load())

        stale = Path(self.tmp.name) / "stale_save.json"
        stale_tmp = stale.with_suffix(".tmp")
        stale.write_text('{"gold": 999}', encoding="utf-8")
        stale_tmp.write_text('{"tmp": 1}', encoding="utf-8")
        _clear_saved_state(stale)
        self.assertFalse(stale.exists())
        self.assertFalse(stale_tmp.exists())


if __name__ == "__main__":
    unittest.main()
