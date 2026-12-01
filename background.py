import pygame


class Background:
    # sets up the scrolling background picture and road limits
    def __init__(self, image_path, screen_width, screen_height, speed=2, zoom_factor=1.15):
        raw_bg = pygame.image.load(image_path).convert()
        orig_w, orig_h = raw_bg.get_size()

        # zoom in a little so it fills the screen nicely
        self.height = int(screen_height * zoom_factor)
        aspect_ratio = orig_w / orig_h
        self.width = int(self.height * aspect_ratio)

        self.image = pygame.transform.smoothscale(raw_bg, (self.width, self.height))
        self.offset_y = (screen_height - self.height) // 2

        self.speed = float(speed)
        self.target_speed = float(speed)
        self.scroll_x = 0.0

        # top and bottom y values where the player and enemies can walk
        self.path_top = int(screen_height * 0.42)
        self.path_bottom = int(screen_height * 0.76)

    # slows the background down to 0 when the player wins or dies
    def decelerate_to_stop(self, deceleration_rate=0.022):
        self.target_speed = 0.0
        if self.speed > 0:
            self.speed = max(0.0, self.speed - deceleration_rate)

    # moves the background left every frame
    def update(self):
        self.scroll_x -= self.speed
        if self.scroll_x <= -self.width:
            self.scroll_x += self.width

    # draws two copies side by side so the scroll loops seamlessly
    def draw(self, surface, offset_x=0, offset_y=0):
        rel_x = int(self.scroll_x % self.width)
        draw_y = self.offset_y + offset_y
        surface.blit(self.image, (rel_x - self.width + offset_x, draw_y))
        if rel_x < surface.get_width():
            surface.blit(self.image, (rel_x + offset_x, draw_y))