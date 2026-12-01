import pygame
import math


class Shuriken:
    # creates a spinning throwing star that flies toward where the mouse clicked
    def __init__(self, x, y, angle_rad, frames, speed=10.0):
        self.x = float(x)
        self.y = float(y)
        self.frames = frames
        self.vx = math.cos(angle_rad) * speed
        self.vy = math.sin(angle_rad) * speed
        self.frame_idx = 0.0
        self.spin_angle = 0.0
        self.alive = True

    # moves the shuriken and deletes it if it goes off screen
    def update(self, game_area):
        self.x += self.vx
        self.y += self.vy
        self.frame_idx = (self.frame_idx + 0.35) % len(self.frames)
        self.spin_angle = (self.spin_angle - 24) % 360

        if game_area.inflate(80, 80).collidepoint(self.x, self.y) == False:
            self.alive = False

    # draws the rotated shuriken
    def draw(self, surface, offset_x=0, offset_y=0):
        rotated = pygame.transform.rotate(self.frames[int(self.frame_idx)], self.spin_angle)
        surface.blit(rotated, rotated.get_rect(center=(int(self.x + offset_x), int(self.y + offset_y))))


class Player:
    # loads all the ninja sprites and sets starting stats
    def __init__(
        self,
        idle_path,
        walk_path,
        attack_path,
        katana_path,
        hit_path,
        dead_path,
        slash_path=r"Effects\slash.png",
        shuriken_path="Shuriken.png",
        center_x=0,
        center_y=0,
        scale_factor=1.5,
        anim_speed=0.25,
        move_speed=4.8,
        initial_shurikens=0,
    ):
        self.scale_factor = scale_factor

        # slice all the 4-direction ninja sprite sheets
        idle_sliced = self.slice_grid_sheet(idle_path, cols=4, rows=1, scale_factor=scale_factor)
        self.idle_frames = {d: idle_sliced[d][0] for d in idle_sliced}
        self.walk_frames = self.slice_grid_sheet(walk_path, cols=4, rows=4, scale_factor=scale_factor)
        self.attack_frames = self.slice_grid_sheet(attack_path, cols=4, rows=4, scale_factor=scale_factor)
        self.katana_frames = self.slice_grid_sheet(katana_path, cols=4, rows=4, scale_factor=scale_factor)
        self.hit_frames = self.slice_grid_sheet(hit_path, cols=4, rows=2, scale_factor=scale_factor)

        sample_frame = self.walk_frames["down"][0]
        self.sprite_w = sample_frame.get_width()
        self.sprite_h = sample_frame.get_height()

        raw_dead = pygame.image.load(dead_path).convert_alpha()
        self.dead_image = pygame.transform.scale(
            raw_dead, (int(raw_dead.get_width() * scale_factor), int(raw_dead.get_height() * scale_factor))
        )

        # rotate the slash effect for all 4 directions
        base_slash = self.load_strip_frames(slash_path, num_frames=4, scale=2.0)
        self.slash_frames = {
            "right": base_slash,
            "down":  [pygame.transform.rotate(f, -90) for f in base_slash],
            "left":  [pygame.transform.rotate(f, 180) for f in base_slash],
            "up":    [pygame.transform.rotate(f, 90) for f in base_slash],
        }

        self.has_slash_skill = False
        self.shuriken_frames = self.load_strip_frames(shuriken_path, num_frames=2, scale=1.2)
        self.shurikens = []
        self.pending_bursts = []
        self.burst_cooldown_timer = 0
        self.shuriken_ammo = initial_shurikens

        self.anim_speed = anim_speed
        self.move_speed = move_speed
        self.center_x = float(center_x)
        self.center_y = float(center_y)

        self.direction = "down"
        self.is_moving = False
        self.is_attacking = False
        self.attack_frame_idx = 0.0
        self.walk_frame_idx = 0.0

        # dash variables
        self.is_dashing = False
        self.dash_timer = 0
        self.dash_cooldown_timer = 0
        self.dash_dir_x = 0.0
        self.dash_dir_y = 0.0
        self.last_move_dx = 0.0
        self.last_move_dy = 0.0

        # health and hit animation timers
        self.hurt_timer = 0
        self.hit_frame_idx = 0.0
        self.is_dead = False
        self.death_timer = 0

    # cuts a 4-column sprite sheet into down, up, left, and right lists
    def slice_grid_sheet(self, sheet_path, cols, rows, scale_factor=1.5):
        sheet = pygame.image.load(sheet_path).convert_alpha()
        frame_w = sheet.get_width() // cols
        frame_h = sheet.get_height() // rows

        directions = ["down", "up", "left", "right"]
        frames = {d: [] for d in directions}

        for col_idx, direction in enumerate(directions):
            for row in range(rows):
                sub = sheet.subsurface(pygame.Rect(col_idx * frame_w, row * frame_h, frame_w, frame_h))
                if scale_factor != 1:
                    sub = pygame.transform.scale(sub, (int(frame_w * scale_factor), int(frame_h * scale_factor)))
                frames[direction].append(sub)

        return frames

    # cuts a horizontal sprite strip into a list of frames
    def load_strip_frames(self, sheet_path, num_frames, scale=1.0):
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

    # starts the invincibility blinking when hit
    def take_damage(self):
        if self.is_dead == False and self.is_dashing == False:
            self.hurt_timer = 30
            self.hit_frame_idx = 0.0

    # switches player to dead state
    def die(self):
        if self.is_dead == False:
            self.is_dead = True
            self.death_timer = 24
            self.is_attacking = False
            self.is_moving = False
            self.is_dashing = False
            self.hit_frame_idx = 0.0

    # makes the player dash quickly in their movement direction
    def dash(self):
        if self.is_dead or self.is_dashing or self.dash_cooldown_timer > 0:
            return
        dx, dy = self.last_move_dx, self.last_move_dy
        if dx == 0.0 and dy == 0.0:
            dir_map = {"right": (1.0, 0.0), "left": (-1.0, 0.0), "up": (0.0, -1.0), "down": (0.0, 1.0)}
            dx, dy = dir_map[self.direction]

        self.dash_dir_x = dx
        self.dash_dir_y = dy
        self.is_dashing = True
        self.dash_timer = 11
        self.dash_cooldown_timer = 75

    # queues up a burst of up to 3 shurikens toward the mouse
    def throw_shuriken(self, target_x, target_y):
        if self.is_dead or self.burst_cooldown_timer > 0 or self.shuriken_ammo <= 0:
            return
        aim_angle = math.atan2(target_y - self.center_y, target_x - self.center_x)
        shots = min(3, self.shuriken_ammo)
        self.shuriken_ammo -= shots
        self.pending_bursts = [{"delay": i * 5, "angle": aim_angle} for i in range(shots)]
        self.burst_cooldown_timer = 24

    # starts the katana swing animation
    def attack(self):
        if self.is_attacking == False and self.is_dead == False:
            self.is_attacking = True
            self.attack_frame_idx = 0.0

    # points the ninja toward the mouse cursor
    def update_direction_to_mouse(self, mouse_pos):
        if self.is_attacking or self.is_dead:
            return
        angle = math.degrees(math.atan2(mouse_pos[1] - self.center_y, mouse_pos[0] - self.center_x))
        if -45 <= angle <= 45:
            self.direction = "right"
        elif 45 < angle <= 135:
            self.direction = "down"
        elif -135 <= angle < -45:
            self.direction = "up"
        else:
            self.direction = "left"

    # moves the player with WASD and keeps them inside the road borders
    def handle_input(self, keys, game_area, bg_scroll_speed=0, path_top=None, path_bottom=None):
        if self.is_dead:
            self.center_x -= bg_scroll_speed
            return

        dx = float(keys[pygame.K_d]) - float(keys[pygame.K_a])
        dy = float(keys[pygame.K_s]) - float(keys[pygame.K_w])
        if dx != 0.0 and dy != 0.0:
            dx *= 0.7071
            dy *= 0.7071

        self.last_move_dx = dx
        self.last_move_dy = dy
        player_input = (dx != 0.0 or dy != 0.0)

        if self.is_dashing:
            self.center_x += self.dash_dir_x * 13.5
            self.center_y += self.dash_dir_y * 13.5
        elif player_input:
            self.center_x += dx * self.move_speed
            self.center_y += dy * self.move_speed
        else:
            # drift left with the scrolling road when standing still
            self.center_x -= bg_scroll_speed

        half_w = self.sprite_w / 2.0
        min_x = game_area.left + half_w + 4
        max_x = game_area.right - half_w - 4

        hit_left_wall = self.center_x <= min_x
        self.center_x = max(min_x, min(max_x, self.center_x))

        top_limit = path_top if path_top != None else (game_area.top + int(game_area.height * 0.48))
        bottom_limit = path_bottom if path_bottom != None else (game_area.top + int(game_area.height * 0.78))
        self.center_y = max(top_limit + self.sprite_h * 0.35, min(bottom_limit - self.sprite_h * 0.1, self.center_y))

        self.is_moving = player_input or hit_left_wall or self.is_dashing

    # updates cooldowns, animations, and active shurikens
    def update(self, game_area=None):
        if self.is_dead:
            if self.death_timer > 0:
                self.death_timer -= 1
                self.hit_frame_idx += 0.15
            return

        if self.dash_cooldown_timer > 0:
            self.dash_cooldown_timer -= 1

        if self.is_dashing:
            self.dash_timer -= 1
            if self.dash_timer <= 0:
                self.is_dashing = False

        if self.hurt_timer > 0:
            self.hurt_timer -= 1
            self.hit_frame_idx = (self.hit_frame_idx + 0.15) % len(self.hit_frames[self.direction])

        if self.is_attacking:
            self.attack_frame_idx += self.anim_speed
            if self.attack_frame_idx >= len(self.attack_frames[self.direction]):
                self.is_attacking = False
                self.attack_frame_idx = 0.0

        if self.is_moving:
            self.walk_frame_idx = (self.walk_frame_idx + 0.27) % len(self.walk_frames[self.direction])
        else:
            self.walk_frame_idx = 0.0

        if self.burst_cooldown_timer > 0:
            self.burst_cooldown_timer -= 1

        for b in self.pending_bursts[:]:
            b["delay"] -= 1
            if b["delay"] <= 0:
                self.shurikens.append(Shuriken(self.center_x, self.center_y, b["angle"], self.shuriken_frames))
                self.pending_bursts.remove(b)

        if game_area != None:
            for s in self.shurikens[:]:
                s.update(game_area)
                if s.alive == False:
                    self.shurikens.remove(s)

    # draws the shurikens, ninja sprite, katana, and slash wave
    def draw(self, surface, offset_x=0, offset_y=0):
        for s in self.shurikens:
            s.draw(surface, offset_x, offset_y)

        draw_x = int(self.center_x + offset_x)
        draw_y = int(self.center_y + offset_y)

        if self.is_dead:
            if self.death_timer > 0:
                img = self.hit_frames[self.direction][int(self.hit_frame_idx) % len(self.hit_frames[self.direction])]
            else:
                img = self.dead_image
            surface.blit(img, img.get_rect(center=(draw_x, draw_y)))
            return

        if self.hurt_timer > 0:
            if (self.hurt_timer // 3) % 2 == 1:
                return
            img = self.hit_frames[self.direction][int(self.hit_frame_idx) % len(self.hit_frames[self.direction])]
            surface.blit(img, img.get_rect(center=(draw_x, draw_y)))
            return

        if self.is_attacking:
            idx = int(self.attack_frame_idx)
            body_img = self.attack_frames[self.direction][idx]
            katana_img = self.katana_frames[self.direction][idx]

            body_rect = body_img.get_rect(center=(draw_x, draw_y))
            katana_rect = katana_img.get_rect(center=(draw_x, draw_y))

            if self.direction == "up":
                surface.blit(katana_img, katana_rect)
                surface.blit(body_img, body_rect)
            else:
                surface.blit(body_img, body_rect)
                surface.blit(katana_img, katana_rect)

            if self.has_slash_skill and idx < len(self.slash_frames[self.direction]):
                slash_img = self.slash_frames[self.direction][idx]
                dist = 20 * (self.scale_factor / 1.5)
                offsets = {"right": (dist, 0), "left": (-dist, 0), "down": (0, dist), "up": (0, -dist)}
                ox, oy = offsets[self.direction]
                surface.blit(slash_img, slash_img.get_rect(center=(int(draw_x + ox), int(draw_y + oy))))
            return

        img = self.walk_frames[self.direction][int(self.walk_frame_idx)] if self.is_moving else self.idle_frames[self.direction]
        if self.is_dashing:
            img = img.copy()
            img.set_alpha(140)
        surface.blit(img, img.get_rect(center=(draw_x, draw_y)))