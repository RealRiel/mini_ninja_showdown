import os
import json
import pygame
import sys
import gif_pygame
from UI import UI
from background import Background
from player import Player
from items import BusterSwordUltimate, ChestManager
from enemies import EnemyManager


class GameManager:
    # holds all game settings, save data helpers, and text drawing methods
    BASE_WIDTH = 960
    BASE_HEIGHT = 540
    CHAR_BASE_DIR = "Characters"
    SAVE_FILE = "save_data.json"
    INTRO_MUSIC_FILE = "intro.ogg"
    MAIN_GAME_MUSIC_FILE = "main_game.ogg"
    DEATH_MUSIC_FILE = "death.ogg"
    VICTORY_MUSIC_FILE = "victory.ogg"
    KATANA_TRANSITION_FILE = "katana_transition.ogg"
    AIR_WOOSH_FILE = "air_woosh.ogg"
    INITIAL_SCROLL_SPEED = 2.0
    MAX_QUARTERS = 20

    RANK_ORDER = {"F": 0, "D": 1, "C": 2, "B": 3, "A": 4, "S": 5}
    RANK_COLORS = {
        "S": (255, 215, 65),
        "A": (110, 245, 145),
        "B": (95, 205, 255),
        "C": (245, 185, 85),
        "D": (200, 160, 140),
        "F": (225, 60, 60),
    }

    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        self.screen = pygame.display.set_mode((self.BASE_WIDTH, self.BASE_HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        pygame.display.set_caption("Mini Ninja Showdown")
        self.clock = pygame.time.Clock()
        self.is_fullscreen = False

        # load music state and transition sound effects
        self.current_music_track = ""
        self.katana_sfx = self.load_sound(self.KATANA_TRANSITION_FILE, volume=0.7)
        self.whoosh_sfx = self.load_sound(self.AIR_WOOSH_FILE, volume=0.7)
        self.whoosh_delay_timer = 0
        self.death_music_delay_timer = 0
        self.death_music_started = False

        # load intro gif and screen wipe animations
        self.intro_screen = gif_pygame.load("intro_screen_seamless_loop.gif")
        self.transition_right = gif_pygame.load("wipe_right_overlay.gif", loops=0)
        gif_pygame.transform.scale(self.intro_screen, (self.BASE_WIDTH, self.BASE_HEIGHT))
        gif_pygame.transform.scale(self.transition_right, (self.BASE_WIDTH, self.BASE_HEIGHT))

        self.transition_reveal = self.transition_right.copy()
        gif_pygame.transform.flip(self.transition_reveal, True, False)
        gif_pygame.transform.reverse(self.transition_reveal)

        # load game fonts
        font_path = "NormalFont.ttf"
        self.font_title = pygame.font.Font(font_path, 34)
        self.font_banner = pygame.font.Font(font_path, 26)
        self.font_rank = pygame.font.Font(font_path, 32)
        self.font_hud = pygame.font.Font(font_path, 16)
        self.font_controls = pygame.font.Font(font_path, 15)
        self.font_game_over = pygame.font.Font(font_path, 42)
        self.font_pause_title = pygame.font.Font(font_path, 36)
        self.font_pause_btn = pygame.font.Font(font_path, 20)
        self.font_restart = pygame.font.Font(font_path, 16)

        # pause menu buttons
        self.is_paused = False
        self.pause_selected_idx = 0
        self.pause_options = ["RESUME", "MAIN MENU", "QUIT"]
        self.pause_box_rect = pygame.Rect((self.BASE_WIDTH - 340) // 2, (self.BASE_HEIGHT - 310) // 2 + 12, 340, 310)
        self.pause_btn_rects = [
            pygame.Rect(self.pause_box_rect.centerx - 120, self.pause_box_rect.top + 96 + i * 64, 240, 48)
            for i in range(len(self.pause_options))
        ]

        # create game objects
        self.ui = self.create_ui()
        self.bg = Background("background.png", self.ui.game_area.width, self.ui.game_area.height, speed=self.INITIAL_SCROLL_SPEED)
        self.player = self.create_ninja_green()
        self.ultimate = self.create_ultimate()
        self.enemy_manager = EnemyManager()
        self.chest_manager = self.create_chest_manager()

        self.current_quarters = self.MAX_QUARTERS
        self.total_damage_taken = 0
        self.hurt_flash_alpha = 0
        self.end_overlay_alpha = 0
        self.end_overlay_timer = 0

        self.run_frames = 0
        self.best_time, self.best_rank = self.load_save_data()
        self.run_rank = "F"
        self.run_score = 0
        self.victory_saved = False

        self.game_state = "intro"
        self.next_state = None
        self.intro_timer = 0
        self.running = True

        self.play_music(self.INTRO_MUSIC_FILE, volume=0.6, loops=-1)

    # loads a sound effect file if it exists
    def load_sound(self, file_path, volume=0.7):
        if os.path.exists(file_path):
            try:
                snd = pygame.mixer.Sound(file_path)
                snd.set_volume(volume)
                return snd
            except pygame.error:
                return None
        return None

    # plays a loaded sound effect if it exists
    def play_sound(self, sound_obj):
        if sound_obj != None:
            sound_obj.play()

    # plays a background music track (supports optional fade-in)
    def play_music(self, track_path, volume=0.55, loops=-1, fade_ms=0):
        if os.path.exists(track_path) and self.current_music_track != track_path:
            try:
                pygame.mixer.music.load(track_path)
                pygame.mixer.music.set_volume(volume)
                pygame.mixer.music.play(loops, fade_ms=fade_ms)
                self.current_music_track = track_path
            except pygame.error:
                self.current_music_track = ""

    # fades out whichever music track is currently playing
    def stop_music(self, fade_ms=450):
        if self.current_music_track != "":
            pygame.mixer.music.fadeout(fade_ms)
            self.current_music_track = ""

    # finds a character file inside the Characters folder
    def char_path(self, rel_path):
        joined = os.path.join(self.CHAR_BASE_DIR, rel_path)
        return joined if os.path.exists(joined) else rel_path

    # builds a fresh UI bar
    def create_ui(self):
        return UI(
            screen_width=self.BASE_WIDTH,
            screen_height=self.BASE_HEIGHT,
            top_bar_height=84,
            border_thickness=10,
            portrait_path=self.char_path(os.path.join("NinjaGreen", "Faceset.png")),
            sword_icon_path=r"Icons\bustersword.png",
            shuriken_icon_path=r"Icons\Shuriken_Icon.png",
            cut_icon_path=r"Icons\Cut.png",
            heart_path=r"Icons\Heart.png",
        )

    # spawns Ninja Green in the center of the play area
    def create_ninja_green(self):
        return Player(
            idle_path=self.char_path(os.path.join("NinjaGreen", "Idle.png")),
            walk_path=self.char_path(os.path.join("NinjaGreen", "Walk.png")),
            attack_path=self.char_path(os.path.join("NinjaGreen", "Attack.png")),
            katana_path=self.char_path(os.path.join("NinjaGreen", "Katana.png")),
            hit_path=self.char_path(os.path.join("NinjaGreen", "Hit.png")),
            dead_path=self.char_path(os.path.join("NinjaGreen", "Dead.png")),
            slash_path=r"Effects\slash.png",
            shuriken_path=self.char_path(os.path.join("NinjaGreen", "Shuriken.png")),
            center_x=self.ui.game_area.centerx,
            center_y=self.ui.game_area.centery,
        )

    # creates a locked ultimate sword for the start of a run
    def create_ultimate(self):
        ult = BusterSwordUltimate(
            sword_path=r"Icons\bustersword.png",
            explosion_path=r"Effects\explosion.png",
        )
        ult.unlocked = False
        ult.cooldown_timer = 0
        return ult

    # creates a fresh chest spawner
    def create_chest_manager(self):
        return ChestManager(
            small_chest_path=r"Icons\LittleTreasureChest.png",
            big_chest_path=r"Icons\BigTreasureChest.png",
            shuriken_icon_path=r"Icons\Shuriken_Icon.png",
            cut_icon_path=r"Icons\Cut.png",
            sword_icon_path=r"Icons\bustersword.png",
            heart_path=r"Icons\Heart.png",
        )

    # calculates F through S grade based on time, remaining HP, and hits taken
    def calculate_rank(self, is_victory, clear_seconds):
        if is_victory == False:
            return "F", 0

        overtime = max(0.0, clear_seconds - 40.0)
        time_pts = max(0.0, 70.0 - (overtime * 2.0))

        hp_ratio = max(0.0, min(1.0, self.current_quarters / float(max(1, self.MAX_QUARTERS))))
        hp_pts = hp_ratio * 15.0
        damage_pts = max(0.0, 15.0 - (self.total_damage_taken * 0.75))
        flawless_bonus = 5.0 if self.total_damage_taken == 0 else 0.0

        total_score = int(round(time_pts + hp_pts + damage_pts + flawless_bonus))

        if total_score >= 90:
            grade = "S"
        elif total_score >= 78:
            grade = "A"
        elif total_score >= 64:
            grade = "B"
        elif total_score >= 50:
            grade = "C"
        else:
            grade = "D"

        return grade, total_score

    # reads the saved best time and rank from json
    def load_save_data(self):
        if os.path.exists(self.SAVE_FILE):
            try:
                with open(self.SAVE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    val = data.get("best_time", None)
                    best_t = float(val) if (val != None and float(val) > 0) else None
                    rank = data.get("best_rank", None)
                    best_r = rank if rank in self.RANK_ORDER else None
                    return best_t, best_r
            except (OSError, ValueError, TypeError):
                return None, None
        return None, None

    # writes the new fastest time and highest rank to json when the player wins
    def save_victory_data(self, run_seconds, run_rank):
        new_best_time = run_seconds if (self.best_time == None or self.best_time <= 0) else min(self.best_time, run_seconds)

        if self.best_rank == None or self.RANK_ORDER.get(run_rank, 0) > self.RANK_ORDER.get(self.best_rank, 0):
            new_best_rank = run_rank
        else:
            new_best_rank = self.best_rank

        try:
            with open(self.SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "best_time": round(new_best_time, 2),
                        "best_rank": new_best_rank,
                        "last_victory_time": round(run_seconds, 2),
                        "last_victory_rank": run_rank,
                    },
                    f,
                    indent=2,
                )
        except OSError:
            pass
        return new_best_time, new_best_rank

    # formats seconds into MM:SS.s text
    def format_time(self, seconds):
        if seconds == None:
            return "--:--.-"
        mins = int(seconds) // 60
        secs = seconds % 60
        return f"{mins:02d}:{secs:04.1f}"

    # draws text with a black pixel outline so it is easy to read
    def draw_outlined_text(self, font, text, color, x, y, thickness=2, center=False):
        text_surf = font.render(text, True, color)
        rect = text_surf.get_rect(center=(x, y)) if center else text_surf.get_rect(topleft=(x, y))
        outline_surf = font.render(text, True, (0, 0, 0))
        for ox in range(-thickness, thickness + 1):
            for oy in range(-thickness, thickness + 1):
                if ox != 0 or oy != 0:
                    self.screen.blit(outline_surf, (rect.x + ox, rect.y + oy))
        self.screen.blit(text_surf, rect.topleft)
        return rect

    # draws the controls box during the 7 seconds before stage 1 starts
    def draw_controls_guide(self):
        area = self.ui.game_area
        panel_w, panel_h = 580, 114
        panel_rect = pygame.Rect(area.centerx - panel_w // 2, area.top + 38, panel_w, panel_h)
        panel_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel_surf.fill((12, 14, 22, 175))
        self.screen.blit(panel_surf, panel_rect.topleft)
        pygame.draw.rect(self.screen, (255, 215, 65), panel_rect, 2, border_radius=8)

        self.draw_outlined_text(self.font_hud, "CONTROLS", (255, 215, 65), panel_rect.centerx, panel_rect.top + 18, thickness=2, center=True)
        self.draw_outlined_text(self.font_controls, "WASD / ARROWS: MOVE   |   LEFT CLICK: KATANA SLASH", (240, 244, 250), panel_rect.centerx, panel_rect.top + 46, thickness=2, center=True)
        self.draw_outlined_text(self.font_controls, "RIGHT CLICK: THROW SHURIKEN   |   SPACE: DASH   |   E: ULTIMATE", (135, 235, 255), panel_rect.centerx, panel_rect.top + 72, thickness=2, center=True)
        self.draw_outlined_text(self.font_controls, "OPEN CHESTS FOR AMMO, SLASH UPGRADE, HEARTS & ULTIMATE", (125, 245, 145), panel_rect.centerx, panel_rect.top + 96, thickness=2, center=True)

    # starts the screen wipe transition between menus and plays katana_transition.ogg
    def start_wipe(self, target_state):
        if self.next_state == None:
            self.transition_right.reset()
            self.next_state = target_state
            self.play_sound(self.katana_sfx)
            self.stop_music(fade_ms=400)

    # resets all player stats, enemies, chests, and timers for a new game
    def reset_game_session(self):
        self.current_quarters = self.MAX_QUARTERS
        self.total_damage_taken = 0
        self.hurt_flash_alpha = 0
        self.is_paused = False
        self.pause_selected_idx = 0
        self.run_frames = 0
        self.run_rank = "F"
        self.run_score = 0
        self.victory_saved = False
        self.death_music_delay_timer = 0
        self.death_music_started = False

        self.ui = self.create_ui()
        self.player = self.create_ninja_green()
        self.ultimate = self.create_ultimate()
        self.enemy_manager.clear()
        self.chest_manager = self.create_chest_manager()
        self.bg.speed = self.INITIAL_SCROLL_SPEED
        self.end_overlay_alpha = 0
        self.end_overlay_timer = 0

    # saves the victory time and rank once when stage 3 is cleared
    def record_victory_run(self):
        if self.victory_saved == False and self.run_frames > 0:
            clear_secs = self.run_frames / 60.0
            self.run_rank, self.run_score = self.calculate_rank(True, clear_secs)
            self.best_time, self.best_rank = self.save_victory_data(clear_secs, self.run_rank)
            self.victory_saved = True

    # handles clicking or pressing enter on pause menu buttons
    def execute_pause_option(self, option_idx):
        choice = self.pause_options[option_idx]
        if choice == "RESUME":
            self.is_paused = False
        elif choice == "MAIN MENU":
            self.is_paused = False
            self.start_wipe("intro")
        elif choice == "QUIT":
            self.running = False

    # processes keyboard and mouse events
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                self.is_fullscreen = (self.is_fullscreen == False)
                flags = (pygame.SCALED | pygame.FULLSCREEN) if self.is_fullscreen else (pygame.SCALED | pygame.RESIZABLE)
                self.screen = pygame.display.set_mode((self.BASE_WIDTH, self.BASE_HEIGHT), flags)

            elif self.next_state != None:
                pass

            elif self.game_state == "intro":
                if (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE)) or \
                   (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
                    self.reset_game_session()
                    self.start_wipe("playing")

            elif self.game_state == "playing":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.is_paused = (self.is_paused == False)
                    self.pause_selected_idx = 0

                elif self.is_paused:
                    if event.type == pygame.KEYDOWN:
                        if event.key in (pygame.K_w, pygame.K_UP):
                            self.pause_selected_idx = (self.pause_selected_idx - 1) % len(self.pause_options)
                        elif event.key in (pygame.K_s, pygame.K_DOWN):
                            self.pause_selected_idx = (self.pause_selected_idx + 1) % len(self.pause_options)
                        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            self.execute_pause_option(self.pause_selected_idx)
                    elif event.type == pygame.MOUSEMOTION:
                        for idx, rect in enumerate(self.pause_btn_rects):
                            if rect.collidepoint(event.pos):
                                self.pause_selected_idx = idx
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        for idx, rect in enumerate(self.pause_btn_rects):
                            if rect.collidepoint(event.pos):
                                self.execute_pause_option(idx)

                else:
                    run_finished = (self.player.is_dead or self.enemy_manager.all_stages_cleared) and self.bg.speed == 0
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_r and run_finished:
                            self.reset_game_session()
                            self.start_wipe("intro")
                        elif self.player.is_dead == False and self.enemy_manager.all_stages_cleared == False:
                            if event.key == pygame.K_SPACE:
                                self.player.dash()
                            elif event.key == pygame.K_e:
                                self.ultimate.trigger(self.player.center_x, self.player.center_y, self.ui.game_area)
                            elif event.key == pygame.K_h and self.current_quarters > 0:
                                self.current_quarters -= 1
                                self.total_damage_taken += 1
                                self.hurt_flash_alpha = 240
                                if self.current_quarters == 0:
                                    self.player.die()
                                else:
                                    self.player.take_damage()

                    elif event.type == pygame.MOUSEBUTTONDOWN:
                        if self.player.is_dead == False and self.enemy_manager.all_stages_cleared == False and self.ui.game_area.collidepoint(event.pos):
                            if event.button == 1:
                                self.player.attack()
                            elif event.button == 3:
                                self.player.throw_shuriken(*event.pos)

    # updates active gameplay objects each frame
    def update_gameplay(self):
        if self.next_state != None or self.is_paused:
            return

        self.player.update_direction_to_mouse(pygame.mouse.get_pos())

        road_top = self.ui.game_area.y + self.bg.path_top
        road_bottom = self.ui.game_area.y + self.bg.path_bottom

        self.player.handle_input(pygame.key.get_pressed(), self.ui.game_area, self.bg.speed, road_top, road_bottom)
        self.bg.update()
        self.player.update(self.ui.game_area)
        self.enemy_manager.update(self.ui.game_area, self.bg.speed, road_top, road_bottom, (self.player.center_x, self.player.center_y))
        self.ultimate.update()

        if self.player.is_dead:
            self.bg.decelerate_to_stop()
            # fade out main_game.ogg right away, wait 1 second, then fade into death.ogg
            if self.death_music_started == False:
                self.stop_music(fade_ms=800)
                self.death_music_delay_timer = 60
                self.death_music_started = True
            elif self.death_music_delay_timer > 0:
                self.death_music_delay_timer -= 1
                if self.death_music_delay_timer == 0:
                    self.play_music(self.DEATH_MUSIC_FILE, volume=0.6, loops=0, fade_ms=800)
        elif self.enemy_manager.all_stages_cleared:
            self.bg.decelerate_to_stop()
            self.play_music(self.VICTORY_MUSIC_FILE, volume=0.6, loops=0)
            self.record_victory_run()
        elif self.enemy_manager.current_stage > 0:
            self.run_frames += 1

        if self.player.is_dead == False and self.enemy_manager.all_stages_cleared == False:
            self.current_quarters = self.chest_manager.update(
                self.bg.speed, self.ui.game_area, self.player, self.ultimate,
                self.current_quarters, self.MAX_QUARTERS, road_top, road_bottom
            )
            self.enemy_manager.apply_player_combat(self.player, self.ultimate)

            spike_dmg = self.enemy_manager.check_player_damage(self.player)
            if spike_dmg > 0 and self.current_quarters > 0:
                actual_dmg = min(self.current_quarters, spike_dmg)
                self.current_quarters -= actual_dmg
                self.total_damage_taken += actual_dmg
                self.hurt_flash_alpha = 240
                if self.current_quarters == 0:
                    self.player.die()
                else:
                    self.player.take_damage()
        else:
            for c in self.chest_manager.chests[:]:
                c.update(self.bg.speed, self.ui.game_area)
                if c.finished:
                    self.chest_manager.chests.remove(c)

    # draws the active game world, HUD, and pause or victory screens
    def draw_gameplay(self):
        self.screen.set_clip(self.ui.game_area)
        shake_x, shake_y = self.ultimate.shake_offset if self.is_paused == False else (0, 0)

        self.bg.draw(self.screen, self.ui.game_area.x + shake_x, self.ui.game_area.y + shake_y)
        self.chest_manager.draw(self.screen, shake_x, shake_y)

        player_feet_y = self.player.center_y + (self.player.sprite_h * 0.42)
        self.enemy_manager.draw_back(self.screen, player_feet_y, shake_x, shake_y)
        self.player.draw(self.screen, shake_x, shake_y)
        self.enemy_manager.draw_front(self.screen, player_feet_y, shake_x, shake_y)
        self.ultimate.draw(self.screen, shake_x, shake_y)

        if self.enemy_manager.current_stage == 0 and self.player.is_dead == False:
            self.draw_controls_guide()

        if self.enemy_manager.stage_banner_timer > 0 and self.enemy_manager.all_stages_cleared == False:
            self.draw_outlined_text(
                self.font_banner,
                self.enemy_manager.stage_banner_text,
                (255, 220, 75),
                self.ui.game_area.centerx,
                self.ui.game_area.top + 64,
                thickness=3,
                center=True,
            )

        if self.hurt_flash_alpha > 0:
            flash = pygame.Surface(self.ui.game_area.size, pygame.SRCALPHA)
            pygame.draw.rect(flash, (230, 25, 25, int(self.hurt_flash_alpha)), flash.get_rect(), 16)
            self.screen.blit(flash, self.ui.game_area.topleft)
            if self.is_paused == False:
                self.hurt_flash_alpha = max(0, self.hurt_flash_alpha - 14)

        current_seconds = self.run_frames / 60.0

        # victory or game over overlay
        if (self.player.is_dead or self.enemy_manager.all_stages_cleared) and self.bg.speed == 0:
            if self.is_paused == False:
                self.end_overlay_timer += 1
                self.end_overlay_alpha = min(190, self.end_overlay_alpha + 4)
            overlay = pygame.Surface(self.ui.game_area.size, pygame.SRCALPHA)
            overlay.fill((10, 10, 15, int(self.end_overlay_alpha)))
            self.screen.blit(overlay, self.ui.game_area.topleft)
            if self.end_overlay_alpha >= 120:
                is_victory = self.enemy_manager.all_stages_cleared and self.player.is_dead == False
                header_txt = "VICTORY!" if is_victory else "GAME OVER"
                header_col = (110, 245, 145) if is_victory else (220, 45, 45)
                display_grade = self.run_rank if is_victory else "F"
                grade_col = self.RANK_COLORS[display_grade]

                self.draw_outlined_text(self.font_game_over, header_txt, header_col, self.ui.game_area.centerx, self.ui.game_area.centery - 40, thickness=3, center=True)

                rank_line = f"RANK: {display_grade}"
                rank_w, rank_h = self.font_rank.size(rank_line)
                self.draw_outlined_text(
                    self.font_rank,
                    rank_line,
                    grade_col,
                    self.ui.game_area.right - rank_w - 28,
                    self.ui.game_area.centery - rank_h // 2,
                    thickness=3,
                )

                self.draw_outlined_text(self.font_hud, f"CLEAR TIME: {self.format_time(current_seconds)}   |   BEST: {self.format_time(self.best_time)}", (255, 215, 65), self.ui.game_area.centerx, self.ui.game_area.centery + 5, center=True)
                if (self.end_overlay_timer // 30) % 2 == 0:
                    self.draw_outlined_text(self.font_restart, "PRESS 'R' TO RESTART", (230, 230, 230), self.ui.game_area.centerx, self.ui.game_area.centery + 42, center=True)

        self.screen.set_clip(None)
        self.ui.draw(
            self.screen,
            current_quarters=self.current_quarters,
            max_quarters=self.MAX_QUARTERS,
            level_progress=self.enemy_manager.overall_progress,
            ultimate_progress=self.ultimate.progress,
            ultimate_ready=self.ultimate.is_ready,
            ultimate_unlocked=self.ultimate.unlocked,
            cooldown_frames=self.ultimate.cooldown_timer,
            shurikens_count=self.player.shuriken_ammo,
            has_slash=self.player.has_slash_skill,
        )

        if self.enemy_manager.all_stages_cleared:
            stage_label = "CLEARED!"
        elif self.enemy_manager.current_stage == 0:
            stage_label = "GET READY!"
        else:
            stage_label = f"STAGE {self.enemy_manager.current_stage}/3"

        best_rank_tag = f" ({self.best_rank})" if self.best_rank != None else ""
        time_label = f"TIME: {self.format_time(current_seconds)}"
        best_label = f"BEST: {self.format_time(self.best_time)}{best_rank_tag}"
        self.draw_outlined_text(self.font_hud, stage_label, (110, 245, 145), self.ui.game_area.left + 18, self.ui.game_area.top + 12)
        self.draw_outlined_text(self.font_hud, time_label, (255, 255, 255), self.ui.game_area.right - self.font_hud.size(time_label)[0] - 18, self.ui.game_area.top + 12)
        self.draw_outlined_text(self.font_hud, best_label, (255, 215, 65), self.ui.game_area.right - self.font_hud.size(best_label)[0] - 18, self.ui.game_area.top + 34)

        if self.is_paused:
            dim = pygame.Surface((self.BASE_WIDTH, self.BASE_HEIGHT), pygame.SRCALPHA)
            dim.fill((8, 10, 16, 175))
            self.screen.blit(dim, (0, 0))

            pygame.draw.rect(self.screen, (22, 26, 38), self.pause_box_rect, border_radius=10)
            pygame.draw.rect(self.screen, (255, 215, 65), self.pause_box_rect, 3, border_radius=10)
            self.draw_outlined_text(self.font_pause_title, "PAUSED", (255, 215, 65), self.pause_box_rect.centerx, self.pause_box_rect.top + 48, thickness=3, center=True)

            for idx, label in enumerate(self.pause_options):
                btn_rect = self.pause_btn_rects[idx]
                sel = (idx == self.pause_selected_idx)
                bg_col = (65, 24, 28) if (label == "QUIT" and sel) else ((38, 48, 68) if sel else (28, 33, 46))
                bd_col = (235, 75, 75) if (label == "QUIT" and sel) else ((255, 215, 65) if sel else (95, 105, 125))
                tx_col = (255, 115, 115) if (label == "QUIT" and sel) else ((255, 215, 65) if sel else (225, 230, 240))
                pygame.draw.rect(self.screen, bg_col, btn_rect, border_radius=7)
                pygame.draw.rect(self.screen, bd_col, btn_rect, 3 if sel else 2, border_radius=7)
                self.draw_outlined_text(self.font_pause_btn, label, tx_col, btn_rect.centerx, btn_rect.centery, center=True)

    # main 60 FPS game loop
    def run(self):
        self.transition_reveal.reset()
        self.whoosh_delay_timer = 30
        while self.running:
            self.clock.tick(60)
            self.handle_events()

            if self.whoosh_delay_timer > 0:
                self.whoosh_delay_timer -= 1
                if self.whoosh_delay_timer == 0:
                    self.play_sound(self.whoosh_sfx)

            if self.game_state == "intro":
                self.intro_timer += 1
                self.intro_screen.render(self.screen, (0, 0))
                title_rect = self.draw_outlined_text(self.font_title, "Mini Ninja Showdown", (255, 215, 65), 36, self.BASE_HEIGHT - 185, thickness=3)
                best_rank_suffix = f" ({self.best_rank})" if self.best_rank != None else ""
                self.draw_outlined_text(self.font_hud, f"BEST TIME: {self.format_time(self.best_time)}{best_rank_suffix}", (110, 240, 130), 36, title_rect.bottom + 10)
                if (self.intro_timer // 30) % 2 == 0:
                    self.draw_outlined_text(self.font_restart, "PRESS ENTER OR CLICK TO START", (255, 255, 255), 36, title_rect.bottom + 38)

            elif self.game_state == "playing":
                self.update_gameplay()
                self.draw_gameplay()

            if self.transition_reveal.ended == False:
                self.transition_reveal.render(self.screen, (0, 0))

            if self.next_state != None:
                self.transition_right.render(self.screen, (0, 0))
                if self.transition_right.ended:
                    if self.next_state == "intro":
                        self.reset_game_session()
                        self.intro_timer = 0
                        self.play_music(self.INTRO_MUSIC_FILE, volume=0.6, loops=-1)
                    elif self.next_state == "playing":
                        self.play_music(self.MAIN_GAME_MUSIC_FILE, volume=0.5, loops=-1)
                    self.game_state = self.next_state
                    self.next_state = None
                    self.transition_reveal.reset()
                    self.whoosh_delay_timer = 30

            pygame.display.flip()

        pygame.mixer.music.stop()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = GameManager()
    game.run()