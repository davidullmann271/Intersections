import pygame
import random
import math

# --- Configuration Variables ---
WIDTH, HEIGHT = 1024, 1024

# VISUAL QUALITY
RESOLUTION_MULTIPLIER = 1
LINE_WIDTH = 2
BACKGROUND_COLOR = (240, 238, 234)

# --- PALETTE ---
RAW_PALETTE = {
    'green glaze': (6, 103, 58),
    'green tint': (192, 213, 198),
    'green tone': (124, 155, 139),
    'green shade': (31, 40, 39),

    'blue glaze': (0, 56, 177),
    'blue tint': (114, 142, 190),
    'blue tone': (81, 105, 139),
    'blue shade': (23, 31, 54),

    'red glaze': (141, 70, 30),
    'red tint': (221, 183, 146),
    'red tone': (205, 179, 152),
    'red shade': (62, 43, 28),
}
HRAND = 2
SRAND = 2
LRAND = 4

# --- COLOR ADJUSTMENTS ---
GLOBAL_DARKEN = 0.80

# Line Color: Dark Graphite
LINE_INK_COLOR = (45, 45, 50)
LINE_ALPHA = 230

# MAPPING GROUPS
GROUP_COLORS = {
    0: [
        RAW_PALETTE['green glaze'],
        RAW_PALETTE['green tint'],
        RAW_PALETTE['green tone'],
        RAW_PALETTE['green shade'],
    ],
    1: [
        RAW_PALETTE['blue glaze'],
        RAW_PALETTE['blue tint'],
        RAW_PALETTE['blue tone'],
        RAW_PALETTE['blue shade'],
    ],
    2: [
        RAW_PALETTE['red glaze'],
        RAW_PALETTE['red tint'],
        RAW_PALETTE['red tone'],
        RAW_PALETTE['red shade'],
    ],
}

# PAINT SETTINGS
BLEED_AMOUNT = 2.0
DISTORTION_FREQ = 0.02
PAINT_OPACITY = 230
BRUSH_SIZE = 3

# LOGIC CONSTANTS
GRID_SIZE = 100
MAX_MOVER_COUNT = 3000
STARTER_COUNT = 40
SPAWNS_PER_FRAME = 10
SEGMENT_LENGTH = 8
SPEED = 2
OUTER_MARGIN = 0
INNER_MARGIN = 40
MARGIN_MARGIN = 40
LENGTH_WEIGHT_POWER = 1.2
WALL_MOVER_COUNT = 8
WALL_DISTANCE = 5
ANGLES = [0, 3.1415 / 3, 3.1415 / 3 * 2]

# --- Globals ---
movers = []
spatial_hash = {}
vec = pygame.math.Vector2


class LineSegment:
    def __init__(self, x, y, mover_id, velocity):
        self.start = vec(x, y)
        self.end = vec(x, y)
        self.velocity = vec(velocity)
        self.grown = False
        self.mover_id = mover_id

        angle = math.atan2(self.velocity.y, self.velocity.x)
        self.angle_group = get_angle_group(angle)

        half_step = self.velocity.normalize() * (SEGMENT_LENGTH / 2)
        self.middle = self.start + half_step
        self.add_to_hash()

    def add_to_hash(self):
        cell = self.get_cell()
        if cell not in spatial_hash:
            spatial_hash[cell] = []
        spatial_hash[cell].append(self)

    def grow(self):
        if not self.is_complete():
            self.end += self.velocity
            if self.start.distance_to(self.end) >= SEGMENT_LENGTH:
                direction = (self.end - self.start).normalize()
                self.end = self.start + direction * SEGMENT_LENGTH
                self.grown = True

    def is_complete(self):
        return self.grown

    def display(self, surface):
        if not self.grown: return
        start = self.start * RESOLUTION_MULTIPLIER
        end = self.end * RESOLUTION_MULTIPLIER
        draw_solid_ink_line(surface, start, end)

    def display_clean(self, surface):
        s = self.start * RESOLUTION_MULTIPLIER
        e = self.end * RESOLUTION_MULTIPLIER
        pygame.draw.line(surface, (0, 0, 0), s, e, int(LINE_WIDTH * RESOLUTION_MULTIPLIER))

    def get_cell(self):
        col = int(self.middle.x // GRID_SIZE)
        row = int(self.middle.y // GRID_SIZE)
        return (col, row)

    def find_intersection(self, other):
        p = self.start
        q = other.start
        r = self.end - self.start
        s = other.end - other.start

        r_cross_s = r.cross(s)
        q_minus_p = q - p

        if r_cross_s == 0: return None

        t = q_minus_p.cross(s) / r_cross_s
        u = q_minus_p.cross(r) / r_cross_s

        if 0 <= t <= 1 and 0 <= u <= 1:
            return p + r * t
        return None


def draw_solid_ink_line(surface, start, end):
    """
    Draws a solid, continuous line.
    To make it look like ink, we draw it twice with a tiny offset,
    creating a subtle width variation without dots/dashes.
    """
    width = int(LINE_WIDTH * RESOLUTION_MULTIPLIER)
    color = LINE_INK_COLOR + (LINE_ALPHA,)


    pygame.draw.line(surface, color, start, end, width)

    offset_x = random.uniform(-0.5, 0.5)
    offset_y = random.uniform(-0.5, 0.5)

    s_off = (start.x + offset_x, start.y + offset_y)
    e_off = (end.x + offset_x, end.y + offset_y)

    pygame.draw.line(surface, color, s_off, e_off, max(1, width - 1))


class Mover:
    def __init__(self, x, y, vx, vy, mid, parent_id):
        self.position = vec(x, y)
        self.velocity = vec(vx, vy)
        self.trail = []
        self.current_segment = None
        self.id = mid
        self.stopped = False
        self.distance_traveled = 0
        self.parent_id = parent_id

    def update(self):
        if self.stopped: return

        self.spawn_trail_segment()
        self.position += self.velocity
        self.check_for_intersection()

    def display(self, surface):
        for segment in self.trail:
            segment.display(surface)

    def display_clean(self, surface):
        for segment in self.trail:
            segment.display_clean(surface)

    def check_for_intersection(self):
        nearby_segments = self.get_nearby_segments(self.position)
        for segment in nearby_segments:
            if segment.mover_id != self.id and segment.mover_id != self.parent_id:
                if self.current_segment:
                    intersection = self.current_segment.find_intersection(segment)
                    if intersection:
                        self.current_segment.end = intersection
                        self.stopped = True
                        break

    def get_cell_coords(self, pos):
        col = int(pos.x // GRID_SIZE)
        row = int(pos.y // GRID_SIZE)
        return col, row

    def get_nearby_segments(self, position):
        col, row = self.get_cell_coords(position)
        nearby = []
        for i in range(-1, 2):
            for j in range(-1, 2):
                key = (col + i, row + j)
                if key in spatial_hash:
                    nearby.extend(spatial_hash[key])
        return nearby

    def spawn_trail_segment(self):
        if self.current_segment is None or self.current_segment.is_complete():
            start_pos = self.current_segment.end.copy() if self.current_segment else self.position.copy()
            self.current_segment = LineSegment(start_pos.x, start_pos.y, self.id, self.velocity)
            self.trail.append(self.current_segment)
            self.distance_traveled += SEGMENT_LENGTH
        self.current_segment.grow()


def spawn_walls():
    movers.append(Mover(INNER_MARGIN, INNER_MARGIN, 1, 0, 0, None))
    movers.append(Mover(WIDTH - INNER_MARGIN, INNER_MARGIN, 0, 1, 1, None))
    movers.append(Mover(WIDTH - INNER_MARGIN, HEIGHT - INNER_MARGIN, -1, 0, 2, None))
    movers.append(Mover(INNER_MARGIN, HEIGHT - INNER_MARGIN, 0, -1, 3, None))
    movers.append(Mover(INNER_MARGIN - WALL_DISTANCE, INNER_MARGIN - WALL_DISTANCE, 1, 0, 4, None))
    movers.append(Mover(WIDTH - INNER_MARGIN + WALL_DISTANCE, INNER_MARGIN - WALL_DISTANCE, 0, 1, 5, None))
    movers.append(Mover(WIDTH - INNER_MARGIN + WALL_DISTANCE, HEIGHT - INNER_MARGIN + WALL_DISTANCE, -1, 0, 6, None))
    movers.append(Mover(INNER_MARGIN - WALL_DISTANCE, HEIGHT - INNER_MARGIN + WALL_DISTANCE, 0, -1, 7, None))

    while not all(m.stopped for m in movers[:8]):
        for i in range(8): movers[i].update()


def init_starters():
    for i in range(0, STARTER_COUNT * 2, 2):
        angle = random.choice(ANGLES)
        vx = math.cos(angle) * SPEED
        vy = math.sin(angle) * SPEED
        x = random.uniform(INNER_MARGIN + MARGIN_MARGIN, WIDTH - INNER_MARGIN - MARGIN_MARGIN)
        y = random.uniform(INNER_MARGIN + MARGIN_MARGIN, HEIGHT - INNER_MARGIN - MARGIN_MARGIN)
        base_id = i + WALL_MOVER_COUNT
        movers.append(Mover(x, y, vx, vy, base_id, base_id + 1))
        movers.append(Mover(x, y, -vx, -vy, base_id + 1, base_id))


def spawn_children():
    for _ in range(SPAWNS_PER_FRAME):
        if len(movers) >= MAX_MOVER_COUNT: break

        valid_movers = [m for m in movers if m.distance_traveled > 0]
        if not valid_movers: continue

        total_distance = sum(pow(m.distance_traveled, LENGTH_WEIGHT_POWER) for m in valid_movers)
        if total_distance == 0: continue

        rand_val = random.uniform(0, total_distance)
        selected_mover = None

        for j in range(WALL_MOVER_COUNT, len(movers)):
            mover = movers[j]
            w = pow(mover.distance_traveled, LENGTH_WEIGHT_POWER)
            rand_val -= w
            if rand_val <= 0:
                selected_mover = mover
                break

        if not selected_mover or not selected_mover.trail: continue

        interp_factor = random.uniform(0.05, 0.95)
        p_start = selected_mover.trail[0].start
        p_end = selected_mover.trail[-1].end
        start_pos = p_start.lerp(p_end, interp_factor)

        if (start_pos.x < INNER_MARGIN + 5 or start_pos.x > WIDTH - INNER_MARGIN - 5 or
                start_pos.y < INNER_MARGIN + 5 or start_pos.y > HEIGHT - INNER_MARGIN - 5):
            continue

        angle = math.atan2(selected_mover.velocity.y, selected_mover.velocity.x)
        perp_angle = angle + math.pi / 2
        if random.random() < 0.5: perp_angle += math.pi

        vx = math.cos(perp_angle) * SPEED
        vy = math.sin(perp_angle) * SPEED

        new_mover = Mover(start_pos.x, start_pos.y, vx, vy, len(movers), selected_mover.id)
        movers.append(new_mover)


def get_angle_group(theta):
    deg = math.degrees(theta) % 180
    d0 = min(abs(deg - 0), abs(deg - 90), abs(deg - 180))
    d1 = min(abs(deg - 60), abs(deg - 150))
    d2 = min(abs(deg - 120), abs(deg - 30))
    if d0 <= d1 and d0 <= d2: return 0
    if d1 <= d2: return 1
    return 2


def generate_polygon_color(group_id, centroid):
    options = GROUP_COLORS[group_id]

    seed_val = int(centroid[0] * 99 + centroid[1] * 77)
    random.seed(seed_val)

    base_rgb = random.choice(options)

    base_rgb = (
        int(base_rgb[0] * GLOBAL_DARKEN),
        int(base_rgb[1] * GLOBAL_DARKEN),
        int(base_rgb[2] * GLOBAL_DARKEN)
    )

    c = pygame.Color(*base_rgb)
    h, s, l, a = c.hsla

    h = (h + random.randint(-HRAND, HRAND)) % 360
    s = max(5, min(70, int(s + random.randint(-SRAND, SRAND))))
    l = max(20, min(80, int(l + random.randint(-LRAND, LRAND))))

    c.hsla = (h, s, l, a)
    return c


def process_polygons(detect_surface, destination_surface, width, height):
    try:
        pixels = pygame.PixelArray(detect_surface)
    except ValueError:
        return

    visited = set()

    # 1. ANGLE MAP
    angle_map = pygame.Surface((width, height))
    angle_map.fill((0, 0, 0))
    map_line_width = int(LINE_WIDTH * RESOLUTION_MULTIPLIER) + 4

    for mover in movers:
        if not mover.trail: continue
        group = mover.trail[0].angle_group
        c = (0, 0, 0)
        if group == 0:
            c = (255, 0, 0)
        elif group == 1:
            c = (0, 255, 0)
        else:
            c = (0, 0, 255)
        for seg in mover.trail:
            start_d = seg.start * RESOLUTION_MULTIPLIER
            end_d = seg.end * RESOLUTION_MULTIPLIER
            pygame.draw.line(angle_map, c, start_d, end_d, map_line_width)

    try:
        map_pixels = pygame.PixelArray(angle_map)
    except ValueError:
        return

    # 2. FIND POLYGONS
    stride = 8
    bg_color_int = detect_surface.map_rgb(BACKGROUND_COLOR)

    paint_layer = pygame.Surface((width, height), pygame.SRCALPHA)

    for x in range(int(INNER_MARGIN * RESOLUTION_MULTIPLIER), width - int(INNER_MARGIN * RESOLUTION_MULTIPLIER),
                   stride):
        for y in range(int(INNER_MARGIN * RESOLUTION_MULTIPLIER), height - int(INNER_MARGIN * RESOLUTION_MULTIPLIER),
                       stride):
            if pixels[x, y] == bg_color_int and (x, y) not in visited:

                stack = [(x, y)]
                visited.add((x, y))
                poly_pixels = []
                perimeter_pixels = []
                sum_x, sum_y = 0, 0

                while stack:
                    cx, cy = stack.pop()
                    poly_pixels.append((cx, cy))
                    sum_x += cx
                    sum_y += cy

                    is_edge = False
                    for nx, ny in [(cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)]:
                        if 0 <= nx < width and 0 <= ny < height:
                            if (nx, ny) not in visited:
                                if pixels[nx, ny] == bg_color_int:
                                    visited.add((nx, ny))
                                    stack.append((nx, ny))
                            if pixels[nx, ny] != bg_color_int:
                                is_edge = True
                    if is_edge:
                        perimeter_pixels.append((cx, cy))

                if len(poly_pixels) > 100:
                    centroid = (sum_x / len(poly_pixels), sum_y / len(poly_pixels))

                    # 3. WEIGHTED VOTING
                    votes = {0: 0, 1: 0, 2: 0}
                    for px, py in perimeter_pixels:
                        for dx in range(-3, 4):
                            for dy in range(-3, 4):
                                mx, my = px + dx, py + dy
                                if 0 <= mx < width and 0 <= my < height:
                                    val = map_pixels[mx, my]
                                    if val != 0:
                                        r = (val >> 16) & 0xFF
                                        g = (val >> 8) & 0xFF
                                        b = val & 0xFF
                                        if r > 100: votes[0] += 1
                                        if g > 100: votes[1] += 1
                                        if b > 100: votes[2] += 1

                    votes[0] = votes[0] * 0.7
                    winning_group = max(votes, key=votes.get)

                    # 4. COLOR
                    final_color = generate_polygon_color(winning_group, centroid)
                    r, g, b, _ = final_color

                    # 5. PAINT (More solid fill)
                    random.seed(int(centroid[0] + centroid[1]))

                    for i, (px, py) in enumerate(poly_pixels):
                        if i % 3 != 0: continue

                        noise_x = math.sin(py * DISTORTION_FREQ) * BLEED_AMOUNT
                        noise_y = math.cos(px * DISTORTION_FREQ) * BLEED_AMOUNT

                        jitter_x = random.uniform(-1, 1)
                        jitter_y = random.uniform(-1, 1)

                        dest_x = px + noise_x + jitter_x
                        dest_y = py + noise_y + jitter_y

                        alpha = PAINT_OPACITY + random.randint(-20, 20)

                        pygame.draw.circle(
                            paint_layer,
                            (r, g, b, alpha),
                            (int(dest_x), int(dest_y)),
                            BRUSH_SIZE
                        )

    map_pixels.close()
    pixels.close()

    destination_surface.blit(paint_layer, (0, 0))
    add_grain(destination_surface, width, height)


def add_grain(surface, width, height):
    try:
        pixels = pygame.PixelArray(surface)
    except ValueError:
        return

    for x in range(0, width, 3):
        for y in range(0, height, 3):
            noise = random.randint(-10, 10)
            if noise != 0:
                color = surface.unmap_rgb(pixels[x, y])
                r = max(0, min(255, color.r + noise))
                g = max(0, min(255, color.g + noise))
                b = max(0, min(255, color.b + noise))
                pixels[x, y] = surface.map_rgb((r, g, b))
    pixels.close()


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Generative Canvas - Darker Palette")
    clock = pygame.time.Clock()

    canvas_w = int(WIDTH * RESOLUTION_MULTIPLIER)
    canvas_h = int(HEIGHT * RESOLUTION_MULTIPLIER)

    # 1. Detection Surface (Invisible, High Contrast)
    detect_surf = pygame.Surface((canvas_w, canvas_h))
    detect_surf.fill(BACKGROUND_COLOR)

    # 2. Painting Surface (Visible)
    paint_surf = pygame.Surface((canvas_w, canvas_h))
    paint_surf.fill(BACKGROUND_COLOR)

    # 3. Line Overlay (Transparent)
    line_surf = pygame.Surface((canvas_w, canvas_h), pygame.SRCALPHA)

    spawn_walls()
    init_starters()

    # Initial Draw
    for m in movers[:WALL_MOVER_COUNT]:
        m.display_clean(detect_surf)

    running = True
    processed = False

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    movers.clear()
                    spatial_hash.clear()
                    detect_surf.fill(BACKGROUND_COLOR)
                    paint_surf.fill(BACKGROUND_COLOR)
                    line_surf.fill((0, 0, 0, 0))
                    spawn_walls()
                    init_starters()
                    processed = False
                    print("Reset.")

        if not processed:
            active_movers = False
            for mover in movers:
                if not mover.stopped:
                    mover.update()
                    if mover.current_segment:
                        mover.current_segment.display_clean(detect_surf)
                    active_movers = True

            if len(movers) < MAX_MOVER_COUNT:
                spawn_children()

            if not active_movers and len(movers) > STARTER_COUNT:
                print("Simulation finished. Painting...")

                # 1. Prep Detection
                detect_surf.fill(BACKGROUND_COLOR)
                for m in movers: m.display_clean(detect_surf)

                # 2. Paint
                process_polygons(detect_surf, paint_surf, canvas_w, canvas_h)

                # 3. Lines
                line_surf.fill((0, 0, 0, 0))
                for m in movers: m.display(line_surf)

                processed = True
                print("Done.")

        if not processed:
            scaled = pygame.transform.smoothscale(detect_surf, (WIDTH, HEIGHT))
            screen.blit(scaled, (0, 0))
        else:
            scaled_paint = pygame.transform.smoothscale(paint_surf, (WIDTH, HEIGHT))
            scaled_lines = pygame.transform.smoothscale(line_surf, (WIDTH, HEIGHT))
            screen.blit(scaled_paint, (0, 0))
            screen.blit(scaled_lines, (0, 0))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


if __name__ == "__main__":
    main()