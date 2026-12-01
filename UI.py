import os
import pygame


class UI:
    # sets up the top HUD bar, hearts, progress bar, and ability boxes
    def __init__(self, screen_width=960, screen_height=540, top_bar_height=84,
                 border_thickness=10, portrait_path="Faceset.png",
                 sword_icon_path="bustersword.png", shuriken_icon_path="Shuriken_Icon.png",
                 cut_icon_path="Cut.png", heart_path="Heart.png"):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.top_bar_height = top_bar_height
        self.border_thickness = border_thickness

        self.game_area = pygame.Rect(
            border_thickness,
            top_bar_height,
            screen_width - (border_thickness * 2),
            screen_height - top_bar_height - border_thickness
        )

        pygame.font.init()
        font_path = "NormalFont.ttf" if os.path.exists("NormalFont.ttf") else None
        self.font_small = pygame.font.Font(font_path, 12)

        portrait_size = top_bar_height - 18
        raw_portrait = pygame.image.load(portrait_path).convert_alpha()
        self.portrait_img = pygame.transform.scale(raw_portrait, (portrait_size, portrait_size))
        self.portrait_rect = pygame.Rect(border_thickness + 8, (top_bar_height - portrait_size) // 2, portrait_size, portrait_size)

        # slice the 5 heart fill stages from empty to full
        heart_sheet = pygame.image.load(heart_path).convert_alpha()
        raw_hw = heart_sheet.get_width() // 5
        raw_hh = heart_sheet.get_height()
        self.heart_w = int(raw_hw * 1.45)
        self.heart_h = int(raw_hh * 1.45)

        self.heart_frames = [
            pygame.transform.scale(heart_sheet.subsurface(pygame.Rect(i * raw_hw, 0, raw_hw, raw_hh)), (self.heart_w, self.heart_h))
            for i in range(5)
        ]

        icon_box = 46
        icon_y = (top_bar_height - icon_box) // 2 - 4

        self.ult_box_rect = pygame.Rect(screen_width - border_thickness - icon_box - 12, icon_y, icon_box, icon_box)
        self.slash_box_rect = pygame.Rect(self.ult_box_rect.left - icon_box - 12, icon_y, icon_box, icon_box)
        self.shuriken_box_rect = pygame.Rect(self.slash_box_rect.left - icon_box - 12, icon_y, icon_box, icon_box)

        rot_sword = pygame.transform.rotate(pygame.image.load(sword_icon_path).convert_alpha(), -45)
        self.sword_icon = pygame.transform.smoothscale(rot_sword, (32, 32))
        self.cut_icon = pygame.transform.smoothscale(pygame.image.load(cut_icon_path).convert_alpha(), (32, 32))
        self.shuriken_icon = pygame.transform.smoothscale(pygame.image.load(shuriken_icon_path).convert_alpha(), (32, 32))

        hearts_block_right = self.portrait_rect.right + 14 + (5 * (self.heart_w + 4))
        bar_left = hearts_block_right + 16
        bar_w = max(120, (self.shuriken_box_rect.left - 18) - bar_left)
        self.level_bar_rect = pygame.Rect(bar_left, (top_bar_height - 16) // 2 + 6, bar_w, 16)

    # helper to draw each item/ability box in the top right
    def _draw_slot(self, surface, rect, icon, border_col, alpha, label, label_col, fill_pct=0.0):
        pygame.draw.rect(surface, (12, 15, 22), rect, border_radius=6)
        pygame.draw.rect(surface, border_col, rect, 2, border_radius=6)

        if fill_pct > 0:
            charge_h = int((rect.height - 4) * max(0.0, min(1.0, fill_pct)))
            if charge_h > 0:
                pygame.draw.rect(surface, (35, 95, 125), (rect.x + 2, rect.bottom - 2 - charge_h, rect.width - 4, charge_h), border_radius=4)

        ic = icon.copy()
        ic.set_alpha(alpha)
        surface.blit(ic, ic.get_rect(center=rect.center))

        lbl = self.font_small.render(label, True, label_col)
        surface.blit(lbl, lbl.get_rect(midtop=(rect.centerx, rect.bottom + 3)))

    # draws the full border, hearts, stage progress bar, and ability icons
    def draw(self, surface, current_quarters=20, max_quarters=20, level_progress=0.0,
             ultimate_progress=0.0, ultimate_ready=False, ultimate_unlocked=False,
             cooldown_frames=0, shurikens_count=0, has_slash=False):
        pygame.draw.rect(surface, (18, 22, 32), (0, 0, self.screen_width, self.top_bar_height))
        pygame.draw.rect(surface, (18, 22, 32), (0, self.top_bar_height, self.border_thickness, self.screen_height - self.top_bar_height))
        pygame.draw.rect(surface, (18, 22, 32), (self.screen_width - self.border_thickness, self.top_bar_height, self.border_thickness, self.screen_height - self.top_bar_height))
        pygame.draw.rect(surface, (18, 22, 32), (0, self.screen_height - self.border_thickness, self.screen_width, self.border_thickness))
        pygame.draw.line(surface, (235, 195, 65), (0, self.top_bar_height - 1), (self.screen_width, self.top_bar_height - 1), 2)
        pygame.draw.rect(surface, (235, 195, 65), self.game_area, 2)

        pygame.draw.rect(surface, (12, 15, 22), self.portrait_rect.inflate(6, 6), border_radius=5)
        pygame.draw.rect(surface, (235, 195, 65), self.portrait_rect.inflate(6, 6), 2, border_radius=5)
        surface.blit(self.portrait_img, self.portrait_rect)

        total_hearts = max(1, max_quarters // 4)
        hearts_start_x = self.portrait_rect.right + 14
        num_rows = (total_hearts + 4) // 5
        total_block_h = (num_rows * self.heart_h) + ((num_rows - 1) * 4)
        hearts_start_y = self.portrait_rect.centery - (total_block_h // 2)

        for i in range(total_hearts):
            hx = hearts_start_x + (i % 5) * (self.heart_w + 4)
            hy = hearts_start_y + (i // 5) * (self.heart_h + 4)
            quarters_in_heart = max(0, min(4, current_quarters - (i * 4)))
            surface.blit(self.heart_frames[quarters_in_heart], (hx, hy))

        surface.blit(self.font_small.render("STAGE PROGRESS", True, (200, 210, 225)), (self.level_bar_rect.x, self.level_bar_rect.y - 16))
        pygame.draw.rect(surface, (10, 13, 20), self.level_bar_rect, border_radius=4)
        fill_w = int((self.level_bar_rect.width - 4) * max(0.0, min(1.0, level_progress)))
        if fill_w > 0:
            pygame.draw.rect(surface, (75, 215, 120), (self.level_bar_rect.x + 2, self.level_bar_rect.y + 2, fill_w, self.level_bar_rect.height - 4), border_radius=3)
        pygame.draw.rect(surface, (120, 130, 150), self.level_bar_rect, 2, border_radius=4)

        self._draw_slot(
            surface, self.shuriken_box_rect, self.shuriken_icon,
            (255, 225, 75) if shurikens_count > 0 else (70, 75, 90),
            255 if shurikens_count > 0 else 85,
            str(shurikens_count),
            (255, 235, 90) if shurikens_count > 0 else (130, 135, 145)
        )
        self._draw_slot(
            surface, self.slash_box_rect, self.cut_icon,
            (110, 245, 145) if has_slash else (70, 75, 90),
            255 if has_slash else 75,
            "SLASH" if has_slash else "LOCK",
            (110, 245, 145) if has_slash else (120, 125, 135)
        )

        if ultimate_unlocked == False:
            ult_bd, ult_alpha, ult_txt, ult_col, ult_fill = (70, 75, 90), 65, "LOCK", (120, 125, 135), 0.0
        elif ultimate_ready:
            ult_bd, ult_alpha, ult_txt, ult_col, ult_fill = (80, 230, 255), 255, "[E] RDY", (80, 230, 255), 0.0
        else:
            ult_bd, ult_alpha, ult_txt, ult_col, ult_fill = (130, 145, 165), 140, f"{max(1, (cooldown_frames + 59) // 60)}s", (180, 190, 205), ultimate_progress

        self._draw_slot(surface, self.ult_box_rect, self.sword_icon, ult_bd, ult_alpha, ult_txt, ult_col, ult_fill)