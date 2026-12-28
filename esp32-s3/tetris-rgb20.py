# SPDX-FileCopyrightText: 2020 Brian Lough (Original WiFi-Tetris-Clock)
# SPDX-FileCopyrightText: 2024 Adapted for Matrix Portal
# SPDX-FileCopyrightText: 2026 Adapted for multiple ESP32-S3 based Hub75 RGB adapters
#
# SPDX-License-Identifier: MIT

"""
Tetris Clock for Adafruit Matrix Portal S3 (and other adapters)
Adapted from https://github.com/witnessmenow/WiFi-Tetris-Clock

A WiFi clock that displays the time using falling Tetris blocks.

Hardware:
- Adafruit Matrix Portal S3
- 64x64 RGB LED Matrix

Setup:
1. Copy settings.toml.template to settings.toml and fill in your WiFi credentials
2. Copy this file (code.py) to your CIRCUITPY drive
3. Install required libraries (see README.md)

Serial Debug:
Connect via USB and use a serial terminal (e.g., screen, PuTTY, or Mu editor)
at 115200 baud to see debug output.
"""

print("=" * 40)
print("Tetris Clock - Starting up...")
print("=" * 40)

print("[DEBUG] Importing os...")
import os
print("[DEBUG] Importing time...")
import time
print("[DEBUG] Importing board...")
import board
print("[DEBUG] Importing displayio...")
import displayio
print("[DEBUG] Importing rtc...")
import rtc

print("[DEBUG] Importing Graphics stuff...")
import displayio
import framebufferio
import rgbmatrix
import hub75_rgb_e32s3

print("[DEBUG] Importing Network stuff...")
import wifi
import socketpool
import adafruit_ntp
import adafruit_requests
import tzinfo
print("[DEBUG] All imports successful!")

# Helper function to parse boolean from settings.toml string values
def get_bool_env(key, default):
    """Get a boolean value from settings.toml (values are strings)"""
    val = os.getenv(key)
    if val is None:
        return default
    return val.lower() in ("true", "1", "yes")

def get_float_env(key, default):
    """Get a float value from settings.toml"""
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default

def get_int_env(key, default):
    """Get an integer value from settings.toml"""
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default

def get_string_env(key, default):
    """Get a string value from settings.toml"""
    val = os.getenv(key)
    if val is None:
        return default
    return val

# Configuration - loaded from settings.toml with defaults
TWELVE_HOUR_FORMAT = get_bool_env("TWELVE_HOUR_FORMAT", False)
FORCE_REFRESH = get_bool_env("FORCE_REFRESH", True)
BRIGHTNESS = get_float_env("BRIGHTNESS", 0.3)
TIME_SYNC_RETRIES = get_int_env("TIME_SYNC_RETRIES", 3)
TIME_SYNC_RETRY_DELAY = get_int_env("TIME_SYNC_RETRY_DELAY", 7)
TIME_SYNC_INTERVAL = get_int_env("TIME_SYNC_INTERVAL", 975)  # Default 15 minutes (900 seconds)
DAILY_RECONNECT_HOUR = get_int_env("DAILY_RECONNECT_HOUR", 0)
DAILY_RECONNECT_MINUTE = get_int_env("DAILY_RECONNECT_MINUTE", 42)
# string values
RGB_MATRIX_TYPE = os.getenv("RGB_MATRIX_TYPE", "Adafruit-MPS3")
TIME_ZONE = os.getenv("TZ", "Europe/Berlin")
POSIX_TZ = os.getenv("POSIX_TZ", "CET-1CEST,M3.5.0/2,M10.5.0/3")
NTP_SERVER = os.getenv("NTP_SERVER", "de.pool.ntp.org")

# initialize TZinfo cache
OUR_TZ = tzinfo.TZInfo(POSIX_TZ)

# Fixed display constants
DISPLAY_WIDTH = 64
DISPLAY_HEIGHT = 64
BITMAP_WIDTH = 64
BITMAP_HEIGHT = 32
SCALE2 = 2  # Scale factor for blocks (2 = 2x2 pixel blocks)
SCALE1 = 1

print(f"[DEBUG] Configuration loaded:")
print(f"[DEBUG]   RGB_MATRIX_TYPE: {RGB_MATRIX_TYPE}")
print(f"[DEBUG]   TWELVE_HOUR_FORMAT: {TWELVE_HOUR_FORMAT}")
print(f"[DEBUG]   FORCE_REFRESH: {FORCE_REFRESH}")
print(f"[DEBUG]   BRIGHTNESS: {BRIGHTNESS}")
print(f"[DEBUG]   NTP_SERVER: {NTP_SERVER}")
print(f"[DEBUG]   TIME_SYNC_RETRIES: {TIME_SYNC_RETRIES}")
print(f"[DEBUG]   TIME_SYNC_RETRY_DELAY: {TIME_SYNC_RETRY_DELAY}")
print(f"[DEBUG]   TIME_SYNC_INTERVAL: {TIME_SYNC_INTERVAL}")
print(f"[DEBUG]   DAILY_RECONNECT_HOUR: {DAILY_RECONNECT_HOUR}")
print(f"[DEBUG]   DAILY_RECONNECT_MINUTE: {DAILY_RECONNECT_MINUTE}")

# Tetris block colors - matching original library
# Color index in fall instructions: 1=Red, 2=Green, 3=Blue, 4=Yellow, 5=Cyan, 6=Magenta, 7=Orange, 8=White
# Index 0 is Black (background) for our bitmap
TETRIS_COLORS = [
    0x000000,  # 0: Black (background)
    0x800000,  # 1: Red (dimmed)
    0x008000,  # 2: Green (dimmed)
    0x002080,  # 3: Blue (dimmed)
    0x808000,  # 4: Yellow (dimmed)
    0x008080,  # 5: Cyan (dimmed)
    0x800080,  # 6: Magenta (dimmed)
    0x804000,  # 7: Orange (dimmed)
    0x606060,  # 8: White (dimmed)
]

# Color index for background (black)
COLOR_BLACK = 0
COLOR_WHITE = 8

# Fall instructions for each digit
# Original number patterns from TetrisNumbers.h
# Format: (blocktype, color, x_pos, y_stop, num_rot)
# Blocktype: 0=Square, 1=L, 2=J, 3=I, 4=S, 5=Z, 6=T, 7=Corner
# Colors: 1=Red, 2=Green, 3=Blue, 4=Yellow, 5=Cyan, 6=Magenta, 7=Orange, 8=White

NUM_0 = [
    (2, 5, 4, 16, 0), (4, 7, 2, 16, 1), (3, 4, 0, 16, 1), (6, 6, 1, 16, 1),
    (5, 2, 4, 14, 0), (6, 6, 0, 13, 3), (5, 2, 4, 12, 0), (5, 2, 0, 11, 0),
    (6, 6, 4, 10, 1), (6, 6, 0, 9, 1),  (5, 2, 1, 8, 1),  (2, 5, 3, 8, 3)
]

NUM_1 = [
    (2, 5, 4, 16, 0), (3, 4, 4, 15, 1), (3, 4, 5, 13, 3), (2, 5, 4, 11, 2),
    (0, 1, 4, 8, 0)
]

NUM_2 = [
    (0, 1, 4, 16, 0), (3, 4, 0, 16, 1), (1, 3, 1, 16, 3), (1, 3, 1, 15, 0),
    (3, 4, 1, 12, 2), (1, 3, 0, 12, 1), (2, 5, 3, 12, 3), (0, 1, 4, 10, 0),
    (3, 4, 1, 8, 0),  (2, 5, 3, 8, 3),  (1, 3, 0, 8, 1)
]

NUM_3 = [
    (1, 3, 3, 16, 3), (2, 5, 0, 16, 1), (3, 4, 1, 15, 2), (0, 1, 4, 14, 0),
    (3, 4, 1, 12, 2), (1, 3, 0, 12, 1), (3, 4, 5, 12, 3), (2, 5, 3, 11, 0),
    (3, 4, 1, 8, 0),  (1, 3, 0, 8, 1),  (2, 5, 3, 8, 3)
]

NUM_4 = [
    (0, 1, 4, 16, 0), (0, 1, 4, 14, 0), (3, 4, 1, 12, 0), (1, 3, 0, 12, 1),
    (2, 5, 0, 10, 0), (2, 5, 3, 12, 3), (3, 4, 4, 10, 3), (2, 5, 0, 9, 2),
    (3, 4, 5, 10, 1)
]

NUM_5 = [
    (0, 1, 0, 16, 0), (2, 5, 2, 16, 1), (2, 5, 3, 15, 0), (3, 4, 5, 16, 1),
    (3, 4, 1, 12, 0), (1, 3, 0, 12, 1), (2, 5, 3, 12, 3), (0, 1, 0, 10, 0),
    (3, 4, 1, 8, 2),  (1, 3, 0, 8, 1),  (2, 5, 3, 8, 3)
]

NUM_6 = [
    (2, 5, 0, 16, 1), (5, 2, 2, 16, 1), (6, 6, 0, 15, 3), (6, 6, 4, 16, 3),
    (5, 2, 4, 14, 0), (3, 4, 1, 12, 2), (2, 5, 0, 13, 2), (3, 4, 2, 11, 0),
    (0, 1, 0, 10, 0), (3, 4, 1, 8, 0),  (1, 3, 0, 8, 1),  (2, 5, 3, 8, 3)
]

NUM_7 = [
    (0, 1, 4, 16, 0), (1, 3, 4, 14, 0), (3, 4, 5, 13, 1), (2, 5, 4, 11, 2),
    (3, 4, 1, 8, 2),  (2, 5, 3, 8, 3),  (1, 3, 0, 8, 1)
]

NUM_8 = [
    (3, 4, 1, 16, 0), (6, 6, 0, 16, 1), (3, 4, 5, 16, 1), (1, 3, 2, 15, 3),
    (4, 7, 0, 14, 0), (1, 3, 1, 12, 3), (6, 6, 4, 13, 1), (2, 5, 0, 11, 1),
    (4, 7, 0, 10, 0), (4, 7, 4, 11, 0), (5, 2, 0, 8, 1),  (5, 2, 2, 8, 1),
    (1, 3, 4, 9, 2)
]

NUM_9 = [
    (0, 1, 0, 16, 0), (3, 4, 2, 16, 0), (1, 3, 2, 15, 3), (1, 3, 4, 15, 2),
    (3, 4, 1, 12, 2), (3, 4, 5, 12, 3), (5, 2, 0, 12, 0), (1, 3, 2, 11, 3),
    (5, 2, 4, 9, 0),  (6, 6, 0, 10, 1), (5, 2, 0, 8, 1),  (6, 6, 2, 8, 2)
]

NUMBERS = [NUM_0, NUM_1, NUM_2, NUM_3, NUM_4, NUM_5, NUM_6, NUM_7, NUM_8, NUM_9]

# AM/PM letters using simplified block patterns
# Format: list of (x, y) coordinates for each block
LETTER_A = [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2), (0, 3), (1, 3), (0, 4), (1, 4)]
LETTER_P = [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (0, 3), (0, 4)]
LETTER_M = [(0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (1, 1), (2, 2), (3, 1), (4, 0), (4, 1), (4, 2), (4, 3), (4, 4)]

# Distance between digits
TETRIS_DISTANCE_BETWEEN_DIGITS = 7
TETRIS_Y_DROP_DEFAULT = 16


def get_credentials():
    """Get WiFi credentials from settings.toml"""
    print("[DEBUG] Reading credentials from settings.toml...")
    ssid = os.getenv("CIRCUITPY_WIFI_SSID")
    password = os.getenv("CIRCUITPY_WIFI_PASSWORD")

    print(f"[DEBUG] SSID found: {'Yes' if ssid else 'No'}")
    print(f"[DEBUG] Password found: {'Yes' if password else 'No'}")
    print(f"[DEBUG] Timezone: {TIME_ZONE}")
    print(f"[DEBUG] POSIX TZ: {POSIX_TZ}")

    if ssid and password:
        print(f"[DEBUG] Credentials loaded successfully for network: {ssid}")
        return ssid, password, TIME_ZONE

    print("=" * 40)
    print("ERROR: WiFi credentials not found!")
    print("Please create settings.toml from settings.toml.template")
    print("=" * 40)
    raise RuntimeError("WiFi credentials not configured")


class TetrisClock:
    """Main Tetris Clock class using proper Tetris block shapes"""

    def __init__(self):
        print("[DEBUG] TetrisClock.__init__() starting...")

        # Initialize the matrix
        print("[DEBUG] Initializing LED matrix...")
        try:
            self.display = hub75_rgb_e32s3.MatrixSetup(RGB_MATRIX_TYPE)
            # Reduce auto-refresh to prevent flashing
            self.display.auto_refresh = False
            print("[DEBUG] LED matrix initialized successfully!")
        except Exception as e:
            print(f"[ERROR] Failed to initialize LED matrix: {e}")
            raise

        # Create bitmaps for drawing
        print("[DEBUG] Creating display bitmap for time...")
        self.time_bitmap = displayio.Bitmap(BITMAP_WIDTH, BITMAP_HEIGHT, len(TETRIS_COLORS))
        print("[DEBUG] Creating display bitmap for date...")
        self.date_bitmap = displayio.Bitmap(BITMAP_WIDTH, BITMAP_HEIGHT, len(TETRIS_COLORS))
        print("[DEBUG] Creating display bitmap for seconds...")
        self.scnd_bitmap = displayio.Bitmap(BITMAP_WIDTH, 1, len(TETRIS_COLORS))

        # Create the palette
        self.palette = displayio.Palette(len(TETRIS_COLORS))
        for i, color in enumerate(TETRIS_COLORS):
            self.palette[i] = color

        # Create TileGrids and Groups
        self.main_group = displayio.Group()
        self.time_grid = displayio.TileGrid(self.time_bitmap, pixel_shader=self.palette)
        self.time_group = displayio.Group(x=0, y=0)
        self.time_group.append(self.time_grid)
        self.main_group.append(self.time_group)

        self.date_grid = displayio.TileGrid(self.date_bitmap, pixel_shader=self.palette)
        self.date_group = displayio.Group(x=0, y=32)
        self.date_group.append(self.date_grid)
        self.main_group.append(self.date_group)

        self.scnd_grid = displayio.TileGrid(self.scnd_bitmap, pixel_shader=self.palette)
        self.scnd_group = displayio.Group(x=0, y=34)
        self.scnd_group.append(self.scnd_grid)
        self.main_group.append(self.scnd_group)

        self.display.root_group = self.main_group
        self.clear_time_display()
        self.clear_date_display()
        self.show_date = 0
        print("[DEBUG] Display setup complete!")

        # Get credentials and connect to WiFi
        print("[DEBUG] Getting WiFi credentials...")
        ssid, password, self.timezone = get_credentials()

        # Initialize network
        print("[DEBUG] Initializing network with NeoPixel status indicator...")
        #self.network = Network(status_neopixel=board.NEOPIXEL, debug=True)

        print(f"[DEBUG] Connecting to WiFi network: {ssid}")
        try:
            #self.network.connect()
            self.network = wifi.radio.connect(ssid, password)
            print("[DEBUG] WiFi connected successfully!")
        except Exception as e:
            print(f"[ERROR] WiFi connection failed: {e}")
            raise

        # Animation state for each number position (up to 10 positions)
        self.size_of_time = 4
        self.size_of_date = 10
        self.time_states = []
        for _ in range(self.size_of_time):
            self.time_states.append({
                'num_to_draw': -1,
                'fallindex': 0,
                'blockindex': 0,
                'x_shift': 0
            })
        self.date_states = []
        for _ in range(self.size_of_date):
            self.date_states.append({
                'num_to_draw': -1,
                'fallindex': 0,
                'blockindex': 0,
                'x_shift': 0
            })


        self.last_time = ""
        self.show_colon = True
        self.finished_time_animation = True
        self.finished_date_animation = True

        self.last_daily_reconnect_yday = -1  # Track last day of year we did daily reconnect
        # Initialize last_time_sync to current monotonic time to prevent immediate sync on startup
        # The startup sync is done explicitly in run() method
        self.last_time_sync = time.monotonic()
        print("[DEBUG] TetrisClock.__init__() complete!")

    def sync_time_with_retry(self, max_retries=None, retry_delay=None):
        """Sync time with worldtimeapi.org with retry logic for resilience.

        Args:
            max_retries: Number of retry attempts (default from settings)
            retry_delay: Seconds between retries (default from settings)

        Returns:
            True if time sync was successful, False otherwise
        """
        if max_retries is None:
            max_retries = TIME_SYNC_RETRIES
        if retry_delay is None:
            retry_delay = TIME_SYNC_RETRY_DELAY

        for attempt in range(max_retries):
            try:
                # use raw NTP functions to get UTC time
                pool = socketpool.SocketPool(wifi.radio)
                ntp = adafruit_ntp.NTP(pool, server=NTP_SERVER, tz_offset=0)
                rtc.RTC().datetime = ntp.datetime
                utc = time.localtime()
                print(f"[DEBUG] Time synchronized: {utc.tm_hour:02d}:{utc.tm_min:02d}:{utc.tm_sec:02d}")
                # Track when we last synced time
                self.last_time_sync = time.monotonic()
                return True
            except Exception as e:
                print(f"[WARNING] Time sync attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    print(f"[DEBUG] Waiting {retry_delay} seconds before retry...")
                    time.sleep(retry_delay)

        print("[WARNING] All time sync attempts failed, continuing with system time...")
        # Update last_time_sync even on failure to prevent immediate retry spam
        # Will retry again after TIME_SYNC_INTERVAL seconds
        self.last_time_sync = time.monotonic()
        return False

    def reconnect_wifi(self):
        """Reconnect to WiFi network. Used to refresh connection and catch DST changes.

        Returns:
            True if reconnection was successful, False otherwise
        """
        print("[DEBUG] Reconnecting WiFi...")
        try:
            # Reconnect using the network module
            # The adafruit_matrixportal.network handles ESP32 SPI communication
            print("[DEBUG] Reconnecting to WiFi...")
            wifi.radio.connect(ssid, password)
            print("[DEBUG] WiFi reconnected successfully!")
            return True
        except Exception as e:
            print(f"[ERROR] WiFi reconnection failed: {e}")
            return False

    def clear_time_display(self):
        """Clear the display bitmaps"""
        self.time_bitmap.fill(COLOR_BLACK)
        self.scnd_bitmap.fill(COLOR_BLACK)

    def clear_date_display(self):
        """Clear the display bitmaps"""
        self.date_bitmap.fill(COLOR_BLACK)

    def draw_block(self, x, y, color_index, scale=SCALE2):
        """Draw a scaled block at the specified position"""
        for dx in range(scale):
            for dy in range(scale):
                px = x + dx
                py = y + dy
                if 0 <= px < BITMAP_WIDTH and 0 <= py < BITMAP_HEIGHT:
                    if self.show_date > 0:
                        self.date_bitmap[px, py] = color_index
                    else:
                        self.time_bitmap[px, py] = color_index

    def draw_shape(self, blocktype, color_idx, x_pos, y_pos, num_rot, scale=SCALE2):
        """Draw a Tetris shape at the given position with rotation"""
        # Tetris block shapes - each is a list of (dx, dy) offsets from origin
        # Blocks are drawn from bottom-left origin, Y increases upward in game coords
        # but on display Y=0 is top, so we invert

        offset1 = 1 * scale
        offset2 = 2 * scale
        offset3 = 3 * scale

        # Square (O-piece)
        if blocktype == 0:
            self.draw_block(x_pos, y_pos, color_idx, scale)
            self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
            self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
            self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
            return

        # L-Shape
        if blocktype == 1:
            if num_rot == 0:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
            elif num_rot == 1:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos - offset1, color_idx, scale)
            elif num_rot == 2:
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset2, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
            else:  # num_rot == 3
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos - offset1, color_idx, scale)
            return

        # J-Shape (reverse L)
        if blocktype == 2:
            if num_rot == 0:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset2, color_idx, scale)
            elif num_rot == 1:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
            elif num_rot == 2:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset2, color_idx, scale)
            else:  # num_rot == 3
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
            return

        # I-Shape
        if blocktype == 3:
            if num_rot == 0 or num_rot == 2:  # Horizontal
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset3, y_pos, color_idx, scale)
            else:  # Vertical
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset3, color_idx, scale)
            return

        # S-Shape
        if blocktype == 4:
            if num_rot == 0 or num_rot == 2:
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
            else:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos - offset1, color_idx, scale)
            return

        # Z-Shape (reverse S)
        if blocktype == 5:
            if num_rot == 0 or num_rot == 2:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset2, color_idx, scale)
            else:
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
            return

        # T-Shape
        if blocktype == 6:
            if num_rot == 0:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
            elif num_rot == 1:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset2, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
            elif num_rot == 2:
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset2, y_pos - offset1, color_idx, scale)
            else:  # num_rot == 3
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset2, color_idx, scale)
            return

        # Corner-Shape (3 blocks in L corner)
        if blocktype == 7:
            if num_rot == 0:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
            elif num_rot == 1:
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
            elif num_rot == 2:
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)
                self.draw_block(x_pos, y_pos - offset1, color_idx, scale)
            else:  # num_rot == 3
                self.draw_block(x_pos, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos, color_idx, scale)
                self.draw_block(x_pos + offset1, y_pos - offset1, color_idx, scale)

    def set_date(self, date_str, force_refresh=False):
        """Set the date to display with animation"""
        for pos in range(len(date_str)):
            char = date_str[pos]
            if char.isdigit():
                number = int(char)
            else:
                number = -1
            if pos == 0:
                was_dot = False
                x_offset = 0
            else:
                if was_dot:
                    x_offset += 3   # 2
                else:
                    x_offset += TETRIS_DISTANCE_BETWEEN_DIGITS * SCALE1
            if number < 0:
                was_dot = True
            else:
                was_dot = False   
            #print(pos, char, x_offset)

            # Only update if different or forced
            if force_refresh or number != self.date_states[pos]['num_to_draw']:
                self.date_states[pos]['num_to_draw'] = number
                self.date_states[pos]['x_shift'] = x_offset
                self.date_states[pos]['fallindex'] = 0
                self.date_states[pos]['blockindex'] = 0

    def draw_numbers_date(self, x, y_finish):
        """Draw the numbers with falling animation"""
        finished_date_animation = True
        y = y_finish - (TETRIS_Y_DROP_DEFAULT * SCALE1)

        for numpos in range(self.size_of_date):
            state = self.date_states[numpos]
            num = state['num_to_draw']
            if num < 0 or num > 9:
                # draw dot
                x_off = state['x_shift']
                self.date_bitmap[x + x_off, y_finish - 1] = COLOR_WHITE
                continue

            fall_data = NUMBERS[num]
            num_blocks = len(fall_data)
            state = self.date_states[numpos]

            # Draw falling shape
            if state['blockindex'] < num_blocks:
                finished_date_animation = False
                block = fall_data[state['blockindex']]
                blocktype, color, bx, y_stop, num_rot = block

                # Handle rotation animation
                rotations = num_rot
                if rotations == 1:
                    if state['fallindex'] < y_stop // 2:
                        rotations = 0
                elif rotations == 2:
                    if state['fallindex'] < y_stop // 3:
                        rotations = 0
                    elif state['fallindex'] < (y_stop * 2) // 3:
                        rotations = 1
                elif rotations == 3:
                    if state['fallindex'] < y_stop // 4:
                        rotations = 0
                    elif state['fallindex'] < y_stop // 2:
                        rotations = 1
                    elif state['fallindex'] < (y_stop * 3) // 4:
                        rotations = 2

                # Draw the falling block
                self.draw_shape(
                    blocktype, color,
                    x + (bx * SCALE1) + state['x_shift'],
                    y + (state['fallindex'] * SCALE1) - SCALE1,
                    rotations, SCALE1
                )

                state['fallindex'] += 1
                if state['fallindex'] > y_stop:
                    state['fallindex'] = 0
                    state['blockindex'] += 1

            # Draw already dropped shapes
            if state['blockindex'] > 0:
                for i in range(state['blockindex']):
                    block = fall_data[i]
                    blocktype, color, bx, y_stop, num_rot = block
                    self.draw_shape(
                        blocktype, color,
                        x + (bx * SCALE1) + state['x_shift'],
                        y + (y_stop * SCALE1) - SCALE1,
                        num_rot, SCALE1
                    )

        return finished_date_animation

    def set_time(self, time_str, force_refresh=False):
        """Set the time to display with animation"""
        time_str = time_str.replace(":", "")

        for pos in range(self.size_of_time):
            x_offset = pos * TETRIS_DISTANCE_BETWEEN_DIGITS * SCALE2
            if pos >= 2:
                x_offset += 3 * SCALE2  # Extra space for colon

            char = time_str[pos] if pos < len(time_str) else ' '
            number = int(char) if char.isdigit() else -1

            # Only update if different or forced
            if force_refresh or number != self.time_states[pos]['num_to_draw']:
                self.time_states[pos]['num_to_draw'] = number
                self.time_states[pos]['x_shift'] = x_offset
                self.time_states[pos]['fallindex'] = 0
                self.time_states[pos]['blockindex'] = 0

    def draw_numbers_time(self, x, y_finish, display_colon=True):
        """Draw the numbers with falling animation"""
        finished_time_animation = True
        y = y_finish - (TETRIS_Y_DROP_DEFAULT * SCALE2)

        for numpos in range(self.size_of_time):
            num = self.time_states[numpos]['num_to_draw']
            if num < 0 or num > 9:
                continue

            fall_data = NUMBERS[num]
            num_blocks = len(fall_data)
            state = self.time_states[numpos]

            # Draw falling shape
            if state['blockindex'] < num_blocks:
                finished_time_animation = False
                block = fall_data[state['blockindex']]
                blocktype, color, bx, y_stop, num_rot = block

                # Handle rotation animation
                rotations = num_rot
                if rotations == 1:
                    if state['fallindex'] < y_stop // 2:
                        rotations = 0
                elif rotations == 2:
                    if state['fallindex'] < y_stop // 3:
                        rotations = 0
                    elif state['fallindex'] < (y_stop * 2) // 3:
                        rotations = 1
                elif rotations == 3:
                    if state['fallindex'] < y_stop // 4:
                        rotations = 0
                    elif state['fallindex'] < y_stop // 2:
                        rotations = 1
                    elif state['fallindex'] < (y_stop * 3) // 4:
                        rotations = 2

                # Draw the falling block
                self.draw_shape(
                    blocktype, color,
                    x + (bx * SCALE2) + state['x_shift'],
                    y + (state['fallindex'] * SCALE2) - SCALE2,
                    rotations, SCALE2
                )

                state['fallindex'] += 1
                if state['fallindex'] > y_stop:
                    state['fallindex'] = 0
                    state['blockindex'] += 1

            # Draw already dropped shapes
            if state['blockindex'] > 0:
                for i in range(state['blockindex']):
                    block = fall_data[i]
                    blocktype, color, bx, y_stop, num_rot = block
                    self.draw_shape(
                        blocktype, color,
                        x + (bx * SCALE2) + state['x_shift'],
                        y + (y_stop * SCALE2) - SCALE2,
                        num_rot, SCALE2
                    )

        # Draw colon
        self.draw_colon(x, y, display_colon)
        return finished_time_animation

    def draw_colon(self, x, y, show=True):
        """Draw or hide the colon"""
        color = COLOR_WHITE if show else COLOR_BLACK  # White or black
        colon_x = x + (TETRIS_DISTANCE_BETWEEN_DIGITS * 2 * SCALE2)
        colon_size = 2 * SCALE2

        # Upper dot
        for dx in range(colon_size):
            for dy in range(colon_size):
                px = colon_x + dx
                py = y + (8 * SCALE2) + dy
                if 0 <= px < BITMAP_WIDTH and 0 <= py < BITMAP_HEIGHT:
                    self.time_bitmap[px, py] = color
        # Lower dot
        for dx in range(colon_size):
            for dy in range(colon_size):
                px = colon_x + dx
                py = y + (12 * SCALE2) + dy
                if 0 <= px < BITMAP_WIDTH and 0 <= py < BITMAP_HEIGHT:
                    self.time_bitmap[px, py] = color

    def draw_second_bar(self, x_pos, seconds):
        for i in range(seconds+1):
            self.scnd_bitmap[x_pos+i, 0] = COLOR_WHITE
        
    def draw_ampm(self, ampm, x, y):
        """Draw AM or PM indicator in small text on the right side"""
        if not ampm:
            return

        # Simple 3x5 pixel font for A, M, P
        # Each letter is 3 pixels wide, 5 pixels tall
        letter_a = [
            (1, 0),
            (0, 1), (2, 1),
            (0, 2), (1, 2), (2, 2),
            (0, 3), (2, 3),
            (0, 4), (2, 4)
        ]
        letter_m = [
            (0, 0), (4, 0),
            (0, 1), (1, 1), (3, 1), (4, 1),
            (0, 2), (2, 2), (4, 2),
            (0, 3), (4, 3),
            (0, 4), (4, 4)
        ]
        letter_p = [
            (0, 0), (1, 0), (2, 0),
            (0, 1), (2, 1),
            (0, 2), (1, 2), (2, 2),
            (0, 3),
            (0, 4)
        ]

        color = COLOR_WHITE  # White for AM/PM

        # Draw first letter (A or P)
        first_letter = letter_a if ampm == "AM" else letter_p
        for dx, dy in first_letter:
            px = x + dx
            py = y + dy
            if 0 <= px < BITMAP_WIDTH and 0 <= py < BITMAP_HEIGHT:
                self.time_bitmap[px, py] = color

        # Draw M (offset by 4 pixels for A or 4 for P)
        m_offset = 4 if ampm == "AM" else 4
        for dx, dy in letter_m:
            px = x + m_offset + dx
            py = y + dy
            if 0 <= px < BITMAP_WIDTH and 0 <= py < BITMAP_HEIGHT:
                self.time_bitmap[px, py] = color

    def get_time_string(self, hour, minute):
        """Get the current time formatted for display"""
        if TWELVE_HOUR_FORMAT:
            ampm = "AM" if hour < 12 else "PM"
            if hour == 0:
                hour = 12
            elif hour > 12:
                hour -= 12
            time_str = f"{hour:2d}:{minute:02d}"
        else:
            time_str = f"{hour:02d}:{minute:02d}"
            ampm = ""

        return time_str, ampm

    def get_date_string(self, day, month, year):
        """Get the current time formatted for display"""
        if TWELVE_HOUR_FORMAT:
            date_str = f"{year:4d}.{month:02d}.{day:02d}"
        else:
            date_str = f"{day:02d}.{month:02d}.{year:4d}"
        return date_str

    def run(self):
        """Main loop"""
        last_second = -1
        last_minute = -1

        print("[DEBUG] run() method starting...")
        print("[DEBUG] Syncing time with network...")

        # Sync time on startup using worldtimeapi.org with retries
        self.sync_time_with_retry()

        print("[DEBUG] Entering main loop...")

        # Animation position - adjusted for the display
        x_pos = 2  # X position for 12-hour format
        y_finish = 31  # Y finish position
        ampm_x = 55  # X position for AM/PM (right side of display)
        ampm_y = 2   # Y position for AM/PM (top)
        current_ampm = ""

        while True:
            utc = time.time()
            current_time = OUR_TZ.utc_to_local(utc)
            current_second = current_time.tm_sec
            current_minute = current_time.tm_min
            current_hour   = current_time.tm_hour
            current_mday   = current_time.tm_mday
            current_month  = current_time.tm_mon
            current_year   = current_time.tm_year
            current_yday   = current_time.tm_yday

            # Get formatted time and date
            time_str, ampm = self.get_time_string(current_hour, current_minute)
            date_str = self.get_date_string(current_mday, current_month, current_year)

            # Check if minute changed
            if current_minute != last_minute:
                print(f"[DEBUG] Updating display - Time: {time_str} {ampm}")
                self.set_time(time_str, FORCE_REFRESH)
                self.finished_time_animation = False
                current_ampm = ampm
                last_minute = current_minute
                self.show_date = 0

            # Update time animation
            if not self.finished_time_animation:
                self.clear_time_display()
                self.finished_time_animation = self.draw_numbers_time(x_pos, y_finish, self.show_colon)
                self.draw_second_bar(x_pos, current_second)
                # Draw AM/PM indicator
                if TWELVE_HOUR_FORMAT and current_ampm:
                    self.draw_ampm(current_ampm, ampm_x, ampm_y)
                # Manual refresh to prevent flashing
                self.display.refresh()

            # Blink colon every second
            if current_second != last_second:
                self.show_colon = not self.show_colon
                if self.finished_time_animation:
                    y = y_finish - (TETRIS_Y_DROP_DEFAULT * SCALE2)
                    self.draw_colon(x_pos, y, self.show_colon)
                    self.draw_second_bar(x_pos, current_second)
                    # Manual refresh
                    self.display.refresh()
                last_second = current_second

            # Update date display at half past minute
            if current_second == 30 and self.show_date == 0:
                if self.finished_time_animation:
                    print(f"[DEBUG] Updating display - Date: {date_str}")
                    self.set_date(date_str, FORCE_REFRESH)
                    self.finished_date_animation = False
                    self.show_date += 1

            # Update date animation
            if not self.finished_date_animation:
                self.clear_date_display()
                self.finished_date_animation = self.draw_numbers_date(x_pos, y_finish-2)
                self.display.refresh()

            # Daily WiFi reconnection to catch daylight saving time changes
            did_daily_reconnect = False
            if (current_hour == DAILY_RECONNECT_HOUR and
                    current_minute == DAILY_RECONNECT_MINUTE and
                    current_yday != self.last_daily_reconnect_yday):
                print(f"[DEBUG] Daily WiFi reconnection at {DAILY_RECONNECT_HOUR:02d}:{DAILY_RECONNECT_MINUTE:02d}...")
                self.last_daily_reconnect_yday = current_yday
                did_daily_reconnect = True
                if self.reconnect_wifi():
                    # After reconnection, sync time to catch any DST changes
                    self.sync_time_with_retry()

            # Periodic time resync to prevent clock drift
            # Microcontrollers without hardware RTC can drift significantly over time
            # Check if enough time has elapsed since last sync (using monotonic time)
            current_monotonic = time.monotonic()
            time_since_last_sync = current_monotonic - self.last_time_sync
            
            # Resync every TIME_SYNC_INTERVAL seconds (default 15 minutes = 900 seconds)
            # Skip if we just did a successful daily reconnect (which includes time sync)
            if time_since_last_sync >= TIME_SYNC_INTERVAL and not did_daily_reconnect:
                print(f"[DEBUG] Periodic time resync (every {TIME_SYNC_INTERVAL//60} minutes)...")
                self.sync_time_with_retry(max_retries=1)

            time.sleep(0.03)

# Main entry point
if __name__ == "__main__":
    print("[DEBUG] Main entry point reached")
    print("[DEBUG] Creating TetrisClock instance...")
    try:
        clock = TetrisClock()
        print("[DEBUG] TetrisClock instance created, starting run()...")
        clock.run()
    except Exception as e:
        print("=" * 40)
        print(f"[FATAL ERROR] {type(e).__name__}: {e}")
        print("=" * 40)
        print("[DEBUG] The clock has stopped due to an error.")
        print("[DEBUG] Check the error message above for details.")
        # Keep the error visible
        while True:
            time.sleep(1)
