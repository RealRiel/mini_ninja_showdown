import os
import pygame
import math
import random


class EnemyAssets:
    # finds image files even if they are inside Enemies or Effects subfolders
    @staticmethod
    def resolve_asset_path(rel_path):
        for prefix in ("", "Enemies", "Effects"):
            candidate = os.path.join(prefix, rel_path) if prefix else rel_path
            if os.path.exists(candidate):
                return candidate
        return rel_path

    # finds the folder for a specific enemy type
    @staticmethod
    def find_enemy_folder(candidates):
        for folder in candidates:
            for base in ("Enemies", ""):
                path = os.path.join(base, folder) if base else folder
                if os.path.isdir(path):
                    return path
        return os.path.join("Enemies", candidates[0])

    # slices sprite sheets into right and left frame lists
    @staticmethod
    def load_strip_frames(sheet_path, num_frames=None, scale_factor=1.5, target_height=None):
        resolved = EnemyAssets.resolve_asset_path(sheet_path)
        sheet = pygame.image.load(resolved).convert_alpha()
        w, h = sheet.get_size()

        # handles 4x4 grid sheets like the Spirit enemies
        if num_frames == None and w == h and w % 4 == 0 and w >= 48:
            fw = w // 4
            right_frames = []
            for row in range(4):
                sub = sheet.subsurface(pygame.Rect(3 * fw, row * fw, fw, fw))
                if target_height != None:
                    sub = pygame.transform.scale(sub, (int(target_height), int(target_height)))
                elif scale_factor != 1.0:
                    sub = pygame.transform.scale(sub, (int(fw * scale_factor), int(fw * scale_factor)))
                right_frames.append(sub)
            left_frames = [pygame.transform.flip(f, True, False) for f in right_frames]
            return {"right": right_frames, "left": left_frames, "down": right_frames, "up": right_frames}

        if num_frames == None:
            num_frames = max(1, w // h) if (w != h and h > 0 and w % h == 0) else 1

        frame_w = w // num_frames
        right_frames = []
        for i in range(num_frames):
            sub = sheet.subsurface(pygame.Rect(i * frame_w, 0, frame_w, h))
            if target_height != None and h > 0:
                new_w = max(1, int(round(frame_w * (target_height / float(h)))))
                sub = pygame.transform.scale(sub, (new_w, int(round(target_height))))
            elif scale_factor != 1.0:
                sub = pygame.transform.scale(sub, (int(frame_w * scale_factor), int(h * scale_factor)))
            right_frames.append(sub)

        left_frames = [pygame.transform.flip(f, True, False) for f in right_frames]
        return {"right": right_frames, "left": left_frames, "down": right_frames, "up": right_frames}

    # finds the actual visible pixel height of a sprite ignoring empty transparent borders
    @staticmethod
    def get_visible_body_height(frames):
        max_h = 0
        for f in frames:
            bbox = f.get_bounding_rect()
            if bbox.height > max_h:
                max_h = bbox.height
        return max_h if max_h > 0 else frames[0].get_height()

    # loads all the custom animation files for the Blue and Red Samurai bosses
    @staticmethod
    def load_samurai_animations(folder_path, scale_factor=1.35):
        def _load_individual(filename, exact_count, match_body_h=None):
            full = EnemyAssets.resolve_asset_path(os.path.join(folder_path, filename))
            if os.path.exists(full) == False:
                return None
            raw_dict = EnemyAssets.load_strip_frames(full, num_frames=exact_count, scale_factor=1.0)

            if match_body_h != None:
                raw_body_h = EnemyAssets.get_visible_body_height(raw_dict["right"])
                computed_scale = match_body_h / float(raw_body_h)
            else:
                computed_scale = scale_factor

            return EnemyAssets.load_strip_frames(full, num_frames=exact_count, scale_factor=computed_scale)

        walk_dict = _load_individual("Walk.png", exact_count=6)
        walk_body_h = EnemyAssets.get_visible_body_height(walk_dict["right"])

        idle_dict = _load_individual("Idle.png", exact_count=6) or walk_dict
        hit_dict = _load_individual("Hit.png", exact_count=4) or idle_dict

        charge_left = _load_individual("ChargeLeft.png", exact_count=3)
        charge_right = _load_individual("ChargeRight.png", exact_count=3)
        if charge_left != None and charge_right != None:
            charge_dict = {
                "left": charge_left["right"],
                "right": charge_right["right"],
                "down": charge_right["right"],
                "up": charge_left["right"],
            }
        else:
            charge_dict = idle_dict

        # make the samurai 22 percent bigger during its slash attack
        attack_body_h = walk_body_h * 1.22
        atk_left = _load_individual("AttackLeft.png", exact_count=4, match_body_h=attack_body_h)
        atk_right = _load_individual("AttackRight.png", exact_count=4, match_body_h=attack_body_h)
        if atk_left != None and atk_right != None:
            attack_dict = {
                "left": atk_left["right"],
                "right": atk_right["right"],
                "down": atk_right["right"],
                "up": atk_left["right"],
            }
        else:
            attack_dict = walk_dict

        # load either the red or blue energy arc and rotate it sideways
        raw_arc = (
            _load_individual("SpriteSheetArc_red.png", exact_count=6)
            or _load_individual("SpriteSheetArc.png", exact_count=6)
        )
        if raw_arc != None:
            base_arc = raw_arc["right"]
            arc_left = [pygame.transform.rotate(f, -90) for f in base_arc]
            arc_right = [pygame.transform.rotate(f, 90) for f in base_arc]
            arc_dict = {
                "left": arc_left,
                "right": arc_right,
                "down": arc_right,
                "up": arc_left,
            }
        else:
            arc_dict = None

        return {
            "walk": walk_dict,
            "idle": idle_dict,
            "hit": hit_dict,
            "charge": charge_dict,
            "attack": attack_dict,
            "arc": arc_dict,
        }


class BattleEffect:
    # handles rock spikes, explosions, smoke puffs, and samurai slash waves
    def __init__(self, effect_type, frames, x, y, direction="left", delay_frames=0, split_y=None):
        self.effect_type = effect_type
        self.direction = "left" if direction == "left" else "right"
        if isinstance(frames, dict):
            self.frames = frames[self.direction]
        else:
            self.frames = frames

        self.x = float(x)
        self.y = float(y)
        self.delay_frames = delay_frames
        self.custom_split_y = split_y
        self.frame_idx = 0.0
        self.finished = False
        self.has_hit_player = False

        if effect_type == "samurai_arc":
            self.vx = -6.5 if self.direction == "left" else 6.5
            self.anim_speed = 0.28
        elif effect_type == "rock_smash":
            self.vx = 0.0
            self.anim_speed = 0.32
        elif effect_type == "death_explosion":
            self.vx = 0.0
            self.anim_speed = 0.28
        else:
            self.vx = 0.0
            self.anim_speed = 0.32

    @property
    def layer_split_y(self):
        if self.custom_split_y != None:
            return float(self.custom_split_y)
        if self.effect_type == "samurai_arc":
            return self.y + 18
        return self.y + 4

    @property
    def is_active_hazard(self):
        if self.finished or self.delay_frames > 0:
            return False
        cur = int(self.frame_idx)
        if self.effect_type == "rock_smash":
            return 1 <= cur <= 6
        if self.effect_type == "death_explosion":
            return 2 <= cur <= 6
        if self.effect_type == "samurai_arc":
            return True
        return False

    @property
    def hitbox(self):
        sample = self.frames[0]
        if self.effect_type == "rock_smash":
            w = int(sample.get_width() * 0.72)
            h = int(sample.get_height() * 0.65)
            return pygame.Rect(int(self.x - w // 2), int(self.y - h), w, h)
        if self.effect_type == "death_explosion":
            w = int(sample.get_width() * 0.88)
            h = int(sample.get_height() * 0.88)
            return pygame.Rect(int(self.x - w // 2), int(self.y - h // 2), w, h)
        w = int(sample.get_width() * 0.75)
        h = int(sample.get_height() * 0.75)
        return pygame.Rect(int(self.x - w // 2), int(self.y - h // 2), w, h)

    # moves the effect and advances its animation frames
    def update(self, bg_scroll_speed=0.0):
        if self.effect_type == "samurai_arc":
            self.x += self.vx - (bg_scroll_speed * 0.25)
        else:
            self.x -= bg_scroll_speed

        if self.delay_frames > 0:
            self.delay_frames -= 1
            return

        self.frame_idx += self.anim_speed
        if int(self.frame_idx) >= len(self.frames):
            self.finished = True

    # draws the current effect frame
    def draw(self, surface, offset_x=0, offset_y=0):
        if self.finished == False and self.delay_frames <= 0 and len(self.frames) > 0:
            img = self.frames[int(self.frame_idx)]
            if self.effect_type == "rock_smash":
                surface.blit(img, img.get_rect(midbottom=(int(self.x + offset_x), int(self.y + offset_y))))
            else:
                surface.blit(img, img.get_rect(center=(int(self.x + offset_x), int(self.y + offset_y))))


class Enemy:
    # represents any enemy or boss with its own AI behavior and animations
    def __init__(
        self,
        folder_path,
        center_x,
        center_y,
        max_hp=8,
        scale_factor=1.25,
        move_speed=1.4,
        attack_style="none",
        attack_frames_count=None,
        attack_cooldown=210,
        is_floating=False,
        enter_from="right",
        explodes_on_death=False,
        ai_role="wander",
        leader=None,
        guard_angle=0.0,
        boss_name="",
        hp_bar_color=(210, 48, 48),
    ):
        self.max_hp = max_hp
        self.hp = max_hp
        self.is_dead = False
        self.hit_timer = 0
        self.hit_flash_timer = 0
        self.move_speed = move_speed
        self.attack_style = attack_style
        self.attack_cooldown = attack_cooldown
        self.is_floating = is_floating
        self.enter_from = enter_from
        self.explodes_on_death = explodes_on_death
        self.boss_name = boss_name
        self.hp_bar_color = hp_bar_color

        # load boss face icon if this enemy has one
        self.faceset = None
        faceset_full = EnemyAssets.resolve_asset_path(os.path.join(folder_path, "Faceset.png"))
        if os.path.exists(faceset_full):
            raw_face = pygame.image.load(faceset_full).convert_alpha()
            self.faceset = pygame.transform.scale(raw_face, (42, 42))

        self.ai_role = ai_role
        self.leader = leader
        self.guard_angle = guard_angle
        self.returning_to_post = False
        self.return_x = float(center_x)
        self.return_y = float(center_y)

        self.charge_frames = None
        self.arc_frames = None
        self.is_charging = False
        self.charge_timer = 0
        self.arc_spawned = False

        # load either samurai boss animations or standard enemy animations
        if attack_style == "samurai_dash":
            samurai_anims = EnemyAssets.load_samurai_animations(folder_path, scale_factor=scale_factor)
            self.walk_frames = samurai_anims["walk"]
            self.idle_frames = samurai_anims["idle"]
            self.hit_frames = samurai_anims["hit"]
            self.charge_frames = samurai_anims["charge"]
            self.attack_frames = samurai_anims["attack"]
            self.arc_frames = samurai_anims["arc"]
            sample = self.walk_frames["down"][0]
            self.sprite_w = sample.get_width()
            self.sprite_h = sample.get_height()
        else:
            walk_path = os.path.join(folder_path, "Walk.png")
            idle_path = os.path.join(folder_path, "Idle.png")
            hit_path = os.path.join(folder_path, "Hit.png")
            attack_path = os.path.join(folder_path, "Attack.png")

            primary_path = walk_path if os.path.exists(EnemyAssets.resolve_asset_path(walk_path)) else idle_path

            self.walk_frames = EnemyAssets.load_strip_frames(primary_path, scale_factor=scale_factor)
            sample = self.walk_frames["down"][0]
            self.sprite_w = sample.get_width()
            self.sprite_h = sample.get_height()

            self.idle_frames = EnemyAssets.load_strip_frames(idle_path, target_height=self.sprite_h) if os.path.exists(EnemyAssets.resolve_asset_path(idle_path)) else self.walk_frames
            self.hit_frames = EnemyAssets.load_strip_frames(hit_path, target_height=self.sprite_h) if os.path.exists(EnemyAssets.resolve_asset_path(hit_path)) else self.idle_frames

            self.attack_frames = None
            if attack_style != "none":
                if os.path.exists(EnemyAssets.resolve_asset_path(attack_path)):
                    self.attack_frames = EnemyAssets.load_strip_frames(attack_path, num_frames=attack_frames_count, target_height=self.sprite_h)
                else:
                    self.attack_frames = {
                        d: (self.walk_frames[d] * 2)[:8] for d in self.walk_frames
                    }

        self.center_x = float(center_x)
        self.center_y = float(center_y)
        self.direction = "right" if enter_from == "left" else "left"
        self.frame_idx = 0.0
        self.entering = True
        self.enter_target_x = 0.0

        self.wander_vx = 0.0
        self.wander_vy = 0.0
        self.wander_timer = 0
        self.current_is_moving = True

        self.is_attacking = False
        self.attack_timer = random.randint(int(attack_cooldown * 0.6), attack_cooldown)
        self.lunge_vx = 0.0
        self.lunge_vy = 0.0
        self.attack_hit_dealt = False
        self.contact_cooldown = 0

    @property
    def hitbox(self):
        w = int(self.sprite_w * 0.65)
        h = int(self.sprite_h * 0.72)
        return pygame.Rect(int(self.center_x - w // 2), int(self.center_y - h // 2), w, h)

    @property
    def layer_split_y(self):
        return self.center_y + (self.sprite_h * 0.35)

    # lowers enemy health and flashes red when hit
    def take_damage(self, amount):
        if self.is_dead:
            return
        self.hp = max(0, self.hp - amount)
        self.hit_timer = 12
        self.hit_flash_timer = 6
        if self.hp == 0:
            self.is_dead = True

    # picks a new random walking direction or moves toward the player
    def _pick_new_wander_direction(self, player_pos=None):
        if player_pos != None and (self.is_floating or self.attack_style == "samurai_dash") and random.random() < 0.65:
            dx = player_pos[0] - self.center_x
            dy = player_pos[1] - self.center_y
            dist = max(1.0, math.hypot(dx, dy))
            self.wander_vx = dx / dist
            self.wander_vy = dy / dist
            self.direction = "left" if dx < 0 else "right"
            self.wander_timer = random.randint(35, 70)
            return

        if random.random() < 0.30:
            self.wander_vx = self.wander_vy = 0.0
            self.wander_timer = random.randint(45, 95)
            return

        vx, vy, facing = random.choice([
            (-1.0, 0.0, "left"), (1.0, 0.0, "right"),
            (0.0, -1.0, "up"), (0.0, 1.0, "down"),
            (-0.7071, -0.7071, "left"), (-0.7071, 0.7071, "left"),
            (0.7071, -0.7071, "right"), (0.7071, 0.7071, "right"),
        ])
        self.wander_vx, self.wander_vy, self.direction = vx, vy, facing
        self.wander_timer = random.randint(40, 90)

    # walks smoothly toward a target point on the road
    def _move_toward_point(self, tx, ty, speed, min_x, max_x, min_y, max_y, arrive_dist=12.0):
        tx = max(min_x, min(max_x, tx))
        ty = max(min_y, min(max_y, ty))
        dx = tx - self.center_x
        dy = ty - self.center_y
        dist = math.hypot(dx, dy)

        if dist <= arrive_dist:
            return False

        step = min(speed, dist)
        self.center_x += (dx / dist) * step
        self.center_y += (dy / dist) * step
        if abs(dx) > 1.5:
            self.direction = "left" if dx < 0 else "right"
        return True

    # launches the samurai forward right after charging up
    def _launch_samurai_slash(self, target_pos):
        self.is_charging = False
        self.is_attacking = True
        self.frame_idx = 0.0
        self.attack_hit_dealt = False
        self.arc_spawned = False

        if target_pos != None:
            dx = target_pos[0] - self.center_x
            dy = target_pos[1] - self.center_y
            dist = math.hypot(dx, dy)
            self.direction = "left" if dx < 0 else "right"
            if dist > 1.0:
                lunge = min(dist, 165.0)
                total_f = max(1, len(self.attack_frames[self.direction]))
                slash_frames = max(2.0, (total_f * 0.6) / 0.26)
                self.lunge_vx = (dx / dist) * (lunge / slash_frames)
                self.lunge_vy = (dy / dist) * (lunge / slash_frames)
                return

        self.lunge_vx = -4.5 if self.direction == "left" else 4.5
        self.lunge_vy = 0.0

    # starts either a samurai charge or a cyclops jump slam
    def start_attack(self, target_pos):
        if self.attack_frames == None:
            return

        if self.attack_style == "samurai_dash" and self.charge_frames != None:
            self.is_charging = True
            self.charge_timer = 26
            self.frame_idx = 0.0
            if target_pos != None:
                self.direction = "left" if target_pos[0] < self.center_x else "right"
            return

        self.return_x = self.center_x
        self.return_y = self.center_y

        self.is_attacking = True
        self.frame_idx = 0.0
        self.attack_hit_dealt = False

        if target_pos != None:
            dx = target_pos[0] - self.center_x
            dy = target_pos[1] - self.center_y
            dist = math.hypot(dx, dy)
            self.direction = "left" if dx < 0 else "right"
            if dist > 1.0:
                max_jump_range = 85.0
                jump_dist = min(dist * 0.55, max_jump_range)
                air_frames = 4.0 / 0.24
                self.lunge_vx = (dx / dist) * (jump_dist / air_frames)
                self.lunge_vy = (dy / dist) * (jump_dist / air_frames)
                return

        self.lunge_vx = -2.8 if self.direction == "left" else 2.8
        self.lunge_vy = 0.0

    # runs enemy movement, attacks, and AI roles every frame
    def update(self, game_area, bg_scroll_speed=0.0, path_top=None, path_bottom=None, player_pos=None,
               on_rock_smash=None, on_samurai_arc=None):
        if self.hit_timer > 0:
            self.hit_timer -= 1
        if self.hit_flash_timer > 0:
            self.hit_flash_timer -= 1
        if self.contact_cooldown > 0:
            self.contact_cooldown -= 1

        half_w = self.sprite_w / 2.0
        min_x = game_area.left + half_w + 4
        max_x = game_area.right - half_w - 12

        top_limit = path_top if path_top != None else (game_area.top + int(game_area.height * 0.48))
        bottom_limit = path_bottom if path_bottom != None else (game_area.top + int(game_area.height * 0.78))
        min_y = top_limit + self.sprite_h * 0.35
        max_y = max(min_y, bottom_limit - self.sprite_h * 0.08)

        # samurai charging pose before dashing
        if self.is_charging and self.charge_frames != None:
            if player_pos != None:
                self.direction = "left" if player_pos[0] < self.center_x else "right"
                dy = player_pos[1] - self.center_y
                if abs(dy) > 4:
                    self.center_y = max(min_y, min(max_y, self.center_y + math.copysign(min(1.4, abs(dy)), dy)))

            self.frame_idx = (self.frame_idx + 0.22) % len(self.charge_frames[self.direction])
            self.charge_timer -= 1
            if self.charge_timer <= 0:
                self._launch_samurai_slash(player_pos)
            return

        # active attack frames
        if self.is_attacking and self.attack_frames != None:
            total_f = len(self.attack_frames[self.direction])
            cur_frame = int(self.frame_idx)

            max_lunge_frame = 4 if self.attack_style == "cyclops_smash" else max(2, int(total_f * 0.65))
            if 1 <= cur_frame <= max_lunge_frame:
                self.center_x = max(min_x, min(max_x, self.center_x + self.lunge_vx))
                self.center_y = max(min_y, min(max_y, self.center_y + self.lunge_vy))

            if self.attack_style == "cyclops_smash" and cur_frame == min(5, total_f - 1) and self.attack_hit_dealt == False:
                self.attack_hit_dealt = True
                if on_rock_smash != None:
                    impact_x = self.center_x + (-14 if self.direction == "left" else 14)
                    on_rock_smash(impact_x, self.layer_split_y + 6, self.direction)

            if self.attack_style == "samurai_dash" and cur_frame == min(2, total_f - 1) and self.arc_spawned == False:
                self.arc_spawned = True
                if on_samurai_arc != None and self.arc_frames != None:
                    arc_x = self.center_x + (-22 if self.direction == "left" else 22)
                    on_samurai_arc(self.arc_frames, arc_x, self.center_y, self.direction)

            self.frame_idx += 0.26 if self.attack_style == "samurai_dash" else 0.24
            if int(self.frame_idx) >= total_f:
                self.is_attacking = False
                self.frame_idx = 0.0
                self.attack_timer = self.attack_cooldown
                if self.attack_style == "cyclops_smash":
                    self.returning_to_post = True
                else:
                    self._pick_new_wander_direction(player_pos)
            return

        # walk back to starting spot after cyclops ground slam
        if self.returning_to_post:
            still_returning = self._move_toward_point(
                self.return_x, self.return_y, self.move_speed * 1.85,
                min_x, max_x, min_y, max_y, arrive_dist=8.0
            )
            if still_returning == False:
                self.returning_to_post = False
                self._pick_new_wander_direction(player_pos)
            self.current_is_moving = True
            self.frame_idx = (self.frame_idx + 0.22) % len(self.walk_frames[self.direction])
            return

        is_moving = False

        # walk onto the screen from the left or right edge
        if self.entering:
            self.center_y = max(min_y, min(max_y, self.center_y))
            is_moving = True
            if self.enter_from == "left":
                self.direction = "right"
                self.center_x += self.move_speed * 1.45
                if self.center_x >= self.enter_target_x:
                    self.center_x = self.enter_target_x
                    self.entering = False
                    self._pick_new_wander_direction(player_pos)
            else:
                self.direction = "left"
                self.center_x -= self.move_speed * 1.35
                if self.center_x <= self.enter_target_x:
                    self.center_x = self.enter_target_x
                    self.entering = False
                    self._pick_new_wander_direction(player_pos)

        # normal fighting and movement behavior
        else:
            if self.attack_frames != None:
                self.attack_timer -= 1
                if self.attack_timer <= 0:
                    self.start_attack(player_pos)
                    return

            if self.ai_role == "escort_player" and player_pos != None:
                side_sign = 1.0 if self.enter_from == "right" else -1.0
                desired_x = player_pos[0] + (side_sign * 135.0)
                desired_y = player_pos[1] + math.sin(pygame.time.get_ticks() * 0.002 + self.guard_angle) * 32.0
                is_moving = self._move_toward_point(
                    desired_x, desired_y, self.move_speed * 1.15,
                    min_x, max_x, min_y, max_y, arrive_dist=14.0
                )
                if is_moving == False:
                    self.direction = "left" if player_pos[0] < self.center_x else "right"

            elif self.ai_role == "escort_leader":
                if self.leader != None and self.leader.is_dead == False:
                    self.guard_angle += 0.015
                    desired_x = self.leader.center_x + math.cos(self.guard_angle) * 68.0
                    desired_y = self.leader.center_y + math.sin(self.guard_angle) * 42.0
                    is_moving = self._move_toward_point(
                        desired_x, desired_y, self.move_speed * 1.25,
                        min_x, max_x, min_y, max_y, arrive_dist=12.0
                    )
                    if is_moving == False and player_pos != None:
                        self.direction = "left" if player_pos[0] < self.center_x else "right"
                elif player_pos != None:
                    self.guard_angle += 0.015
                    desired_x = player_pos[0] + math.cos(self.guard_angle) * 140.0
                    desired_y = player_pos[1] + math.sin(self.guard_angle) * 48.0
                    is_moving = self._move_toward_point(
                        desired_x, desired_y, self.move_speed * 1.15,
                        min_x, max_x, min_y, max_y, arrive_dist=14.0
                    )

            else:
                self.wander_timer -= 1
                if self.wander_timer <= 0:
                    self._pick_new_wander_direction(player_pos)

                if self.wander_vx != 0.0 or self.wander_vy != 0.0:
                    is_moving = True
                    self.center_x += self.wander_vx * self.move_speed
                    self.center_y += self.wander_vy * self.move_speed

                    if self.center_x <= min_x or self.center_x >= max_x:
                        self.center_x = max(min_x, min(max_x, self.center_x))
                        self.wander_vx *= -1
                        self.direction = "right" if self.wander_vx > 0 else "left"

                    if self.center_y <= min_y or self.center_y >= max_y:
                        self.center_y = max(min_y, min(max_y, self.center_y))
                        self.wander_vy *= -1
                else:
                    if self.is_floating == False:
                        self.center_x -= bg_scroll_speed
                        if self.center_x <= min_x:
                            self.center_x = min_x
                            is_moving = True

        active_list = self.walk_frames[self.direction] if is_moving else self.idle_frames[self.direction]
        self.frame_idx = (self.frame_idx + 0.18) % len(active_list)
        self.current_is_moving = is_moving

    # draws the enemy sprite with a red tint when damaged
    def draw(self, surface, offset_x=0, offset_y=0):
        if self.is_charging and self.charge_frames != None:
            frames = self.charge_frames[self.direction]
        elif self.is_attacking and self.attack_frames != None:
            frames = self.attack_frames[self.direction]
        elif self.hit_timer > 0:
            frames = self.hit_frames[self.direction]
        elif self.current_is_moving:
            frames = self.walk_frames[self.direction]
        else:
            frames = self.idle_frames[self.direction]

        img = frames[int(self.frame_idx) % len(frames)]
        if self.hit_flash_timer > 0:
            img = img.copy()
            img.fill((140, 40, 40, 0), special_flags=pygame.BLEND_RGB_ADD)

        surface.blit(img, img.get_rect(center=(int(self.center_x + offset_x), int(self.center_y + offset_y))))


class EnemyManager:
    # spawns all 3 stages of enemies and checks collisions with the player
    INITIAL_SPAWN_DELAY = 420

    def __init__(self):
        self.enemies = []
        self.effects = []
        self.boss_roster = []
        self.last_game_area = None

        self.rock_smash_frames = EnemyAssets.load_strip_frames(
            os.path.join("DemonCyclop", "RockSpike", "SpriteSheet.png"), num_frames=10, scale_factor=1.4
        )
        self.smoke_bomb_frames = EnemyAssets.load_strip_frames(
            os.path.join("Effects", "smoke_bomb.png"), scale_factor=2.2
        )["right"]
        self.cyclops_explosion_frames = self._load_cyclops_explosion_frames()

        self.current_stage = 0
        self.max_stages = 3
        self.initial_spawn_delay = self.INITIAL_SPAWN_DELAY
        self.stage_banner_timer = 0
        self.stage_banner_text = ""
        self.all_stages_cleared = False

        self.stage_total_enemies = 1
        self.stage_defeated_enemies = 0

    # loads the 9-frame explosion sheet for the explosive cyclops
    def _load_cyclops_explosion_frames(self):
        explosive_folder = EnemyAssets.find_enemy_folder(["DemonCyclopExplosive"])
        for candidate in (
            os.path.join(explosive_folder, "explosion.png"),
            os.path.join(explosive_folder, "SpriteSheet.png"),
            os.path.join("Effects", "explosion.png"),
            "explosion.png",
        ):
            if os.path.exists(EnemyAssets.resolve_asset_path(candidate)):
                return EnemyAssets.load_strip_frames(candidate, num_frames=9, scale_factor=3.6)["right"]
        return self.smoke_bomb_frames

    # resets all enemies and stage counters for a new run
    def clear(self):
        self.enemies.clear()
        self.effects.clear()
        self.boss_roster.clear()
        self.current_stage = 0
        self.initial_spawn_delay = self.INITIAL_SPAWN_DELAY
        self.stage_banner_timer = 0
        self.stage_banner_text = ""
        self.all_stages_cleared = False
        self.stage_total_enemies = 1
        self.stage_defeated_enemies = 0

    @property
    def overall_progress(self):
        if self.all_stages_cleared:
            return 1.0
        if self.current_stage <= 0:
            return 0.0
        stage_fraction = self.stage_defeated_enemies / max(1, self.stage_total_enemies)
        return min(1.0, ((self.current_stage - 1) + stage_fraction) / self.max_stages)

    # creates 3 rock spikes in a row when a cyclops slams the ground
    def spawn_rock_smash(self, x, y, direction):
        spacing = self.rock_smash_frames["right"][0].get_width() * 0.85
        self.effects.append(BattleEffect("rock_smash", self.rock_smash_frames, x, y, direction, delay_frames=0))
        self.effects.append(BattleEffect("rock_smash", self.rock_smash_frames, x - spacing, y, "left", delay_frames=6))
        self.effects.append(BattleEffect("rock_smash", self.rock_smash_frames, x + spacing, y, "right", delay_frames=6))

    # creates a flying energy wave when a samurai attacks
    def spawn_samurai_arc(self, arc_frames, x, y, direction):
        self.effects.append(BattleEffect("samurai_arc", arc_frames, x, y, direction))

    # spawns the enemies for stage 1, stage 2, or stage 3
    def _spawn_stage(self, stage_num, game_area, path_top=None, path_bottom=None):
        self.current_stage = stage_num
        self.stage_banner_timer = 135
        self.boss_roster.clear()
        top_limit = path_top if path_top != None else (game_area.top + int(game_area.height * 0.48))
        bottom_limit = path_bottom if path_bottom != None else (game_area.top + int(game_area.height * 0.78))

        def rand_y():
            return random.uniform(top_limit + 22, max(top_limit + 24, bottom_limit - 10))

        # stage 1: cyclops squads from both sides
        if stage_num == 1:
            self.stage_banner_text = "STAGE 1: CYCLOPS HORDE"
            normal_folder = EnemyAssets.find_enemy_folder(["DemonCyclop"])
            explosive_folder = EnemyAssets.find_enemy_folder(["DemonCyclopExplosive", "Cyclop", "DemonCyclop"])

            for side in ("right", "left"):
                sign = 1 if side == "right" else -1
                base_x = game_area.right if side == "right" else game_area.left

                leader = Enemy(
                    folder_path=explosive_folder,
                    center_x=base_x + sign * 95,
                    center_y=rand_y(),
                    max_hp=8,
                    scale_factor=1.23,
                    move_speed=1.45,
                    attack_style="cyclops_smash",
                    attack_frames_count=None,
                    attack_cooldown=200,
                    enter_from=side,
                    explodes_on_death=True,
                    ai_role="escort_player",
                    guard_angle=0.0 if side == "right" else math.pi,
                )
                leader.enter_target_x = (
                    game_area.left + game_area.width * 0.68
                    if side == "right"
                    else game_area.left + game_area.width * 0.32
                )
                self.enemies.append(leader)

                for idx, offset_x in enumerate((45, 145)):
                    escort = Enemy(
                        folder_path=normal_folder,
                        center_x=base_x + sign * offset_x,
                        center_y=rand_y(),
                        max_hp=8,
                        scale_factor=1.23,
                        move_speed=1.40,
                        attack_style="cyclops_smash",
                        attack_frames_count=8,
                        attack_cooldown=220 + idx * 35,
                        enter_from=side,
                        explodes_on_death=False,
                        ai_role="escort_leader",
                        leader=leader,
                        guard_angle=(idx * math.pi) + (0.6 if side == "right" else -0.6),
                    )
                    escort.enter_target_x = leader.enter_target_x + (sign * 45)
                    self.enemies.append(escort)

        # stage 2: fast floating spirit swarm
        elif stage_num == 2:
            self.stage_banner_text = "STAGE 2: SPIRIT SWARM"
            spirit_folders = [
                EnemyAssets.find_enemy_folder(["GiantSpirit", "Spirit", "BlueSpirit", "RedSpirit"]),
                EnemyAssets.find_enemy_folder(["Spirit", "GiantSpirit", "BlueSpirit", "RedSpirit"]),
            ]
            for i in range(6):
                folder = spirit_folders[i % len(spirit_folders)]
                e = Enemy(
                    folder_path=folder,
                    center_x=game_area.right + 40 + (i * 60),
                    center_y=rand_y(),
                    max_hp=4,
                    scale_factor=1.35,
                    move_speed=2.0,
                    attack_style="none",
                    is_floating=True,
                )
                e.enter_target_x = random.uniform(game_area.left + game_area.width * 0.35, game_area.right - e.sprite_w / 2 - 30)
                self.enemies.append(e)

        # stage 3: final boss blue and red samurai duo
        elif stage_num == 3:
            self.stage_banner_text = "FINAL BOSS: SAMURAI DUO"
            samurai_1_folder = EnemyAssets.find_enemy_folder(["GiantBlueSamurai", "Samurai"])
            samurai_2_folder = EnemyAssets.find_enemy_folder(["GiantRedSamurai", "RedSamurai", "BlackSamurai", "DarkSamurai", "Samurai", "GiantBlueSamurai"])

            specs = [
                (samurai_1_folder, 45, 1.35, 2.2, 130, 50, "BLUE SAMURAI", (58, 148, 232)),
                (samurai_2_folder, 50, 1.35, 2.4, 115, 130, "RED SAMURAI", (222, 56, 56)),
            ]
            for folder, hp, scale, spd, cd, offset_x, b_name, b_color in specs:
                e = Enemy(
                    folder_path=folder,
                    center_x=game_area.right + offset_x,
                    center_y=rand_y(),
                    max_hp=hp,
                    scale_factor=scale,
                    move_speed=spd,
                    attack_style="samurai_dash",
                    attack_frames_count=None,
                    attack_cooldown=cd,
                    boss_name=b_name,
                    hp_bar_color=b_color,
                )
                e.enter_target_x = random.uniform(game_area.left + game_area.width * 0.48, game_area.right - e.sprite_w / 2 - 35)
                self.enemies.append(e)
                self.boss_roster.append(e)

        self.stage_total_enemies = max(1, len(self.enemies))
        self.stage_defeated_enemies = 0

    # checks if the player's katana, shurikens, or ultimate hit any enemies
    def apply_player_combat(self, player, ultimate):
        if player.is_attacking == False:
            self._melee_hit_ids = set()
        else:
            reach = int(player.sprite_w * (1.75 if player.has_slash_skill else 0.95))
            swing_h = int(player.sprite_h * (1.55 if player.has_slash_skill else 0.9))
            dmg = 3 if player.has_slash_skill else 1

            rects = {
                "left":  pygame.Rect(int(player.center_x - reach), int(player.center_y - swing_h // 2), reach, swing_h),
                "right": pygame.Rect(int(player.center_x), int(player.center_y - swing_h // 2), reach, swing_h),
                "up":    pygame.Rect(int(player.center_x - swing_h // 2), int(player.center_y - reach), swing_h, reach),
                "down":  pygame.Rect(int(player.center_x - swing_h // 2), int(player.center_y), swing_h, reach),
            }
            swing_rect = rects[player.direction]
            for enemy in self.enemies:
                if enemy.is_dead == False and (id(enemy) in getattr(self, "_melee_hit_ids", set())) == False:
                    if swing_rect.colliderect(enemy.hitbox):
                        enemy.take_damage(dmg)
                        self._melee_hit_ids.add(id(enemy))

        for s in player.shurikens[:]:
            s_rect = pygame.Rect(int(s.x - 8), int(s.y - 8), 16, 16)
            for enemy in self.enemies:
                if enemy.is_dead == False and s_rect.colliderect(enemy.hitbox):
                    enemy.take_damage(1)
                    player.shurikens.remove(s)
                    break

        if ultimate.active == False and len(ultimate.explosions) == 0:
            self._ult_hit_ids = set()
        else:
            exp_w, exp_h = ultimate.explosion_frames_right[0].get_size()
            ult_boxes = [
                pygame.Rect(int(exp["x"] - exp_w // 2), int(exp["y"] - exp_h // 2), exp_w, exp_h)
                for exp in ultimate.explosions
            ]
            if ultimate.active:
                ult_boxes.append(pygame.Rect(int(ultimate.pivot_x - ultimate.h), int(ultimate.pivot_y - ultimate.h), ultimate.h * 2, ultimate.h * 2))

            for enemy in self.enemies:
                if enemy.is_dead == False and (id(enemy) in getattr(self, "_ult_hit_ids", set())) == False:
                    if enemy.hitbox.collidelist(ult_boxes) != -1:
                        enemy.take_damage(10)
                        self._ult_hit_ids.add(id(enemy))

        # remove dead enemies and spawn their death explosion or smoke puff
        alive = []
        for enemy in self.enemies:
            if enemy.is_dead:
                if enemy.explodes_on_death:
                    self.effects.append(
                        BattleEffect("death_explosion", self.cyclops_explosion_frames, enemy.center_x, enemy.center_y, split_y=enemy.layer_split_y)
                    )
                else:
                    self.effects.append(
                        BattleEffect("smoke_bomb", self.smoke_bomb_frames, enemy.center_x, enemy.center_y, split_y=enemy.layer_split_y)
                    )
                self.stage_defeated_enemies += 1
            else:
                alive.append(enemy)
        self.enemies = alive

    # checks if enemy attacks or hazards hit the player and returns damage dealt
    def check_player_damage(self, player):
        if player.is_dead or player.is_dashing:
            return 0
        pw, ph = int(player.sprite_w * 0.55), int(player.sprite_h * 0.65)
        player_rect = pygame.Rect(int(player.center_x - pw // 2), int(player.center_y - ph // 2), pw, ph)

        quarters_lost = 0

        for fx in self.effects:
            if fx.has_hit_player == False and fx.is_active_hazard:
                if player_rect.colliderect(fx.hitbox):
                    fx.has_hit_player = True
                    if fx.effect_type == "death_explosion":
                        quarters_lost += 3
                    else:
                        quarters_lost += 1

        for enemy in self.enemies:
            if enemy.is_dead:
                continue
            if enemy.attack_style == "samurai_dash" and enemy.is_attacking and enemy.attack_hit_dealt == False:
                total_f = len(enemy.attack_frames[enemy.direction])
                if 1 <= int(enemy.frame_idx) <= max(2, total_f - 2) and player_rect.colliderect(enemy.hitbox.inflate(22, 12)):
                    enemy.attack_hit_dealt = True
                    quarters_lost += 2
            elif enemy.attack_style == "none" and enemy.contact_cooldown <= 0:
                if player_rect.colliderect(enemy.hitbox):
                    enemy.contact_cooldown = 60
                    quarters_lost += 1

        return quarters_lost

    # updates stage timers, enemies, and visual effects
    def update(self, game_area, bg_scroll_speed=0.0, path_top=None, path_bottom=None, player_pos=None):
        self.last_game_area = game_area
        if self.stage_banner_timer > 0:
            self.stage_banner_timer -= 1

        if self.current_stage == 0 and self.initial_spawn_delay > 0:
            self.initial_spawn_delay -= 1
        elif self.all_stages_cleared == False and len(self.enemies) == 0:
            if self.current_stage < self.max_stages:
                self._spawn_stage(self.current_stage + 1, game_area, path_top, path_bottom)
            else:
                self.all_stages_cleared = True

        for enemy in self.enemies:
            enemy.update(
                game_area,
                bg_scroll_speed,
                path_top,
                path_bottom,
                player_pos,
                self.spawn_rock_smash,
                self.spawn_samurai_arc,
            )

        for fx in self.effects[:]:
            fx.update(bg_scroll_speed)
            if fx.finished:
                self.effects.remove(fx)

    # draws the two samurai boss health bars and faces at the bottom of the screen
    def draw_boss_hud(self, surface, game_area=None):
        if self.current_stage != 3 or len(self.boss_roster) == 0 or self.all_stages_cleared:
            return
        area = game_area if game_area != None else self.last_game_area
        if area == None:
            return

        if hasattr(self, "_boss_font") == False:
            self._boss_font = pygame.font.SysFont("arial", 13, bold=True)

        count = len(self.boss_roster)
        gap = 18
        total_w = area.width - 36
        slot_w = min(310, (total_w - gap * (count - 1)) // count)
        start_x = area.centerx - ((slot_w * count + gap * (count - 1)) // 2)
        bar_y = area.bottom - 56

        for idx, boss in enumerate(self.boss_roster):
            sx = start_x + idx * (slot_w + gap)
            panel_rect = pygame.Rect(sx, bar_y, slot_w, 46)

            panel_surf = pygame.Surface((panel_rect.width, panel_rect.height), pygame.SRCALPHA)
            panel_surf.fill((18, 16, 22, 195))
            surface.blit(panel_surf, panel_rect.topleft)
            border_col = boss.hp_bar_color if boss.is_dead == False else (90, 90, 95)
            pygame.draw.rect(surface, border_col, panel_rect, 2, border_radius=6)

            face_rect = pygame.Rect(sx + 4, bar_y + 2, 42, 42)
            if boss.faceset != None:
                face_img = boss.faceset.copy()
                if boss.is_dead:
                    face_img.fill((95, 95, 95), special_flags=pygame.BLEND_RGB_MULT)
                surface.blit(face_img, face_rect.topleft)
            pygame.draw.rect(surface, (235, 225, 200), face_rect, 1, border_radius=3)

            hp_x = face_rect.right + 8
            hp_w = panel_rect.right - hp_x - 8
            label_text = boss.boss_name if boss.boss_name != "" else "SAMURAI"
            hp_str = f"{max(0, boss.hp)}/{boss.max_hp}" if boss.is_dead == False else "DEFEATED"

            name_surf = self._boss_font.render(label_text, True, (245, 240, 225))
            hp_num_surf = self._boss_font.render(hp_str, True, (215, 215, 215))
            surface.blit(name_surf, (hp_x, bar_y + 5))
            surface.blit(hp_num_surf, (hp_x + hp_w - hp_num_surf.get_width(), bar_y + 5))

            meter_rect = pygame.Rect(hp_x, bar_y + 24, hp_w, 14)
            pygame.draw.rect(surface, (42, 38, 46), meter_rect, border_radius=4)
            ratio = max(0.0, min(1.0, boss.hp / float(max(1, boss.max_hp))))
            if ratio > 0:
                fill_rect = pygame.Rect(meter_rect.x + 1, meter_rect.y + 1, max(2, int((meter_rect.width - 2) * ratio)), meter_rect.height - 2)
                pygame.draw.rect(surface, boss.hp_bar_color, fill_rect, border_radius=3)
            pygame.draw.rect(surface, (230, 225, 210), meter_rect, 1, border_radius=4)

    # draws enemies standing behind the player so depth looks right
    def draw_back(self, surface, player_feet_y, offset_x=0, offset_y=0):
        for obj in sorted(self.enemies + self.effects, key=lambda o: o.layer_split_y):
            if obj.layer_split_y <= player_feet_y:
                obj.draw(surface, offset_x, offset_y)

    # draws enemies standing in front of the player plus the boss health bars
    def draw_front(self, surface, player_feet_y, offset_x=0, offset_y=0):
        for obj in sorted(self.enemies + self.effects, key=lambda o: o.layer_split_y):
            if obj.layer_split_y > player_feet_y:
                obj.draw(surface, offset_x, offset_y)
        self.draw_boss_hud(surface)