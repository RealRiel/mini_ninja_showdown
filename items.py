import pygame
import random


class ItemSheetLoader:
    # slices horizontal sprite sheets for chests and explosions
    @staticmethod
    def load_strip_frames(sheet_path, num_frames, scale=1.0):
        sheet = pygame.image.load(sheet_path).convert_alpha()
        frame_w = sheet.get_width() // num_frames
        frame_h = sheet.get_height()
        frames = []
        for i in range(num_frames):
            sub = sheet.subsurface(pygame.Rect(i * frame_w, 0, frame_w, frame_h))
            if scale != 1.0:
                sub = pygame.transform.scale(sub, (int(frame_w * scale), int(frame_h * scale)))
            frames.append(sub)
        return frames


class Chest:
    # represents a single treasure chest on the ground and its floating reward popup
    def __init__(self, x, y, chest_frames, drop_type, icon_surf, label, color, amount):
        self.x = float(x)
        self.y = float(y)
        self.frames = chest_frames
        self.drop_type = drop_type
        self.icon_surf = icon_surf
        self.granted_amount = amount

        self.opened = False
        self.finished = False
        self.w, self.h = self.frames[0].get_size()
        self.pop_offset_y = 0.0
        self.pop_alpha = 255

        pygame.font.init()
        self.font = pygame.font.SysFont("consolas", 13, bold=True)
        self.text_surf = self.font.render(label, True, color)

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.w / 2), int(self.y - self.h / 2), self.w, self.h)

    # changes the popup icon and text if the loot changes when opened
    def set_popup(self, icon_surf, label, color):
        self.icon_surf = icon_surf
        self.text_surf = self.font.render(label, True, color)

    # opens the chest once and returns what item is inside
    def open(self):
        if self.opened == False:
            self.opened = True
            return self.drop_type, self.granted_amount
        return None, 0

    # scrolls the chest with the road and fades out the floating text after opening
    def update(self, scroll_speed, game_area):
        self.x -= scroll_speed
        if self.opened:
            self.pop_offset_y += 1.4
            self.pop_alpha = max(0, self.pop_alpha - 4)
            if self.pop_alpha <= 0:
                self.finished = True
        if self.x < game_area.left - 60:
            self.finished = True

    # draws the closed or open chest and its floating item popup
    def draw(self, surface, offset_x=0, offset_y=0):
        frame = self.frames[1] if self.opened else self.frames[0]
        surface.blit(frame, frame.get_rect(center=(int(self.x + offset_x), int(self.y + offset_y))))

        if self.opened and self.pop_alpha > 0:
            float_y = self.y - self.h // 2 - self.pop_offset_y
            if self.icon_surf != None:
                faded_icon = self.icon_surf.copy()
                faded_icon.set_alpha(int(self.pop_alpha))
                surface.blit(faded_icon, faded_icon.get_rect(center=(int(self.x - 14 + offset_x), int(float_y + offset_y))))

            faded_text = self.text_surf.copy()
            faded_text.set_alpha(int(self.pop_alpha))
            surface.blit(faded_text, faded_text.get_rect(midleft=(int(self.x + 6 + offset_x), int(float_y + offset_y))))


class ChestManager:
    # spawns small and big chests over time and checks if the player touches them
    def __init__(self, small_chest_path, big_chest_path, shuriken_icon_path, cut_icon_path, sword_icon_path, heart_path):
        self.small_frames = ItemSheetLoader.load_strip_frames(small_chest_path, num_frames=2, scale=2.0)
        self.big_frames = ItemSheetLoader.load_strip_frames(big_chest_path, num_frames=2, scale=2.2)

        self.shuriken_icon = pygame.transform.smoothscale(pygame.image.load(shuriken_icon_path).convert_alpha(), (22, 22))
        self.cut_icon = pygame.transform.smoothscale(pygame.image.load(cut_icon_path).convert_alpha(), (22, 22))

        raw_sword = pygame.transform.rotate(pygame.image.load(sword_icon_path).convert_alpha(), -45)
        self.sword_icon = pygame.transform.smoothscale(raw_sword, (22, 22))

        heart_sheet = pygame.image.load(heart_path).convert_alpha()
        fw, fh = heart_sheet.get_width() // 5, heart_sheet.get_height()
        sub_full = heart_sheet.subsurface(pygame.Rect(4 * fw, 0, fw, fh))
        self.heart_icon = pygame.transform.scale(sub_full, (int(fw * 1.5), int(fh * 1.5)))

        self.chests = []
        self.small_timer = random.randint(140, 240)
        self.big_timer = random.randint(720, 1200)

    # picks random loot for a small chest
    def _create_small_chest(self, x, y, player):
        if player.has_slash_skill == False and random.random() < 0.30:
            return Chest(x, y, self.small_frames, "cut", self.cut_icon, "SLASH UNLOCKED!", (120, 255, 140), 1)
        if random.random() < 0.06:
            return Chest(x, y, self.small_frames, "heal", self.heart_icon, "+1 HEART", (255, 100, 100), 4)
        ammo = random.choice([6, 9, 12, 15])
        return Chest(x, y, self.small_frames, "shuriken", self.shuriken_icon, f"+{ammo}", (255, 235, 80), ammo)

    # picks loot for a big chest (always gives health once ultimate is unlocked)
    def _create_big_chest(self, x, y, ultimate_unlocked):
        if ultimate_unlocked:
            return Chest(x, y, self.big_frames, "heal", self.heart_icon, "+2.5 HEARTS", (255, 85, 85), 10)
        if random.random() < 0.85:
            return Chest(x, y, self.big_frames, "ultimate", self.sword_icon, "ULTIMATE UNLOCKED!", (80, 230, 255), 1)
        if random.random() < 0.12:
            return Chest(x, y, self.big_frames, "heal", self.heart_icon, "+2.5 HEARTS", (255, 85, 85), 10)
        ammo = random.choice([20, 25, 30])
        return Chest(x, y, self.big_frames, "shuriken", self.shuriken_icon, f"+{ammo}", (255, 235, 80), ammo)

    # spawns new chests and collects rewards when the player walks over them
    def update(self, scroll_speed, game_area, player, ultimate, current_quarters, max_quarters, path_top=None, path_bottom=None):
        top_bound = path_top if path_top != None else (game_area.top + int(game_area.height * 0.42))
        bot_bound = path_bottom if path_bottom != None else (game_area.top + int(game_area.height * 0.76))

        self.small_timer -= 1
        if self.small_timer <= 0:
            self.chests.append(self._create_small_chest(game_area.right + 40, random.randint(top_bound, bot_bound), player))
            self.small_timer = random.randint(140, 240)

        self.big_timer -= 1
        if self.big_timer <= 0:
            self.chests.append(self._create_big_chest(game_area.right + 50, random.randint(top_bound, bot_bound), ultimate.unlocked))
            self.big_timer = random.randint(720, 1200)

        s = int(14 * player.scale_factor)
        player_hitbox = pygame.Rect(int(player.center_x - s), int(player.center_y - s), s * 2, s * 2)
        new_quarters = current_quarters

        for chest in self.chests[:]:
            chest.update(scroll_speed, game_area)
            if chest.opened == False and chest.rect.colliderect(player_hitbox):
                drop_type, amount = chest.open()

                # make sure big chests only give health after ultimate is unlocked
                if chest.frames == self.big_frames and ultimate.unlocked:
                    drop_type, amount = "heal", 10
                    chest.set_popup(self.heart_icon, "+2.5 HEARTS", (255, 85, 85))

                if drop_type == "shuriken":
                    player.shuriken_ammo += amount
                elif drop_type == "cut":
                    player.has_slash_skill = True
                elif drop_type == "heal":
                    new_quarters = min(max_quarters, new_quarters + amount)
                elif drop_type == "ultimate":
                    ultimate.unlock()

            if chest.finished:
                self.chests.remove(chest)

        return new_quarters

    # draws all chests currently on screen
    def draw(self, surface, offset_x=0, offset_y=0):
        for chest in self.chests:
            chest.draw(surface, offset_x, offset_y)


class BusterSwordUltimate:
    # controls the giant sword slam attack and chain of explosions
    def __init__(self, sword_path, explosion_path, sword_scale=0.45, explosion_scale=4.2, cooldown_frames=1200):
        raw_img = pygame.image.load(sword_path).convert_alpha()
        w, h = raw_img.get_size()
        self.orig_image_right = pygame.transform.smoothscale(raw_img, (int(w * sword_scale), int(h * sword_scale)))
        self.orig_image_left = pygame.transform.flip(self.orig_image_right, True, False)

        self.w, self.h = self.orig_image_right.get_size()
        self.pivot_local = pygame.math.Vector2(self.w / 2, self.h * 0.94)

        self.explosion_frames_right = ItemSheetLoader.load_strip_frames(explosion_path, num_frames=9, scale=explosion_scale)
        self.explosion_frames_left = [pygame.transform.flip(f, True, False) for f in self.explosion_frames_right]

        self.explosions = []
        self.chain_pending = []
        self.active = False
        self.phase = "idle"
        self.timer = 0

        self.pivot_x = 0
        self.pivot_y = 0
        self.start_pivot_y = 0
        self.target_pivot_y = 0
        self.alpha = 0
        self.angle = 0.0
        self.direction = 1

        self.shake_offset = [0, 0]
        self.shake_trauma = 0.0
        self.unlocked = False
        self.cooldown_max = cooldown_frames
        self.cooldown_timer = 0

    # unlocks the ultimate when picked up from a big chest
    def unlock(self):
        self.unlocked = True
        self.cooldown_timer = 0

    @property
    def is_ready(self):
        return self.unlocked and self.active == False and self.cooldown_timer <= 0

    @property
    def progress(self):
        if self.unlocked == False:
            return 0.0
        return max(0.0, min(1.0, 1.0 - (self.cooldown_timer / max(1, self.cooldown_max))))

    # starts the sword animation if the cooldown is finished
    def trigger(self, player_center_x, player_center_y, game_area):
        if self.is_ready == False:
            return False

        self.active = True
        self.phase = "fade_in"
        self.timer = 0
        self.alpha = 0
        self.angle = 0.0
        self.explosions.clear()
        self.chain_pending.clear()
        self.cooldown_timer = self.cooldown_max
        self.game_area = game_area

        self.direction = -1 if player_center_x > game_area.centerx else 1
        self.pivot_x = player_center_x
        self.start_pivot_y = player_center_y - 80
        self.pivot_y = self.start_pivot_y
        self.target_pivot_y = player_center_y + 10
        return True

    # lines up explosions across the screen after the sword slams down
    def _queue_explosion_chain(self, start_x, start_y):
        current_x = start_x
        delay = 0
        step = 70 * self.direction
        while (self.direction == 1 and current_x <= self.game_area.right + 80) or \
              (self.direction == -1 and current_x >= self.game_area.left - 80):
            self.chain_pending.append({"x": current_x, "y": start_y, "delay": delay, "dir": self.direction})
            current_x += step
            delay += 4

    # animates the sword rotation, explosions, and screen shake
    def update(self):
        if self.cooldown_timer > 0:
            self.cooldown_timer -= 1

        for item in self.chain_pending[:]:
            item["delay"] -= 1
            if item["delay"] <= 0:
                self.explosions.append({"x": item["x"], "y": item["y"], "frame_idx": 0.0, "dir": item["dir"]})
                self.shake_trauma = min(1.0, self.shake_trauma + 0.35)
                self.chain_pending.remove(item)

        for exp in self.explosions[:]:
            exp["frame_idx"] += 0.38
            if exp["frame_idx"] >= len(self.explosion_frames_right):
                self.explosions.remove(exp)

        if self.shake_trauma > 0:
            mag = 26 * (self.shake_trauma ** 2)
            self.shake_offset = [int(random.uniform(-1, 1) * mag), int(random.uniform(-1, 1) * mag)]
            self.shake_trauma = max(0.0, self.shake_trauma - 0.028)
        else:
            self.shake_offset = [0, 0]

        if self.active == False:
            return

        self.timer += 1
        if self.phase == "fade_in":
            self.alpha = min(255, self.alpha + 15)
            if self.alpha >= 255:
                self.phase = "rotate_slam"
                self.timer = 0
        elif self.phase == "rotate_slam":
            progress = min(1.0, self.timer / 12.0)
            target_angle = -90.0 if self.direction == 1 else 90.0
            self.angle = target_angle * progress
            self.pivot_y = self.start_pivot_y + (self.target_pivot_y - self.start_pivot_y) * (progress * progress)
            if progress >= 1.0:
                self.phase = "impact"
                self.timer = 0
                self.shake_trauma = 1.0
                self._queue_explosion_chain(self.pivot_x + (self.direction * self.h * 0.55), self.pivot_y - 10)
        elif self.phase == "impact":
            if self.timer > 22:
                self.phase = "fade_out"
        elif self.phase == "fade_out":
            self.alpha = max(0, self.alpha - 15)
            if self.alpha <= 0:
                self.active = False
                self.phase = "idle"

    # draws the giant sword and any active explosions
    def draw(self, surface, offset_x=0, offset_y=0):
        if self.active and self.alpha > 0:
            base_surf = self.orig_image_right if self.direction == 1 else self.orig_image_left
            rotated_surf = pygame.transform.rotate(base_surf, self.angle)
            rotated_surf.set_alpha(int(self.alpha))

            center_to_pivot = self.pivot_local - pygame.math.Vector2(self.w / 2, self.h / 2)
            rotated_offset = center_to_pivot.rotate(-self.angle)
            rect = rotated_surf.get_rect(center=(int(self.pivot_x - rotated_offset.x + offset_x), int(self.pivot_y - rotated_offset.y + offset_y)))
            surface.blit(rotated_surf, rect)

        for exp in self.explosions:
            idx = int(exp["frame_idx"])
            frames = self.explosion_frames_right if exp["dir"] == 1 else self.explosion_frames_left
            if idx < len(frames):
                surface.blit(frames[idx], frames[idx].get_rect(center=(int(exp["x"] + offset_x), int(exp["y"] + offset_y))))