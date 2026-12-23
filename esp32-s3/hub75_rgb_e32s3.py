# SPDX-FileCopyrightText: 2026 Mike Doerr
# SPDX-License-Identifier: MIT
# Matrix Adapter setup code

# Select the type of your RGB Matrix Adapter:
# - "Adafruit-MPS3"    for Adafruit MatrixPortal S3
# - "SeenGreat-ES3-V1" for SeenGreat RGB Matrix Adapter (E) V1.x for ESP32-S3-DevKitC-1-N16 (without PSRAM !!)
# - "SeenGreat-ES3-V2" for SeenGreat RGB Matrix Adapter (E) V2.x for ESP32-S3-DevKitC-1-N16R8 (with PSRAM)
# - "SeenGreat-ES3-RGB-Matrix" for SeenGreat RGB-Matrix-HUB75-S3
# - "WaveShare-ES3-RGB-Matrix" for WaveShare ESP32-S3-RGB-Matrix

import board
import busio

import displayio
import framebufferio
import rgbmatrix

##############

# define some global constants
from micropython import const
H = const(64)
W = const(64)

##############

def adafruit_mps3():
    # Code for ESP32-S3 on Adafruit MatrixPortal S3
    return rgbmatrix.RGBMatrix(
        width=W, height=H, bit_depth=3,
        rgb_pins=[
            board.MTX_R1,
            board.MTX_G1,
            board.MTX_B1,
            board.MTX_R2,
            board.MTX_G2,
            board.MTX_B2
        ],
        addr_pins=[
            board.MTX_ADDRA,
            board.MTX_ADDRB,
            board.MTX_ADDRC,
            board.MTX_ADDRD,
            board.MTX_ADDRE
        ],
        clock_pin=board.MTX_CLK,
        latch_pin=board.MTX_LAT,
        output_enable_pin=board.MTX_OE
    )

def seengreat_esp32s3_v1():
    # Code for ESP32-S3-DevKitC-1 on SeenGreat RGB Matrix Adapter Board V1.x
    return rgbmatrix.RGBMatrix(
        width=W, height=H, bit_depth=3,
        rgb_pins=[
            board.IO37,  # R1
            board.IO6,   # G1
            board.IO36,  # B1
            board.IO35,  # R2
            board.IO5,   # G2
            board.IO0,   # B2
        ],
        addr_pins=[
            board.IO45,  # Addr-A
            board.IO1,   # Addr-B
            board.IO48,  # Addr-C
            board.IO2,   # Addr-D
            board.IO4,   # Addr-E
        ],
        clock_pin=board.IO47,
        latch_pin=board.IO38,
        output_enable_pin=board.IO21
    )

def seengreat_esp32s3_v2():
    # Code for ESP32-S3-DevKitC-1 on SeenGreat RGB Matrix Adapter Board V2.x
    return rgbmatrix.RGBMatrix(
        width=W, height=H, bit_depth=3,
        rgb_pins=[
            board.GPIO18,  # R1
            board.GPIO8,   # G1
            board.GPIO17,  # B1
            board.GPIO16,  # R2
            board.GPIO1,   # G2
            board.GPIO15,  # B2
        ],
        addr_pins=[
            board.GPIO7,   # Addr-A
            board.GPIO48,  # Addr-B
            board.GPIO6,   # Addr-C
            board.GPIO47,  # Addr-D
            board.GPIO2,   # Addr-E
        ],
        clock_pin=board.GPIO5,
        latch_pin=board.GPIO21,
        output_enable_pin=board.GPIO4
    )

def seengreat_esp32s3_rgbmatrix():
    # Code for SeenGreat RGB Matrix Hub75 S3 using YD-ESP32-S3 (N16R8)
    return rgbmatrix.RGBMatrix(
        width=W, height=H, bit_depth=3,
        rgb_pins=[
            board.GPIO5,   # R1
            board.GPIO4,   # G1
            board.GPIO6,   # B1
            board.GPIO15,  # R2
            board.GPIO7,   # G2
            board.GPIO17,  # B2
        ],
        addr_pins=[
            board.GPIO8,   # Addr-A
            board.GPIO18,  # Addr-B
            board.GPIO10,  # Addr-C
            board.GPIO9,   # Addr-D
            board.GPIO16,  # Addr-E
        ],
        clock_pin=board.GPIO12,
        latch_pin=board.GPIO11,
        output_enable_pin=board.GPIO13
    )

def waveshare_esp32s3_rgbmatrix():
    # Code for WaveShare ESP32-S3-RGB-Matrix using ESP32-S3-WROOM2
    return rgbmatrix.RGBMatrix(
        width=W, height=H, bit_depth=3,
        rgb_pins=[
            board.IO4,   # R1
            board.IO5,   # G1
            board.IO6,   # B1
            board.IO7,   # R2
            board.IO15,  # G2
            board.IO16,  # B2
        ],
        addr_pins=[
            board.IO18,  # Addr-A
            board.IO8,   # Addr-B
            board.IO3,   # Addr-C
            board.IO42,  # Addr-D
            board.IO9,   # Addr-E
        ],
        clock_pin=board.IO41,
        latch_pin=board.IO40,
        output_enable_pin=board.IO2
    )

##############

def MatrixSetup(adapter):
    # Release any resources currently in use for the displays
    displayio.release_displays()

    if adapter == "Adafruit-MPS3":
        MATRIX = adafruit_mps3()

    elif adapter == "SeenGreat-ES3-V1":
        MATRIX = seengreat_esp32s3_v1()

    elif adapter == "SeenGreat-ES3-V2":
        MATRIX = seengreat_esp32s3_v2()

    elif adapter == "SeenGreat-ES3-RGB-Matrix":
        MATRIX = seengreat_esp32s3_rgbmatrix()

    elif adapter == "WaveShare-ES3-RGB-Matrix":
        MATRIX = waveshare_esp32s3_rgbmatrix()

    else:
        raise NameError(adapter)

    DISPLAY = framebufferio.FramebufferDisplay(MATRIX, auto_refresh=False)
    return DISPLAY

##############
