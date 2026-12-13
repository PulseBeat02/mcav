# This file is part of mcav, a media playback library for Java
# Copyright (C) Brandon Li <https://brandonli.me/>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

import argparse
import hashlib
import json
import logging
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from collections import Counter
from collections.abc import Callable, Generator, Iterator, Sequence
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, IO, NamedTuple, TYPE_CHECKING

import numpy

if TYPE_CHECKING:
    import moderngl

SUCCESS_EXIT_CODE: int = 0
FAILURE_EXIT_CODE: int = 1

TOOLS_DIRECTORY_DEPTH: int = 4

REPOSITORY_ROOT: Path = Path(__file__).resolve().parents[TOOLS_DIRECTORY_DEPTH]

LINE_SEPARATOR: str = "\n"
WORD_SEPARATOR: str = " "
LIST_SEPARATOR: str = ","
CLAUSE_SEPARATOR: str = "; "
SIZE_SEPARATOR: str = "x"

JSON_INDENT: int = 1
REPORT_INDENT: int = 2

PERCENT: int = 100

QUALITY_DECIMALS: int = 4
MEASUREMENT_DECIMALS: int = 6
SECONDS_DECIMALS: int = 1

BITS_PER_MEGABIT: float = 1000000.0

DECIBELS_PER_BEL: int = 10
IDENTICAL_PSNR: float = 99.0

BYTE_VALUES: int = 256

STANDARD_ERROR_TAIL_CHARACTERS: int = 2000

BD_RATE_FIT_DEGREE: int = 3
BD_RATE_MINIMUM_POINTS: int = 4
BD_RATE_DECIMALS: int = 3

# Mirrors Mcv3Decoder and TransportPages.
VERSION: int = 3
VERSION_OFFSET: int = 4
WIDTH_OFFSET: int = 8
FRAME_ID_OFFSET: int = 12
REFERENCE_ID_OFFSET: int = 16
HEADER_BYTES: int = 20

MINIMUM_FRAME_BYTES: int = HEADER_BYTES
MAXIMUM_FRAME_BYTES: int = 131071

KEYFRAME: int = 1

ID_MASK: int = 0xFFFFFFFF
ID_HALF_RANGE: int = 0x80000000

WORD_BYTES: int = 4
BITS_PER_BYTE: int = 8
BIT_ORDER: str = "little"

CHANNELS: int = 3
MAXIMUM_CHANNEL: int = 255
SOLID_BYTES: int = CHANNELS

SUPERBLOCK_SIZE: int = 32
BLOCK_SIZES: int = 3
MASK_BITS: int = 32
DIRECTORY_GROUPS: int = 8
WALK_STRIDE: int = 8

SYMBOL_BITS: int = 6
ALPHABET_SIZE: int = 1 << SYMBOL_BITS
MAP_SIDE: int = 128
PAGE_SYMBOLS: int = MAP_SIDE * MAP_SIDE

PAGE_MAGIC: bytes = b"MCP3"
PAGE_VERSION: int = 1
PAGE_HEADER: struct.Struct = struct.Struct("<4sBBHIIHHIII")
PAGE_CRC_OFFSET: int = 28
PAGE_CRC_BYTES: int = 4
MAXIMUM_PAGE_FLAGS: int = KEYFRAME
PAGE_CAPACITY: int = PAGE_SYMBOLS * SYMBOL_BITS // BITS_PER_BYTE - PAGE_HEADER.size

FFMPEG_COMMAND: str = "ffmpeg"
FFPROBE_COMMAND: str = "ffprobe"
JAVA_COMMAND: str = "java"
JFR_COMMAND: str = "jfr"

HIDE_BANNER_FLAG: str = "-hide_banner"
NO_STANDARD_INPUT_FLAG: str = "-nostdin"
VERBOSITY_FLAG: str = "-v"
LOG_LEVEL_FLAG: str = "-loglevel"
VERBOSE_LOG_LEVEL: str = "verbose"
ERROR_LOG_LEVEL: str = "error"
OVERWRITE_FLAG: str = "-y"

FORMAT_FLAG: str = "-f"
RAW_VIDEO_FORMAT: str = "rawvideo"
NULL_FORMAT: str = "null"
RAW_PIXEL_FORMAT_FLAG: str = "-pixel_format"
PIXEL_FORMAT_FLAG: str = "-pix_fmt"
RGB_PIXEL_FORMAT: str = "rgb24"
YUV_PIXEL_FORMAT: str = "yuv420p"
VIDEO_SIZE_FLAG: str = "-video_size"
FRAME_SIZE_FLAG: str = "-s"
FRAME_RATE_FLAG: str = "-framerate"
RATE_FLAG: str = "-r"
INPUT_FLAG: str = "-i"
STANDARD_STREAM: str = "-"

FRAME_COUNT_FLAG: str = "-frames:v"
NO_AUDIO_FLAG: str = "-an"
FRAME_RATE_MODE_FLAG: str = "-fps_mode"
PASSTHROUGH_FRAME_RATE_MODE: str = "passthrough"
FILTER_GRAPH_FLAG: str = "-lavfi"
VERSION_FLAG: str = "-version"

VIDEO_CODEC_FLAG: str = "-c:v"
X264_ENCODER: str = "libx264"
PRESET_FLAG: str = "-preset"
CONSTANT_RATE_FACTOR_FLAG: str = "-crf"
KEYFRAME_INTERVAL_FLAG: str = "-g"

SELECT_STREAMS_FLAG: str = "-select_streams"
FIRST_VIDEO_STREAM: str = "v:0"
SHOW_ENTRIES_FLAG: str = "-show_entries"
LATENCY_PROBE_ENTRIES: str = "stream=width,height:frame=pts_time"
OUTPUT_FORMAT_FLAG: str = "-of"
JSON_FORMAT: str = "json"
FFPROBE_STREAMS_KEY: str = "streams"

CLASSPATH_FLAG: str = "-cp"
NATIVE_ACCESS_FLAG: str = "--enable-native-access=ALL-UNNAMED"
JAVA_HEAP_FLAG: str = "-Xmx8g"
MCV3_TOOLS_CLASS: str = "me.brandonli.mcav.bukkit.media.mcv3.Mcv3Tools"
MCV3_TOOLS_SIMPLE_NAME: str = "Mcv3Tools"
BENCHMARK_COMMAND: str = "bench"
SHADER_COMPILE_COMMAND: str = "shader-compile"
POST_ONLY_FLAG: str = "--post-only"
ALPHABET_COMMAND: str = "alphabet"
DIGESTS_COMMAND: str = "digests"
PAGES_COMMAND: str = "pages"
SOLID_FRAMES_COMMAND: str = "solid-frames"

RGB_FLAG: str = "--rgb"
REJECTED_TOKEN: str = "reject"
FRAME_FIELD_SEPARATOR: str = ":"

JFR_PRINT_COMMAND: str = "print"
JFR_JSON_FLAG: str = "--json"
JFR_EVENTS_FLAG: str = "--events"
SEND_EVENT: str = "me.brandonli.mcav.Mcv3Send"
FRAME_EVENT: str = "me.brandonli.mcav.Mcv3Frame"

JFR_RECORDING_KEY: str = "recording"
JFR_EVENTS_KEY: str = "events"
JFR_VALUES_KEY: str = "values"

FRAME_ID_FIELD: str = "frameId"
KEYFRAME_FIELD: str = "keyframe"
BYTES_FIELD: str = "bytes"
COLORS_FIELD: str = "colors"
ARRIVED_FIELD: str = "arrived"
SENT_FIELD: str = "sent"
SENT_TO_FIELD: str = "sentTo"
BEHIND_FIELD: str = "behind"
WAITING_FIELD: str = "waiting"
BACKLOG_FIELD: str = "backlog"
FINGERPRINT_FIELD: str = "fingerprint"

FFMPEG_OPTION: str = "--ffmpeg"
JAVA_OPTION: str = "--java"
SOURCE_OPTION: str = "--source"
WIDTH_OPTION: str = "--width"
HEIGHT_OPTION: str = "--height"
FRAMES_OPTION: str = "--frames"
FRAMES_PER_SECOND_OPTION: str = "--fps"
OUTPUT_OPTION: str = "--out"
SLOTS_OPTION: str = "--slots"
BACKEND_OPTION: str = "--backend"
PACK_OPTION: str = "--pack"
SPIRV_OPTION: str = "--spirv"
TEXT_SHADERS_OPTION: str = "--text-shaders"
WINDOW_OPTION: str = "--window"
JSON_OPTION: str = "--json"
CLASSPATH_OPTION: str = "--classpath"

SPIRV_USAGE_NAME: str = "CLASSPATH"

EGL_BACKEND: str = "egl"
GLX_BACKEND: str = "glx"

GL_RENDERER_KEY: str = "GL_RENDERER"
GL_VERSION_KEY: str = "GL_VERSION"

VMAF_FRAMES_KEY: str = "frames"
VMAF_METRICS_KEY: str = "metrics"
VMAF_SCORE_KEY: str = "vmaf"

SOURCES_KEY: str = "sources"
SOURCE_KEY: str = "source"
CODECS_KEY: str = "codecs"
LEGACY_CODECS_KEY: str = "points"
CODEC_KEY: str = "codec"
QUALITY_KEY: str = "quality"
CONTAINER_RATE_KEY: str = "container_mbps"
ZLIB_RATE_KEY: str = "zlib_mbps"
VMAF_MEAN_KEY: str = "vmaf_mean"
VMAF_MINIMUM_KEY: str = "vmaf_min"

BD_RATE_KEY: str = "bd_rate"
BD_RATE_MEAN_KEY: str = "mean"
FEATURE_ID_KEY: str = "id"
FEATURE_NAME_KEY: str = "name"

CODEC_CURVES_QUALITY_PLACEHOLDER: str = "{q}"

X264_CODEC: str = "x264"
MCV3_CODEC: str = "mcv3"

PROXY_SOURCE: str = "proxy30"
GAMEPLAY_SOURCE: str = "gameplay30"

TOTAL_TIMING_NAME: str = "total"

DOCUMENTATION_IMAGES_PATH: str = "mcav-docs/images/mcv3"
ASSETS_NAME: str = "assets"
SHADER_INCLUDE_PATH: str = "shaders/include"
SHADER_POST_PATH: str = "assets/mcav/shaders/post"
COMPILED_SHADERS_NAME: str = "glsl"
GENERATED_INCLUDES_NAME: str = "generated"
SPIRV_DIRECTORY_PREFIX: str = "mcv3-spirv-"
MCV3_TOOLS_CLASSPATH_PATH: str = "mcav-bukkit/build/mcv3-tools-classpath.txt"

SCREENSHOT_GLOB: str = "*.png"

PARTIAL_SUFFIX: str = ".partial"
RAW_SUFFIX: str = ".rgb"
FRAGMENT_SHADER_SUFFIX: str = ".fsh"
VERTEX_SHADER_SUFFIX: str = ".vsh"

REFERENCE_PICTURES_NAME: str = "ref.rgb"
DISTORTED_PICTURES_NAME: str = "dis.rgb"
DECODED_PICTURES_NAME: str = "decoded.rgb"
VMAF_LOG_NAME: str = "vmaf.json"

JAVA_PICTURES_NAME: str = "pictures.rgb"
JAVA_PAGES_NAME: str = "pages.bin"
RESTART_ARCHIVE_NAME: str = "restart.mcs"

CHAIN_NAME: str = "chain.json"
CODEC_CURVES_DATA_NAME: str = "codec_curves.json"
ABLATION_DATA_NAME: str = "ablation.json"

CODECS_FIGURE_NAME: str = "codecs.png"
FEATURES_FIGURE_NAME: str = "features.png"

RESOURCE_NAMESPACE_SEPARATOR: str = ":"
RESOURCE_PATH_SEPARATOR: str = "/"

SCREENQUAD_PROGRAM: str = "minecraft:core/screenquad"
BLIT_SHADER: str = "minecraft:post/blit"
MCAV_SHADER_PREFIX: str = "mcav:post/"
KEY_SHADER_PREFIX: str = "key/"

SCREEN_INCLUDE: str = "mcav:mcv3_screen.glsl"
KEY_SCREEN_INCLUDE: str = "mcav:mcv3_screen_key.glsl"
CONFIGURATION_INCLUDE: str = "mcav:mcv3_config.glsl"

PREDICTED_BANK_DECLARATION: str = "const bool MCV3_KEY_BANK = false;"
KEY_BANK_DECLARATION: str = "const bool MCV3_KEY_BANK = true;"

TARGETS_KEY: str = "targets"
PASSES_KEY: str = "passes"
INPUTS_KEY: str = "inputs"
TARGET_KEY: str = "target"
OUTPUT_KEY: str = "output"

PREVIOUS_TARGET: str = "previous"
STATUS_TARGET: str = "status"
STATE_TARGET: str = "state"
SCREEN_TARGET: str = "mcav:mcv3_screen"
MCV3_TARGET_PREFIX: str = "mcv3_"

COPY_STEP: str = "mcv3_copy"
DECODE_STEP: str = "mcv3_decode"
BLIT_INPUT_SAMPLER: str = "In"

BLIT_STEP_PREFIX: str = "blit "
STEP_TARGET_SEPARATOR: str = " -> "

SAMPLER_SUFFIX: str = "Sampler"
BYTES_HEIGHT_PLACEHOLDER: str = "BYTES_HEIGHT"
TOTAL_SLOTS_DECLARATION_PREFIX: str = "const int MCV3_TOTAL_SLOTS = "

DIMENSIONS_FORMAT: str = "<HH"
FRAME_IDS_FORMAT: str = "<II"
LENGTH_FORMAT: str = "<I"
LENGTH_BYTES: int = 4
FLOAT_FORMAT: str = "<f"

STRIP_MAGIC: bytes = b"MCV"

FONT_MANAGER_LOGGER: str = "matplotlib.font_manager"

MARKDOWN_CELL_SEPARATOR: str = " | "
MARKDOWN_ROW_END: str = " |"
MARKDOWN_HEADER_RULE: str = "|---|"
MARKDOWN_RIGHT_ALIGNED_RULE: str = "---:|"
MARKDOWN_RIGHT_ALIGNED_HEADER_RULE: str = "|---:|"

COUNTER_VIDEO_PRESET: str = "veryfast"
COUNTER_VIDEO_CONSTANT_RATE_FACTOR: str = "12"
COUNTER_VIDEO_KEYFRAME_SECONDS: int = 2
COUNTER_VIDEO_THRESHOLD: int = 128

LUMA_RED_WEIGHT: float = 0.299
LUMA_GREEN_WEIGHT: float = 0.587
LUMA_BLUE_WEIGHT: float = 0.114

SSIM_BLOCK: int = 8
SSIM_LUMINANCE_FACTOR: float = 0.01
SSIM_CONTRAST_FACTOR: float = 0.03

CAPTURE_CHECK_DEFAULT_TOP: int = 13

DEFAULT_WIDTH: int = 1920
DEFAULT_HEIGHT: int = 1080

RATE_QUALITY_DEFAULT_FRAMES: int = 60
RATE_QUALITY_DEFAULT_FRAMES_PER_SECOND: int = 60

GL_VERSION: int = 330

DEFAULT_SLOTS: int = 4

RGBA_CHANNELS: int = 4
ALPHA_CHANNEL: int = 3

RGB_MODE: str = "RGB"

TRIANGLE_VERTICES: int = 3

SHADER_CHECK_CELL_SIZE: int = 8
SHADER_CHECK_BYTES_WIDTH: int = 128
SHADER_CHECK_PAGE_TEXELS: int = 4
SHADER_CHECK_CRC_TEXELS: int = 64

SHADER_CHECK_PAGE_NUMBER_FIRST_BIT: int = 128
SHADER_CHECK_PAGE_NUMBER_BITS: int = 16

SHADER_CHECK_PAGE_TYPE_FIRST_BIT: int = 48
SHADER_CHECK_PAGE_TYPE_BITS: int = 16

SHADER_CHECK_BANKS: int = 2

DESCRIPTOR_BYTES: int = 1
TRIVIAL_ROOT_BYTES: int = DESCRIPTOR_BYTES + SOLID_BYTES

VERSION_2_FLAGS_OFFSET: int = 6

SHADER_CHECK_STATE_FORMAT: str = "<4I"
STATE_HELD_ID_FIELD: int = 1
STATE_COMMITS_FIELD: int = 3

SHADER_TIMING_TOP_LEFT: tuple[float, float, float] = (-3.0, 1.5, -3.0)
SHADER_TIMING_RIGHT: tuple[float, float, float] = (1.0, 0.0, 0.0)
SHADER_TIMING_DOWN: tuple[float, float, float] = (0.0, -1.0, 0.0)
SHADER_TIMING_CELLS: tuple[float, float] = (6.0, 3.0)

SHADER_TIMING_FIRST_FLOAT_PIXEL: int = 2
SHADER_TIMING_PIXELS_PER_FLOAT: int = 2

SHADER_TIMING_WARM_UP_FRAMES: int = 20
SHADER_TIMING_DEFAULT_ROUNDS: int = 3
SHADER_TIMING_MINIMUM_ROUNDS: int = 2
SHADER_TIMING_DEFAULT_REPEATS: int = 5

MILLISECONDS_PER_SECOND: float = 1000.0
NANOSECONDS_PER_MILLISECOND: float = 1000000.0

MEDIAN_PERCENTILE: int = 50
TAIL_PERCENTILE: int = 95

STRIP_CHECK_MARGIN: int = 8
STRIP_CHECK_EXTRA_SQUARES: int = 5

STRIP_CHECK_PRINTED_FAILURES: int = 20

STRIP_CHECK_DEFAULT_SCREENS: int = 1

STRIP_FIT_CHECK_SEED: int = 7
STRIP_FIT_CHECK_TOTAL_CHECKS: int = 7

STRIP_FIT_CHECK_UNFIT_SCREENS: tuple[tuple[int, int], tuple[int, int]] = ((160, 90), (64, 400))
STRIP_FIT_CHECK_FIT_SCREEN: tuple[int, int] = (854, 480)

SHADER_CHECK_TARGET_PREFIX: str = "mcav:mcv3_"

CAPTURE_CHECK_FRAME_RATE: int = 30

LATENCY_LUMA_GREEN_WEIGHT: int = 2
LATENCY_LUMA_WEIGHT_TOTAL: int = 4

LATENCY_PRINTED_DIGITS: int = 3

CHARTS_FONT_SIZE: float = 10.5
CHARTS_TITLE_FONT_SIZE: float = 11.5
CHARTS_LEGEND_FONT_SIZE: int = 10
CHARTS_SMALL_FONT_SIZE: float = 9.5
CHARTS_BAR_LABEL_FONT_SIZE: float = 8.5

CHARTS_DOTS_PER_INCH: int = 120

CHARTS_CURVE_LINE_WIDTH: float = 1.6
CHARTS_AXIS_LINE_WIDTH: float = 0.8
CHARTS_GRID_LINE_WIDTH: float = 0.6

CHARTS_MARKER_SIZE: float = 5.5
CHARTS_MARKER_EDGE_WIDTH: float = 0.8

CHARTS_GRID_LAYER: int = 0
CHARTS_BACK_LAYER: int = 2
CHARTS_FRONT_LAYER: int = 3
CHARTS_LABEL_LAYER: int = 4

CHARTS_CODECS_FIGURE_SIZE: tuple[int, float] = (8, 9.6)
CHARTS_LOWEST_SCORE: int = 20
CHARTS_HIGHEST_SCORE: int = 102
CHARTS_RATE_MARGIN: float = 0.18
CHARTS_LEGEND_HEIGHT: float = 0.04

CHARTS_OUTLIER_RATIO: float = 2.5
CHARTS_CLIPPED_HEADROOM: float = 1.35
CHARTS_MINIMUM_CLIPPED_LIMIT: int = 10
CHARTS_CLIPPED_MARGIN: float = 1.02

CHARTS_BAR_HEIGHT: float = 0.38
CHARTS_BAR_GAP: float = 0.02
CHARTS_BAR_LABEL_OFFSET: tuple[int, int] = (-4, 0)

CHARTS_FEATURES_WIDTH: float = 9.5
CHARTS_FEATURES_ROW_HEIGHT: float = 0.55
CHARTS_FEATURES_BASE_HEIGHT: float = 1.6

HASH_CHUNK_BYTES: int = 1 << 20

VMAF_THREADS: int = 8

SYMBOLS_PER_PIXEL: int = 4
SYMBOL_MASK: int = (1 << SYMBOL_BITS) - 1
SYMBOL_SHIFTS: tuple[int, ...] = tuple(index * SYMBOL_BITS for index in range(SYMBOLS_PER_PIXEL))
PAGE_PIXELS: int = PAGE_SYMBOLS // SYMBOLS_PER_PIXEL

SHADER_CHECK_RED: tuple[int, int, int] = (201, 19, 31)
SHADER_CHECK_GREEN: tuple[int, int, int] = (7, 231, 49)
SHADER_CHECK_BLUE: tuple[int, int, int] = (23, 57, 211)

SHADER_CHECK_RESTART_CASES: tuple[
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
    tuple[int, int, tuple[int, int, int], bool, tuple[int, int, int]],
] = (
    (100, 100, SHADER_CHECK_BLUE, True, SHADER_CHECK_BLUE),
    (7, 7, SHADER_CHECK_RED, True, SHADER_CHECK_RED),
    (7, 7, SHADER_CHECK_GREEN, False, SHADER_CHECK_RED),
    (6, 7, SHADER_CHECK_GREEN, False, SHADER_CHECK_RED),
    (0x80000007, 7, SHADER_CHECK_GREEN, False, SHADER_CHECK_RED),
    (8, 100, SHADER_CHECK_GREEN, False, SHADER_CHECK_RED),
    (8, 7, SHADER_CHECK_GREEN, True, SHADER_CHECK_GREEN),
    (0, 0, SHADER_CHECK_BLUE, True, SHADER_CHECK_BLUE),
    (1, 0, SHADER_CHECK_RED, True, SHADER_CHECK_RED),
)

SHADER_TIMING_FIELD_OF_VIEW: float = 70.0
SHADER_TIMING_ASPECT_RATIO: float = 16 / 9
SHADER_TIMING_NEAR: float = 0.05
SHADER_TIMING_FAR: float = 1000.0

DESCRIPTOR_MARKER: int = 0xA1

CHARTS_LABEL_PLACEMENTS: dict[str, tuple[tuple[int, int], str]] = {"vp9": ((7, -1), "left"), MCV3_CODEC: ((0, -13), "center")}
CHARTS_DEFAULT_LABEL_PLACEMENT: tuple[tuple[int, int], str] = ((-7, -1), "right")

CODEC_CURVES_CODECS: dict[str, dict[str, Sequence[str]]] = {
    "x264": {
        "container": "mkv",
        "arguments": ["-c:v", "libx264", "-preset", "veryslow", "-crf", "{q}", "-pix_fmt", "yuv420p"],
    },
    "vp9": {
        "container": "webm",
        "arguments": [
            "-c:v",
            "libvpx-vp9",
            "-crf",
            "{q}",
            "-b:v",
            "0",
            "-deadline",
            "good",
            "-cpu-used",
            "0",
            "-row-mt",
            "1",
            "-pix_fmt",
            "yuv420p",
        ],
    },
    "av1": {
        "container": "mkv",
        "arguments": [
            "-c:v",
            "libaom-av1",
            "-crf",
            "{q}",
            "-b:v",
            "0",
            "-cpu-used",
            "6",
            "-row-mt",
            "1",
            "-pix_fmt",
            "yuv420p",
        ],
    },
}

CODEC_CURVES_VERSION_PATTERNS: dict[str, object] = {
    "x264": re.compile(rb"x264 - core \d+ r\d+ \w+"),
    "vp9": re.compile(r"\[libvpx-vp9 @ [^\]]+\] (v\d[^\s]*)"),
    "av1": re.compile(r"\[libaom-av1 @ [^\]]+\] (\d+\.\d+\.\d+[^\s]*)"),
}

COUNTER_VIDEO_BITS: int = 20
COUNTER_VIDEO_BLOCK: int = 32
COUNTER_VIDEO_SYNCHRONIZATION_BITS: tuple[int, int, int, int] = (1, 0, 1, 0)

CLASSPATH_HELP: str = (
    "the classpath that runs Mcv3Tools for pictures and pages; defaults to the contents of "
    "mcav-bukkit/build/mcv3-tools-classpath.txt"
)
SPIRV_HELP: str = (
    "run compiled Mcv3Tools shader-compile; use the test runtime classpath from "
    "mcav-bukkit/build/mcv3-tools-classpath.txt"
)
TEXT_SHADERS_HELP: str = (
    "draw the page and anchor maps through the pack's text shaders and compare their strip with the model's; the "
    "classpath (mcav-bukkit/build/mcv3-tools-classpath.txt) runs Mcv3Tools alphabet"
)

shader_check_pack: Path = REPOSITORY_ROOT / "mcav-bukkit/src/main/resources/mcav/mcv3/pack"
shader_check_screen: tuple[int, int] = (DEFAULT_WIDTH, DEFAULT_HEIGHT)
SHADER_CHECK_STREAM_ID: int = 7
SHADER_CHECK_IDLE_STREAM_ID: int = 1
shader_check_screen_index: int = 0
shader_check_first_slot: int = 0
SHADER_CHECK_IDLE_SLOTS: int = 8

INCLUDE_DIRECTIVE_PATTERN: re.Pattern[str] = re.compile(r"^#include <([^>]+)>", re.MULTILINE)

SHADER_CHECK_VERTEX: str = """#version 330
#extension GL_ARB_separate_shader_objects : require
layout(location = 0) out vec2 texCoord;
void main() {
    vec2 uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(uv * vec2(2, 2) + vec2(-1, -1), 0, 1);
    texCoord = uv;
}
"""

SHADER_CHECK_BLIT: str = """#version 330
#extension GL_ARB_separate_shader_objects : require
uniform sampler2D InSampler;
layout(location = 0) out vec4 fragColor;
void main() {
    fragColor = texelFetch(InSampler, ivec2(gl_FragCoord.xy), 0);
}
"""

TEXT_SHADER_PATH: str = "assets/minecraft/shaders/core/text"
ALPHABET_INCLUDE: str = "mcav:mcv3_alphabet.glsl"
ALPHABET_TABLE_PATTERN: re.Pattern[str] = re.compile(r"\]\(([^)]*)\)")
ALPHABET_ENTRY_PATTERN: re.Pattern[str] = re.compile(r"\d+")
NO_SYMBOL_ENTRY: int = 0xFFFFFFFF

# Plain uniforms stand in for Minecraft's blocks; page and descriptor writes use neither fog nor the lightmap.
TEXT_SHADER_MINECRAFT_INCLUDES: dict[str, str] = {
    "minecraft:dynamictransforms.glsl": "uniform mat4 ModelViewMat;\nuniform vec4 ColorModulator;\n",
    "minecraft:projection.glsl": "uniform mat4 ProjMat;\n",
    "minecraft:globals.glsl": "uniform vec2 ScreenSize;\n",
    "minecraft:fog.glsl": """uniform vec4 FogColor;
uniform float FogEnvironmentalStart;
uniform float FogEnvironmentalEnd;
uniform float FogRenderDistanceStart;
uniform float FogRenderDistanceEnd;
float fog_spherical_distance(vec3 position) {
    return length(position);
}
float fog_cylindrical_distance(vec3 position) {
    return length(position.xz);
}
vec4 apply_fog(vec4 color, float sphericalDistance, float cylindricalDistance, float environmentalStart,
               float environmentalEnd, float renderDistanceStart, float renderDistanceEnd, vec4 fogColor) {
    return color;
}
""",
    "minecraft:sample_lightmap.glsl": """vec4 sample_lightmap(sampler2D lightMap, ivec2 uv) {
    return vec4(1.0);
}
""",
    "minecraft:oit.glsl": "",
}

ANCHOR_MAGIC: tuple[int, ...] = (21, 3, 58, 44, 9, 37, 60, 17)
ANCHOR_TILE: tuple[int, int] = (0, 0)
ANCHOR_FACING: int = 0

TEXT_WALL_TILES: tuple[int, int] = (15, 9)
TEXT_WALL_TOP_LEFT: tuple[float, float, float] = (-7.5, 4.5, -10.0)
TEXT_WALL_RIGHT: tuple[float, float, float] = (1.0, 0.0, 0.0)
TEXT_WALL_DOWN: tuple[float, float, float] = (0.0, -1.0, 0.0)

SHADER_CHECK_PIXEL_CENTER: float = 0.5
SHADER_CHECK_RAY_DEPTH: float = 0.5
SHADER_CHECK_TEXEL_MARGIN: float = 0.02
# Behind the camera, so a page shows only where the text vertex shader places it.
TEXT_HIDDEN_CORNER: tuple[float, float, float] = (0.0, 0.0, 1.0)

TEXT_QUAD_CORNERS: tuple[tuple[float, float], ...] = ((0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0))
TEXT_QUAD_INDICES: tuple[int, ...] = (0, 1, 2, 2, 3, 0)
TEXT_VERTEX_FORMAT: str = "3f 4f 2f"
TEXT_VERTEX_ATTRIBUTES: tuple[str, str, str] = ("Position", "Color", "UV0")
TEXT_WHITE: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
TEXT_MAP_UNIT: int = 0

STRIP_CHECK_HEADER_SYMBOLS: int = (PAGE_HEADER.size * BITS_PER_BYTE + SYMBOL_BITS - 1) // SYMBOL_BITS
STRIP_CHECK_SQUARE: int = 20
STRIP_CHECK_STEP: int = 24
STRIP_CHECK_GREEN: tuple[int, int, int] = (0, 255, 0)
STRIP_CHECK_RED: tuple[int, int, int] = (255, 0, 0)
STRIP_CHECK_BLUE: tuple[int, int, int] = (0, 0, 255)
STRIP_CHECK_DESCRIPTOR: list[tuple[int, ...]] = [tuple(STRIP_MAGIC), (DESCRIPTOR_MARKER, 0, 0)]

STRIP_CHECK_CANNOT_DECODE: str = "cannot decode"
STRIP_CHECK_OTHER_DECISION: str = "other"
STRIP_CHECK_DECISIONS: dict[tuple[int, ...], str] = {
    STRIP_CHECK_GREEN: "decoded",
    STRIP_CHECK_BLUE: "nothing new",
    STRIP_CHECK_RED: STRIP_CHECK_CANNOT_DECODE,
}

STRIP_FIT_CHECK_VIDEO: tuple[int, int] = (64, 64)
STRIP_FIT_CHECK_SLOTS: int = 8

LATENCY_SAMPLES: int = COUNTER_VIDEO_BITS + len(COUNTER_VIDEO_SYNCHRONIZATION_BITS)
LATENCY_SAMPLE_OFFSET: int = COUNTER_VIDEO_BLOCK // 2

CHARTS_DATA: Path = Path(__file__).resolve().parents[1] / "resources/mcv3/data"
IMAGES: Path = REPOSITORY_ROOT / DOCUMENTATION_IMAGES_PATH

CHARTS_SURFACE: str = "#ffffff"
CHARTS_INK: str = "#0b0b0b"
CHARTS_SECONDARY: str = "#52514e"
CHARTS_GRID: str = "#e4e3df"

CHARTS_FONT: list[str] = ["Liberation Sans", "Arial", "Helvetica", "DejaVu Sans"]

CHARTS_CODECS: list[tuple[str, str, str, str]] = [
    ("mcv3", "MCV3", "#2a78d6", "o"),
    ("x264", "H.264", "#eb6834", "s"),
    ("vp9", "VP9", "#1baf7a", "^"),
    ("av1", "AV1", "#eda100", "D"),
]
CHARTS_SOURCES: list[tuple[str, str]] = [(PROXY_SOURCE, "Minecraft proxy, 1080p30"), (GAMEPLAY_SOURCE, "Minecraft gameplay, 1080p30")]
CHARTS_SOURCE_COLORS: dict[str, str] = {PROXY_SOURCE: "#2a78d6", GAMEPLAY_SOURCE: "#eb6834"}

CHARTS_LEVELS: tuple[int, int, int, int, int] = (70, 75, 80, 85, 90)
CHARTS_TICKS: tuple[float, float, float, int, int, int, int, int, int] = (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50)


def main() -> int | None:
    commands: dict[str, Callable[[], int | None]] = {
        "bd_rate": bd_rate_main,
        "codec_curves": codec_curves_main,
        "counter_video": counter_video_main,
        "capture_check": capture_check_main,
        "rate_quality": rate_quality_main,
        "shader_check": shader_check_main,
        "shader_timing": shader_timing_main,
        "strip_check": strip_check_main,
        "strip_fit_check": strip_fit_check_main,
        "latency": latency_main,
        "charts": charts_main,
    }
    if len(sys.argv) <= 1 or sys.argv[1] not in commands:
        names: str = "|".join(commands)
        message: str = f"Usage: mcv3_tools.py <{names}> [arguments]"
        raise SystemExit(message)

    command: str = sys.argv.pop(1)
    sys.argv[0] = f"{sys.argv[0]} {command}"

    return commands[command]()


def bd_rate_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Compare cubic log-rate/quality fits over their shared quality range; positive BD-rate means the test "
            "needs more rate. Each JSON curve needs at least four points. Exit 1 on invalid curve data; 2 on "
            "invalid options."
        ),
    )
    parser.add_argument("reference")
    parser.add_argument("test")
    parser.add_argument("--metric", default=VMAF_MEAN_KEY)
    parser.add_argument("--rate", default="map_mbps")
    arguments: argparse.Namespace = parser.parse_args()
    reference_points: list[Any] = bd_rate_points(arguments.reference, arguments.rate, arguments.metric)
    test_points: list[Any] = bd_rate_points(arguments.test, arguments.rate, arguments.metric)
    if len(reference_points) < BD_RATE_MINIMUM_POINTS or len(test_points) < BD_RATE_MINIMUM_POINTS:
        message: str = "Each curve needs at least four points!"
        sys.exit(message)

    delta: float
    low: numpy.float64
    high: numpy.float64
    delta, low, high = bd_rate(reference_points, test_points)
    print(
        json.dumps(
            {
                "bd_rate_percent": round(delta, BD_RATE_DECIMALS),
                "metric": arguments.metric,
                "rate": arguments.rate,
                "quality_low": round(low, QUALITY_DECIMALS),
                "quality_high": round(high, QUALITY_DECIMALS),
            }
        )
    )


def bd_rate_points(path: Any, rate: Any, metric: Any) -> list[Any]:
    data: Any = json.loads(Path(path).read_text())
    return sorted((float(point[rate]), float(point[metric])) for point in data)


def bd_rate(reference_points: list[tuple[float, float]], test_points: list[tuple[float, float]]) -> tuple[float, numpy.float64, numpy.float64]:
    reference_rates: numpy.ndarray = numpy.log([point[0] for point in reference_points])
    reference_qualities: numpy.ndarray = numpy.array([point[1] for point in reference_points])
    test_rates: numpy.ndarray = numpy.log([point[0] for point in test_points])
    test_qualities: numpy.ndarray = numpy.array([point[1] for point in test_points])
    low: Any = max(reference_qualities.min(), test_qualities.min())
    high: Any = min(reference_qualities.max(), test_qualities.max())
    if high <= low:
        message: str = "The curves share no quality range!"
        raise ValueError(message)

    reference_fit: numpy.ndarray = numpy.polyfit(reference_qualities, reference_rates, BD_RATE_FIT_DEGREE)
    test_fit: numpy.ndarray = numpy.polyfit(test_qualities, test_rates, BD_RATE_FIT_DEGREE)
    reference_area: numpy.ndarray = numpy.polyval(numpy.polyint(reference_fit), high) - numpy.polyval(
        numpy.polyint(reference_fit), low
    )
    test_area: numpy.ndarray = numpy.polyval(numpy.polyint(test_fit), high) - numpy.polyval(numpy.polyint(test_fit), low)
    return ((math.exp((test_area - reference_area) / (high - low)) - 1) * PERCENT, low, high)


def codec_curves_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Encode raw RGB24 at H.264, VP9 and AV1 CRFs, decode to RGB24, then score RGB PSNR and libvmaf after "
            "yuv420p conversion. Rates include container bytes only. Resume existing points; refuse a source name "
            "with different content. Exit 1 on an encode/score failure; 2 on conflicting source identity or "
            "invalid options."
        ),
    )
    parser.add_argument(FFMPEG_OPTION, required=True)
    parser.add_argument(SOURCE_OPTION, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument(WIDTH_OPTION, type=int, required=True)
    parser.add_argument(HEIGHT_OPTION, type=int, required=True)
    parser.add_argument(FRAMES_OPTION, type=int, required=True)
    parser.add_argument(FRAMES_PER_SECOND_OPTION, dest="frames_per_second", type=float, required=True)
    parser.add_argument(
        "--codecs", nargs="+", choices=sorted(CODEC_CURVES_CODECS), default=sorted(CODEC_CURVES_CODECS)
    )
    parser.add_argument("--qualities", nargs="+", type=int, required=True, help="the CRF values to encode at")
    parser.add_argument(OUTPUT_OPTION, required=True)
    arguments: argparse.Namespace = parser.parse_args()
    identity: dict[str, Any] = {
        "width": arguments.width,
        "height": arguments.height,
        "frames": arguments.frames,
        "fps": arguments.frames_per_second,
        "sha256": codec_curves_sha256(arguments.source),
    }
    try:
        measured: Any | dict[Any, Any] = codec_curves_resume(arguments.out, arguments.name, identity)
    except ValueError as exception:
        parser.error(str(exception))
    done: set[tuple[Any, Any, Any]] = {(point[SOURCE_KEY], point[CODEC_KEY], point[QUALITY_KEY]) for point in measured[CODECS_KEY]}
    version: str = subprocess.run(
        [arguments.ffmpeg, VERSION_FLAG], capture_output=True, text=True
    ).stdout.splitlines()[0]
    measured["ffmpeg"] = version
    pending: list[tuple[Any, Any]] = [
        (codec, quality)
        for codec in arguments.codecs
        for quality in arguments.qualities
        if (arguments.name, codec, quality) not in done
    ]
    with tempfile.TemporaryDirectory() as folder:
        for codec, quality in pending:
            codec_curves_measure(arguments, measured, codec, quality, folder)


def codec_curves_sha256(path: Any) -> str:
    digest: hashlib._Hash = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)

    return digest.hexdigest()


def codec_curves_resume(output: str, name: str, identity: dict[str, Any] | dict[Any, Any]) -> Any | dict[Any, Any]:
    measured: Any | dict[Any, Any] = {SOURCES_KEY: {}, CODECS_KEY: []}
    if os.path.exists(output):
        measured = json.loads(Path(output).read_text())

    if LEGACY_CODECS_KEY in measured:
        if CODECS_KEY in measured:
            message: str = f"Dataset {output} holds both points and codecs; resolve the two datasets first!"
            raise ValueError(message)
        measured[CODECS_KEY] = measured.pop(LEGACY_CODECS_KEY)
    previous: Any = measured[SOURCES_KEY].get(name)
    if previous is not None and any(previous.get(key) != value for key, value in identity.items()):
        message = f"Name {name} already has measurements of other content; use another --name!"
        raise ValueError(message)

    measured[SOURCES_KEY][name] = {**measured[SOURCES_KEY].get(name, {}), **identity}
    return measured


def codec_curves_measure(arguments: argparse.Namespace, measured: Any, codec: Any, quality: Any, folder: str) -> None:
    point: dict[Any, Any] = codec_curves_point(arguments, codec, quality, folder)
    measured[CODECS_KEY].append(point)
    print(json.dumps(point[CODEC_KEY]), quality, point[CONTAINER_RATE_KEY], point[VMAF_MEAN_KEY], flush=True)
    measured[CODECS_KEY].sort(key=lambda entry: (entry[SOURCE_KEY], entry[CODEC_KEY], entry[QUALITY_KEY]))
    codec_curves_save(arguments.out, measured)


def codec_curves_point(arguments: argparse.Namespace, codec: Any, quality: Any, folder: str) -> dict[Any, Any]:
    settings: dict[str, Sequence[str]] = CODEC_CURVES_CODECS[codec]
    encoded: str = os.path.join(folder, f"{codec}-{quality}.{settings['container']}")
    decoded: str = os.path.join(folder, f"{codec}-{quality}{RAW_SUFFIX}")
    log: str = os.path.join(folder, f"{codec}-{quality}-{VMAF_LOG_NAME}")
    size: tuple[Any, Any, Any] = (arguments.width, arguments.height, arguments.frames_per_second)
    encode_command: list[Any] = [
        arguments.ffmpeg,
        HIDE_BANNER_FLAG,
        NO_STANDARD_INPUT_FLAG,
        VERBOSITY_FLAG,
        VERBOSE_LOG_LEVEL,
        OVERWRITE_FLAG,
        *codec_curves_raw(arguments.source, *size),
        FRAME_COUNT_FLAG,
        str(arguments.frames),
        NO_AUDIO_FLAG,
        *[part.replace(CODEC_CURVES_QUALITY_PLACEHOLDER, str(quality)) for part in settings["arguments"]],
        encoded,
    ]
    result: subprocess.CompletedProcess[str]
    encode_seconds: float
    result, encode_seconds = codec_curves_run(encode_command)
    decode_command: list[Any] = [
        arguments.ffmpeg,
        HIDE_BANNER_FLAG,
        NO_STANDARD_INPUT_FLAG,
        VERBOSITY_FLAG,
        ERROR_LOG_LEVEL,
        OVERWRITE_FLAG,
        INPUT_FLAG,
        encoded,
        FRAME_RATE_MODE_FLAG,
        PASSTHROUGH_FRAME_RATE_MODE,
        PIXEL_FORMAT_FLAG,
        RGB_PIXEL_FORMAT,
        FORMAT_FLAG,
        RAW_VIDEO_FORMAT,
        decoded,
    ]
    codec_curves_run(decode_command)
    frame_bytes: Any = arguments.width * arguments.height * CHANNELS
    decoded_frames: int
    remainder: int
    decoded_frames, remainder = divmod(os.path.getsize(decoded), frame_bytes)
    if remainder or decoded_frames != arguments.frames:
        message: str = f"Codec {codec} at quality {quality} decoded {decoded_frames} frames instead of {arguments.frames} frames!"
        raise RuntimeError(message)

    score_command: list[Any] = [
        arguments.ffmpeg,
        HIDE_BANNER_FLAG,
        NO_STANDARD_INPUT_FLAG,
        VERBOSITY_FLAG,
        ERROR_LOG_LEVEL,
        OVERWRITE_FLAG,
        *codec_curves_raw(arguments.source, *size),
        *codec_curves_raw(decoded, *size),
        FILTER_GRAPH_FLAG,
        vmaf_filter(log),
        FORMAT_FLAG,
        NULL_FORMAT,
        STANDARD_STREAM,
    ]
    codec_curves_run(score_command)
    vmaf: Any = json.loads(Path(log).read_text())
    frame_scores: list[Any] = [frame[VMAF_METRICS_KEY][VMAF_SCORE_KEY] for frame in vmaf[VMAF_FRAMES_KEY]]
    if len(frame_scores) != arguments.frames:
        message = f"Codec {codec} at quality {quality} got {len(frame_scores)} libvmaf scores for {arguments.frames} frames!"
        raise RuntimeError(message)

    container_bytes: int = os.path.getsize(encoded)
    seconds: Any = arguments.frames / arguments.frames_per_second
    version_pattern: object = CODEC_CURVES_VERSION_PATTERNS[codec]
    if codec == X264_CODEC:
        found: Any = version_pattern.search(Path(encoded).read_bytes())
        library: Any | None = found.group(0).decode() if found else None
    else:
        found = version_pattern.search(result.stderr)
        library = found.group(1) if found else None
    names: dict[Any, str] = {
        arguments.source: "$SRC",
        encoded: "ENCODED",
        decoded: "DECODED",
        log: "VMAF.json",
        arguments.ffmpeg: "$FFMPEG",
    }
    return {
        SOURCE_KEY: arguments.name,
        CODEC_KEY: codec,
        "library": library,
        QUALITY_KEY: quality,
        "container_bytes": container_bytes,
        CONTAINER_RATE_KEY: round(container_bytes * BITS_PER_BYTE / seconds / BITS_PER_MEGABIT, MEASUREMENT_DECIMALS),
        VMAF_MEAN_KEY: round(vmaf["pooled_metrics"][VMAF_SCORE_KEY]["mean"], MEASUREMENT_DECIMALS),
        VMAF_MINIMUM_KEY: round(min(frame_scores), MEASUREMENT_DECIMALS),
        "rgb_psnr": round(
            codec_curves_rgb_psnr(
                arguments.source, decoded, arguments.frames, arguments.width, arguments.height
            ),
            QUALITY_DECIMALS,
        ),
        "encode_seconds": round(encode_seconds, SECONDS_DECIMALS),
        "commands": {
            "encode": codec_curves_placeholders(encode_command, names),
            "decode": codec_curves_placeholders(decode_command, names),
            "score": codec_curves_placeholders(score_command, names),
        },
    }


def codec_curves_raw(path: Any | str | Path, width: Any, height: Any, frame_rate: int | Any) -> list[Any]:
    return [
        FORMAT_FLAG,
        RAW_VIDEO_FORMAT,
        RAW_PIXEL_FORMAT_FLAG,
        RGB_PIXEL_FORMAT,
        VIDEO_SIZE_FLAG,
        f"{width}x{height}",
        FRAME_RATE_FLAG,
        str(frame_rate),
        INPUT_FLAG,
        path,
    ]


def codec_curves_run(command: list[Any]) -> tuple[subprocess.CompletedProcess[str], float]:
    started: float = time.perf_counter()
    result: subprocess.CompletedProcess[str] = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        message: str = f"Command {command[0]} failed!{LINE_SEPARATOR}{result.stderr[-STANDARD_ERROR_TAIL_CHARACTERS:]}"
        raise RuntimeError(message)

    return (result, time.perf_counter() - started)


def vmaf_filter(log: str | Path, threads: int | None = VMAF_THREADS) -> str:
    return (
        "[0:v]format=yuv420p[ref];[1:v]format=yuv420p[dis];"
        f"[dis][ref]libvmaf=n_threads={threads}:log_fmt=json:log_path={log}"
    )


def codec_curves_rgb_psnr(source: Any, decoded: str, frames: Any, width: Any, height: Any) -> float:
    shape: tuple[Any, Any, Any, int] = (frames, height, width, CHANNELS)
    reference_frames: numpy.memmap = numpy.memmap(source, dtype=numpy.uint8, mode="r", shape=shape)
    decoded_frames: numpy.memmap = numpy.memmap(decoded, dtype=numpy.uint8, mode="r", shape=shape)
    errors: list[float] = []
    for reference_frame, decoded_frame in zip(reference_frames, decoded_frames, strict=True):
        difference: Any = reference_frame.astype(numpy.float64) - decoded_frame.astype(numpy.float64)
        errors.append(float(numpy.mean(difference * difference)))
    mean_squared_error: float = float(numpy.mean(errors))
    if mean_squared_error == 0:
        return IDENTICAL_PSNR

    return float(DECIBELS_PER_BEL * numpy.log10(MAXIMUM_CHANNEL**2 / mean_squared_error))


def codec_curves_placeholders(command: list[Any], replacements: dict[Any, str]) -> list[Any]:
    text: list[Any] = []
    for part in command:
        for local, name in replacements.items():
            part = part.replace(local, name)
        text.append(part)

    return text


def codec_curves_save(path: Any, measured: Any) -> None:
    temporary: Any = f"{path}{PARTIAL_SUFFIX}"
    with open(temporary, "w") as output_file:
        json.dump(measured, output_file, indent=JSON_INDENT)
        output_file.write(LINE_SEPARATOR)

    os.replace(temporary, path)


def counter_video_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Loop an RGB24 clip forward and backward, stamping its frame number into twenty bits plus four sync "
            "blocks for latency measurements. Write raw RGB or CRF-12 H.264. Exit 1 on input failure; 2 on "
            "invalid options. Encoded output exits with ffmpeg's status."
        ),
    )
    parser.add_argument("clip")
    parser.add_argument("width", type=int)
    parser.add_argument("height", type=int)
    parser.add_argument("frames_per_second", type=int)
    parser.add_argument("seconds", type=float)
    parser.add_argument("out")
    parser.add_argument(FFMPEG_OPTION, default=FFMPEG_COMMAND)
    arguments: argparse.Namespace = parser.parse_args()
    width: int = arguments.width
    height: int = arguments.height
    size: Any = width * height * CHANNELS
    clip: numpy.memmap = numpy.memmap(arguments.clip, dtype=numpy.uint8, mode="r")
    count: Any = clip.size // size
    minimum_width: int = COUNTER_VIDEO_BLOCK * LATENCY_SAMPLES
    if (
        count < 1
        or width < minimum_width
        or height < COUNTER_VIDEO_BLOCK
    ):
        message: str = f"The clip must have a frame at least {minimum_width} pixels wide and {COUNTER_VIDEO_BLOCK} pixels high!"
        sys.exit(message)

    frames: int = int(arguments.seconds * arguments.frames_per_second)
    if frames < 1:
        message: str = f"Seconds {arguments.seconds} at {arguments.frames_per_second} frames per second must give at least one frame!"
        parser.error(message)

    raw: Any = arguments.out.endswith(RAW_SUFFIX)
    encoder: subprocess.Popen[bytes] | None = None
    if not raw:
        encoder = subprocess.Popen(
            [
                arguments.ffmpeg,
                NO_STANDARD_INPUT_FLAG,
                LOG_LEVEL_FLAG,
                ERROR_LOG_LEVEL,
                OVERWRITE_FLAG,
                FORMAT_FLAG,
                RAW_VIDEO_FORMAT,
                PIXEL_FORMAT_FLAG,
                RGB_PIXEL_FORMAT,
                FRAME_SIZE_FLAG,
                f"{width}x{height}",
                RATE_FLAG,
                str(arguments.frames_per_second),
                INPUT_FLAG,
                STANDARD_STREAM,
                VIDEO_CODEC_FLAG,
                X264_ENCODER,
                PRESET_FLAG,
                COUNTER_VIDEO_PRESET,
                CONSTANT_RATE_FACTOR_FLAG,
                COUNTER_VIDEO_CONSTANT_RATE_FACTOR,
                KEYFRAME_INTERVAL_FLAG,
                str(COUNTER_VIDEO_KEYFRAME_SECONDS * arguments.frames_per_second),
                PIXEL_FORMAT_FLAG,
                YUV_PIXEL_FORMAT,
                arguments.out,
            ],
            stdin=subprocess.PIPE,
        )

    sink: Any | IO[bytes] | None
    if raw:
        sink = open(arguments.out, "wb")
    else:
        sink = encoder.stdin

    period: Any = max(1, 2 * (count - 1))
    for number in range(frames):
        phase: Any = number % period
        index: Any = phase if phase < count else period - phase
        frame: numpy.ndarray = numpy.array(clip[index * size : (index + 1) * size]).reshape(height, width, CHANNELS)
        counter_video_stamp(frame, number)
        sink.write(frame.tobytes())
    sink.close()
    if raw:
        sys.exit(SUCCESS_EXIT_CODE)

    sys.exit(encoder.wait())


def counter_video_stamp(frame: numpy.ndarray, number: int) -> None:
    values: list[int] = [number >> bit & 1 for bit in range(COUNTER_VIDEO_BITS)] + list(COUNTER_VIDEO_SYNCHRONIZATION_BITS)
    for position, value in enumerate(values):
        frame[
            0:COUNTER_VIDEO_BLOCK, position * COUNTER_VIDEO_BLOCK : (position + 1) * COUNTER_VIDEO_BLOCK
        ] = MAXIMUM_CHANNEL if value else 0


def capture_check_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Match debug-view PNG captures below --top to decoded RGB24 reference pictures; report exact, "
            "ambiguous and nearest matches, PSNR, SSIM and optional VMAF. Identical reference pictures cannot "
            "distinguish frame occurrences. Exit 1 if any capture is not exact or any distinct picture is never "
            "seen exactly; 2 on invalid options."
        ),
    )
    parser.add_argument("reference")
    parser.add_argument("width", type=int)
    parser.add_argument("height", type=int)
    parser.add_argument("captures")
    parser.add_argument("--top", type=int, default=CAPTURE_CHECK_DEFAULT_TOP)
    parser.add_argument("--vmaf")
    arguments: argparse.Namespace = parser.parse_args()
    from PIL import Image

    width: int = arguments.width
    height: int = arguments.height
    reference_frames: numpy.ndarray = numpy.fromfile(arguments.reference, numpy.uint8).reshape(-1, height, width, CHANNELS)
    paths: list[Path] = sorted(Path(arguments.captures).glob(SCREENSHOT_GLOB))
    screen_height: int
    screen_width: int
    screen_height, screen_width = numpy.asarray(Image.open(paths[0]).convert(RGB_MODE)).shape[:2]
    visible: Any = min(height, screen_height - arguments.top)
    shown: Any = min(width, screen_width)
    if arguments.top < 0 or visible <= 0:
        message: str = f"Top {arguments.top} must lie inside the {screen_height} rows of the captures!"
        parser.error(message)
    if visible < height or shown < width:
        print(f"the screen shows {shown}x{visible} of the {width}x{height} picture; the rest is not compared")
        reference_frames = numpy.ascontiguousarray(reference_frames[:, :visible, :shown])
        height, width = (visible, shown)
    index: dict[Any, Any] = {}
    for frame_index, frame in enumerate(reference_frames):
        index.setdefault(hashlib.sha256(frame.tobytes()).hexdigest(), []).append(frame_index)
    exact: dict[str, str] = {}
    near: list[tuple[str, int, float]] = []
    pairs: list[tuple[Any, numpy.ndarray]] = []
    for path in paths:
        screen: numpy.ndarray = numpy.asarray(Image.open(path).convert(RGB_MODE))
        crop: numpy.ndarray = numpy.ascontiguousarray(screen[arguments.top : arguments.top + height, :width])
        key: str = hashlib.sha256(crop.tobytes()).hexdigest()
        if key in index:
            exact.setdefault(key, path.name)
            pairs.append((index[key][0], crop))
            continue
        scores: list[float] = [capture_check_psnr(crop, frame) for frame in reference_frames]
        best: int = int(numpy.argmax(scores))
        near.append((path.name, best, scores[best]))
        pairs.append((best, crop))
    unique_frames_seen: int = sum(1 for key in exact if len(index[key]) == 1)
    ambiguous_frames: int = sum(len(occurrences) for occurrences in index.values() if len(occurrences) > 1)
    print("captures:", len(pairs), "- distinct pictures seen exactly:", len(exact), "of", len(index))
    if ambiguous_frames:
        print(
            " ",
            ambiguous_frames,
            "reference frame occurrences are indistinguishable; their individual display is unknown",
        )
    for name, best, score in near:
        print(f"  {name} is not exact: closest frame {best}, PSNR {score:.2f} dB")
    missing: list[Any] = sorted(occurrences[0] for key, occurrences in index.items() if key not in exact)
    if missing:
        print("  pictures never seen exactly (first reference frame):", missing)
    captured: list[numpy.ndarray] = [crop for _, crop in pairs]
    matched: list[Any] = [reference_frames[frame_index] for frame_index, _ in pairs]
    psnrs: list[float] = [capture_check_psnr(capture, expected) for capture, expected in zip(captured, matched)]
    finite: list[float] = [value for value in psnrs if value != math.inf]
    summary: dict[str, float | str] = {
        "captures": len(pairs),
        "exact_captures": len(pairs) - len(near),
        "frames_seen_exactly": unique_frames_seen,
        "frames": len(reference_frames),
        "pictures_seen_exactly": len(exact),
        "distinct_pictures": len(index),
        "ambiguous_reference_frames": ambiguous_frames,
        "psnr_min_db": min(finite) if finite else "inf",
        "ssim_mean": float(
            numpy.mean(
                [capture_check_ssim(capture, expected) for capture, expected in zip(captured, matched)]
            )
        ),
    }
    if arguments.vmaf:
        summary[VMAF_MEAN_KEY], summary[VMAF_MINIMUM_KEY] = capture_check_vmaf(
            arguments.vmaf, matched, captured, width, height
        )
    print(json.dumps(summary))
    sys.exit(SUCCESS_EXIT_CODE if not near and (not missing) else FAILURE_EXIT_CODE)


def capture_check_psnr(captured: numpy.ndarray, expected: numpy.ndarray) -> float:
    mean_squared_error: numpy.floating = numpy.mean((captured.astype(numpy.float64) - expected.astype(numpy.float64)) ** 2)
    if mean_squared_error == 0:
        return math.inf

    ratio: numpy.floating = MAXIMUM_CHANNEL**2 / mean_squared_error
    return float(DECIBELS_PER_BEL * numpy.log10(ratio))


def capture_check_ssim(captured: numpy.ndarray, expected: numpy.ndarray) -> float:

    def luma(picture: numpy.ndarray) -> numpy.ndarray:
        picture = picture.astype(numpy.float64)
        return LUMA_RED_WEIGHT * picture[..., 0] + LUMA_GREEN_WEIGHT * picture[..., 1] + LUMA_BLUE_WEIGHT * picture[..., 2]

    captured_luma: numpy.ndarray = luma(captured)
    expected_luma: numpy.ndarray = luma(expected)
    height: int = captured_luma.shape[0] // SSIM_BLOCK * SSIM_BLOCK
    width: int = captured_luma.shape[1] // SSIM_BLOCK * SSIM_BLOCK
    captured_luma = captured_luma[:height, :width].reshape(height // SSIM_BLOCK, SSIM_BLOCK, width // SSIM_BLOCK, SSIM_BLOCK).swapaxes(1, 2)
    expected_luma = expected_luma[:height, :width].reshape(height // SSIM_BLOCK, SSIM_BLOCK, width // SSIM_BLOCK, SSIM_BLOCK).swapaxes(1, 2)
    captured_mean: numpy.ndarray = captured_luma.mean(axis=(2, 3))
    expected_mean: numpy.ndarray = expected_luma.mean(axis=(2, 3))
    captured_variance: numpy.ndarray = captured_luma.var(axis=(2, 3))
    expected_variance: numpy.ndarray = expected_luma.var(axis=(2, 3))
    covariance: numpy.ndarray = (
        (captured_luma - captured_mean[..., None, None]) * (expected_luma - expected_mean[..., None, None])
    ).mean(axis=(2, 3))
    luminance_constant: float = (SSIM_LUMINANCE_FACTOR * MAXIMUM_CHANNEL) ** 2
    contrast_constant: float = (SSIM_CONTRAST_FACTOR * MAXIMUM_CHANNEL) ** 2
    return float(
        numpy.mean(
            (2 * captured_mean * expected_mean + luminance_constant)
            * (2 * covariance + contrast_constant)
            / (
                (captured_mean**2 + expected_mean**2 + luminance_constant)
                * (captured_variance + expected_variance + contrast_constant)
            )
        )
    )


def capture_check_vmaf(
    ffmpeg: Any,
    reference_frames: list[Any],
    captured: list[numpy.ndarray],
    width: Any,
    height: Any
) -> tuple[float, float]:
    with tempfile.TemporaryDirectory() as folder:
        reference_picture: Path = Path(folder, REFERENCE_PICTURES_NAME)
        distorted_picture: Path = Path(folder, DISTORTED_PICTURES_NAME)
        log: Path = Path(folder, VMAF_LOG_NAME)
        reference_picture.write_bytes(b"".join(frame.tobytes() for frame in reference_frames))
        distorted_picture.write_bytes(b"".join(frame.tobytes() for frame in captured))
        graph: str = vmaf_filter(log)
        subprocess.run(
            [
                ffmpeg,
                NO_STANDARD_INPUT_FLAG,
                VERBOSITY_FLAG,
                ERROR_LOG_LEVEL,
                OVERWRITE_FLAG,
                *codec_curves_raw(reference_picture, width, height, CAPTURE_CHECK_FRAME_RATE),
                *codec_curves_raw(distorted_picture, width, height, CAPTURE_CHECK_FRAME_RATE),
                FILTER_GRAPH_FLAG,
                graph,
                FORMAT_FLAG,
                NULL_FORMAT,
                STANDARD_STREAM,
            ],
            check=True,
        )
        frames: Any = json.loads(log.read_text())[VMAF_FRAMES_KEY]
        scores: list[Any] = [frame[VMAF_METRICS_KEY][VMAF_SCORE_KEY] for frame in frames]
        return (float(numpy.mean(scores)), float(numpy.min(scores)))


def archive_frames(data: bytes) -> Iterator[bytes]:
    offset: int = 0
    while offset < len(data):
        if offset + LENGTH_BYTES > len(data):
            message: str = "The archive has a truncated frame length!"
            raise ValueError(message)
        length: Any = struct.unpack_from(LENGTH_FORMAT, data, offset)[0]
        offset += LENGTH_BYTES
        if offset + length > len(data):
            message = "The archive has a truncated frame!"
            raise ValueError(message)
        yield data[offset : offset + length]
        offset += length


def read_archive(path: str | Path) -> Iterator[bytes]:
    return archive_frames(Path(path).read_bytes())


def rate_quality_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Run the Java benchmark at each lambda on a raw RGB24 source, score its decoded pictures with "
            "libvmaf, and write rates, PSNR, timings and VMAF mean/minimum as a JSON curve. Arguments after -- "
            "pass through to the encoder. Exit 1 on benchmark/scoring failure; 2 on invalid options."
        ),
    )
    parser.add_argument("--classpath", required=True)
    parser.add_argument("--main", default=MCV3_TOOLS_CLASS)
    parser.add_argument(SOURCE_OPTION, required=True)
    parser.add_argument(WIDTH_OPTION, type=int, default=DEFAULT_WIDTH)
    parser.add_argument(HEIGHT_OPTION, type=int, default=DEFAULT_HEIGHT)
    parser.add_argument(FRAMES_OPTION, type=int, default=RATE_QUALITY_DEFAULT_FRAMES)
    parser.add_argument(FRAMES_PER_SECOND_OPTION, dest="frames_per_second", type=float, default=RATE_QUALITY_DEFAULT_FRAMES_PER_SECOND)
    parser.add_argument("--lambdas", required=True)
    parser.add_argument(FFMPEG_OPTION, required=True)
    parser.add_argument(JAVA_OPTION, default=JAVA_COMMAND)
    parser.add_argument(OUTPUT_OPTION, required=True)
    parser.add_argument("encoder", nargs="*")
    arguments: argparse.Namespace = parser.parse_args()
    points: list[Any] = []
    with tempfile.TemporaryDirectory() as folder:
        decoded: str = os.path.join(folder, DECODED_PICTURES_NAME)
        for value in arguments.lambdas.split(LIST_SEPARATOR):
            command: list[Any] = [
                arguments.java,
                NATIVE_ACCESS_FLAG,
                JAVA_HEAP_FLAG,
                CLASSPATH_FLAG,
                arguments.classpath,
                arguments.main,
                *([BENCHMARK_COMMAND] if arguments.main.endswith(MCV3_TOOLS_SIMPLE_NAME) else []),
                f"source={arguments.source}",
                f"width={arguments.width}",
                f"height={arguments.height}",
                f"frames={arguments.frames}",
                f"fps={arguments.frames_per_second}",
                f"lambda={value}",
                f"decoded={decoded}",
                *arguments.encoder,
            ]
            result: subprocess.CompletedProcess[str] = subprocess.run(command, check=True, capture_output=True, text=True)
            point: Any = json.loads(result.stdout.strip().splitlines()[-1])
            point["lambda"] = float(value)
            point["encoder"] = WORD_SEPARATOR.join(arguments.encoder)
            point[VMAF_MEAN_KEY], point[VMAF_MINIMUM_KEY] = rate_quality_vmaf(
                arguments.ffmpeg,
                arguments.source,
                decoded,
                arguments.width,
                arguments.height,
                arguments.frames,
                arguments.frames_per_second,
            )
            points.append(point)
            print(json.dumps(point), file=sys.stderr)
    with open(arguments.out, "w") as output_file:
        json.dump(points, output_file, indent=JSON_INDENT)
        output_file.write(LINE_SEPARATOR)


def rate_quality_vmaf(ffmpeg: Any, source: Any, decoded: str, width: Any, height: Any, frames: Any, frame_rate: Any) -> tuple[Any, Any]:
    with tempfile.TemporaryDirectory() as folder:
        log: str = os.path.join(folder, VMAF_LOG_NAME)
        graph: str = vmaf_filter(log, os.cpu_count())
        subprocess.run(
            [
                ffmpeg,
                NO_STANDARD_INPUT_FLAG,
                VERBOSITY_FLAG,
                ERROR_LOG_LEVEL,
                OVERWRITE_FLAG,
                *codec_curves_raw(source, width, height, frame_rate),
                *codec_curves_raw(decoded, width, height, frame_rate),
                FRAME_COUNT_FLAG,
                str(frames),
                FILTER_GRAPH_FLAG,
                graph,
                FORMAT_FLAG,
                NULL_FORMAT,
                STANDARD_STREAM,
            ],
            check=True,
        )
        scores: list[Any] = [frame[VMAF_METRICS_KEY][VMAF_SCORE_KEY] for frame in json.loads(Path(log).read_text())[VMAF_FRAMES_KEY]]
        return (sum(scores) / len(scores), min(scores))


def shader_check_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Run the pack post chain outside Minecraft and require byte-exact pictures from the Java decoder "
            "(Mcv3Tools digests) and decode decisions. --drop exercises missing frames; --restart-check exercises "
            "keyframe restart ordering. "
            "--renders-per-frame and --split-uploads run the chain at the game's cadence; with --text-shaders every "
            "render also checks the wall that the screen pass draws. --merge-uploads leaves P frames unseen, as a client that "
            "takes in two frames' maps before one render; the model still expects the frames after them to decode. "
            "Frames with more pages than their bank cannot be "
            "decoded, as Mcv3Channel.send refuses them. Exit 1 on a failed check; 2 on invalid options."
        ),
    )
    parser.add_argument("streams", nargs="+")
    parser.add_argument(SLOTS_OPTION, type=int, default=DEFAULT_SLOTS)
    parser.add_argument("--drop", type=int, default=0)
    parser.add_argument(BACKEND_OPTION, choices=(EGL_BACKEND, GLX_BACKEND), default=None)
    parser.add_argument(PACK_OPTION, type=Path, help="another pack source folder with its sibling chain.json")
    parser.add_argument(CLASSPATH_OPTION, metavar=SPIRV_USAGE_NAME, help=CLASSPATH_HELP)
    parser.add_argument(SPIRV_OPTION, metavar=SPIRV_USAGE_NAME, help=SPIRV_HELP)
    parser.add_argument(TEXT_SHADERS_OPTION, metavar=SPIRV_USAGE_NAME, help=TEXT_SHADERS_HELP)
    parser.add_argument(WINDOW_OPTION, type=parse_size, default=(DEFAULT_WIDTH, DEFAULT_HEIGHT), help="the window size, WxH")
    parser.add_argument(
        "--second-screen", action="store_true", help="play on the second screen of a two-screen pack"
    )
    parser.add_argument(
        "--restart-check", action="store_true", help="also check keyframe restart and P-frame ordering"
    )
    parser.add_argument(
        "--renders-per-frame", type=int, default=1, help="run the chain this often after each upload, as the game draws"
    )
    parser.add_argument(
        "--split-uploads", action="store_true", help="upload a frame's pages one at a time, each followed by its renders"
    )
    parser.add_argument(
        "--merge-uploads", type=int, default=0, help="leave every Nth P frame unseen: upload the next frame's pages over its own"
    )
    parser.add_argument("--unseen-frames", type=int, default=1, help="how many P frames in a row each merge leaves unseen")
    arguments: argparse.Namespace = parser.parse_args()
    if arguments.renders_per_frame < 1:
        message: str = "The check needs at least one render per frame!"
        parser.error(message)
    if arguments.unseen_frames < 1 or arguments.merge_uploads < 0 or 0 < arguments.merge_uploads <= arguments.unseen_frames:
        merge_message: str = "Every merge needs an unseen frame and a rendered P frame before the next merge!"
        parser.error(merge_message)

    arguments.classpath = shader_check_tools_classpath(parser, arguments.classpath)
    global shader_check_screen
    shader_check_screen = arguments.window
    if arguments.second_screen:
        global shader_check_screen_index, shader_check_first_slot
        shader_check_screen_index, shader_check_first_slot = (1, SHADER_CHECK_IDLE_SLOTS)
    if arguments.pack:
        global shader_check_pack
        shader_check_pack = arguments.pack

    context: moderngl.Context = shader_check_create_context(arguments.backend)
    print(context.info[GL_RENDERER_KEY])
    failures: int = 0
    for stream in arguments.streams:
        failures += shader_check_stream(context, arguments, stream)
    if arguments.restart_check:
        failures += shader_check_check_restart(context, arguments.slots, arguments.classpath, arguments.spirv)
    sys.exit(FAILURE_EXIT_CODE if failures else SUCCESS_EXIT_CODE)


def parse_size(text: str) -> tuple[int, ...]:
    return tuple(int(value) for value in text.split(SIZE_SEPARATOR))


def shader_check_create_context(backend: str | None) -> "moderngl.Context":
    import moderngl

    options: dict[str, Any] = {"backend": EGL_BACKEND} if backend == EGL_BACKEND else {}
    return moderngl.create_standalone_context(require=GL_VERSION, **options)


class StreamFrame(NamedTuple):
    frame: bytes
    pages: list[bytes]
    picture: numpy.ndarray | None


def shader_check_stream(context: "moderngl.Context", arguments: argparse.Namespace, stream: Any) -> int:
    check: ShaderStreamCheck = ShaderStreamCheck(context, arguments)
    stream_frames: list[StreamFrame] = shader_check_java_frames(arguments.classpath, stream)
    for index, stream_frame in enumerate(stream_frames):
        check.check_frame(index, stream_frame)
    name: str = Path(stream).name
    print(f"{name}: {check.decoded} frames decoded, {check.skipped} skipped, {check.wrong} wrong in {check.renders} renders")
    if check.text is not None:
        print(f"{name}: {check.strips_differ} of {check.strips} text shader strips differ")
        print(f"{name}: {check.walls_differ} of {check.walls} walls differ")
    if arguments.merge_uploads:
        print(f"{name}: {check.unseen} frames unseen")

    return check.wrong + check.strips_differ + check.walls_differ


def shader_check_java_frames(classpath: str, stream: str) -> list[StreamFrame]:
    frames: list[bytes] = list(read_archive(stream))
    with tempfile.TemporaryDirectory() as folder:
        pages: list[list[bytes]] = shader_check_java_pages(classpath, stream, Path(folder))
        pictures: list[numpy.ndarray | None] = shader_check_java_pictures(classpath, stream, frames, Path(folder))

    return [StreamFrame(*parts) for parts in zip(frames, pages, pictures, strict=True)]


def shader_check_java_pages(classpath: str, archive: str | Path, folder: Path) -> list[list[bytes]]:
    output: Path = folder / JAVA_PAGES_NAME
    shader_check_run_tools(classpath, PAGES_COMMAND, str(SHADER_CHECK_STREAM_ID), str(output), str(archive))
    return list(shader_check_page_groups(output.read_bytes()))


def shader_check_page_groups(data: bytes) -> Iterator[list[bytes]]:
    offset: int = 0
    while offset < len(data):
        count: int = struct.unpack_from(LENGTH_FORMAT, data, offset)[0]
        offset += LENGTH_BYTES
        pages: list[bytes] = []
        for _ in range(count):
            length: int = struct.unpack_from(LENGTH_FORMAT, data, offset)[0]
            offset += LENGTH_BYTES
            pages.append(data[offset : offset + length])
            offset += length
        yield pages


def shader_check_java_pictures(classpath: str, stream: str, frames: list[bytes], folder: Path) -> list[numpy.ndarray | None]:
    output: Path = folder / JAVA_PICTURES_NAME
    report: str = shader_check_run_tools(classpath, DIGESTS_COMMAND, RGB_FLAG, str(output), stream)
    tokens: list[str] = report.strip().removeprefix(stream).split()
    colors: numpy.ndarray = numpy.fromfile(output, numpy.uint8)
    pictures: list[numpy.ndarray | None] = []
    offset: int = 0
    for frame, token in zip(frames, tokens, strict=True):
        if token == REJECTED_TOKEN:
            pictures.append(None)
            continue

        picture: numpy.ndarray = shader_check_picture_at(colors, offset, frame)
        shader_check_check_digest(picture, token)
        pictures.append(picture)
        offset += picture.size

    return pictures


def shader_check_picture_at(colors: numpy.ndarray, offset: int, frame: bytes) -> numpy.ndarray:
    width: int
    height: int
    width, height = struct.unpack_from(DIMENSIONS_FORMAT, frame, WIDTH_OFFSET)
    return colors[offset : offset + width * height * CHANNELS].reshape(height, width, CHANNELS)


def shader_check_check_digest(picture: numpy.ndarray, token: str) -> None:
    digest: str = hashlib.sha256(picture.tobytes()).hexdigest()
    if digest != token:
        message: str = f"The Java picture has digest {digest}, not the listed {token}!"
        raise ValueError(message)


def shader_check_run_tools(classpath: str, *arguments: str) -> str:
    command: list[str] = [JAVA_COMMAND, NATIVE_ACCESS_FLAG, CLASSPATH_FLAG, classpath, MCV3_TOOLS_CLASS, *arguments]
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout


def shader_check_tools_classpath(parser: argparse.ArgumentParser, classpath: str | None) -> str:
    if classpath:
        return classpath

    path: Path = REPOSITORY_ROOT / MCV3_TOOLS_CLASSPATH_PATH
    if not path.is_file():
        message: str = f"{path} is missing; run the writeMcv3ToolsClasspath task or pass --classpath!"
        parser.error(message)

    return path.read_text().strip()


class ShaderStreamCheck:
    def __init__(self, context: Any, arguments: argparse.Namespace) -> None:
        self.context: Any = context
        self.arguments: argparse.Namespace = arguments
        self.chain: ShaderChain | None = None
        self.text: TextShaderPass | None = None
        self.wall: tuple[tuple[numpy.ndarray, ...], tuple[numpy.ndarray, ...]] | None = None
        self.held: dict[int, bytes] = {}
        self.bank_frames: dict[int, StreamFrame] = {}
        self.last_id: int | None = None
        self.shown: numpy.ndarray | None = None
        self.decoded: int = 0
        self.skipped: int = 0
        self.wrong: int = 0
        self.renders: int = 0
        self.strips: int = 0
        self.strips_differ: int = 0
        self.walls: int = 0
        self.walls_differ: int = 0
        self.predicted: int = 0
        self.unseen: int = 0
        self.key: numpy.ndarray | None = None
        self.key_id: int | None = None

    def check_frame(self, index: int, stream_frame: StreamFrame) -> None:
        frame: bytes = stream_frame.frame
        pages: list[bytes] = stream_frame.pages
        width: int
        height: int
        width, height = struct.unpack_from(DIMENSIONS_FORMAT, frame, WIDTH_OFFSET)
        frame_id: int
        reference_id: int
        frame_id, reference_id = struct.unpack_from(FRAME_IDS_FORMAT, frame, FRAME_ID_OFFSET)
        keyframe: bool = frame_id == reference_id
        if self.chain is None:
            self.chain = self.create_chain(width, height)
            self.text = self.create_text_pass(self.chain)
            self.wall = shader_check_wall_texels(width, height)

        if self.arguments.drop and index % self.arguments.drop == self.arguments.drop - 1:
            return

        key_slots: int = self.key_slots()
        bank_slots: int = key_slots if keyframe else self.arguments.slots - key_slots
        self.remember_frame(stream_frame)
        shown_pages: list[bytes] = pages[:bank_slots]
        if not keyframe:
            self.predicted += 1
            if shader_check_is_unseen(self.predicted, self.arguments.merge_uploads, self.arguments.unseen_frames):
                self.see_unseen(stream_frame)
                return

        schedule: list[tuple[list[bytes], bool]] = shader_check_schedule(
            shown_pages, self.arguments.split_uploads, self.arguments.renders_per_frame
        )
        for render, (upload, _) in enumerate(schedule):
            label: str = f"frame {index}" if len(schedule) == 1 else f"frame {index} render {render}"
            self.upload(upload)
            if not self.check_render(label):
                return

    def key_slots(self) -> int:
        return shader_check_key_slots(self.arguments.slots, self.chain.width, self.chain.height)

    # The client takes in the frame's maps but renders only after the next frame's arrive.
    def see_unseen(self, stream_frame: StreamFrame) -> None:
        self.remember_frame(stream_frame)
        self.upload(stream_frame.pages)
        self.unseen += 1

    def remember_frame(self, stream_frame: StreamFrame) -> None:
        if not stream_frame.pages:
            return

        key_slots: int = self.key_slots()
        first_slot: int = shader_check_bank_first_slot(stream_frame.pages[0], shader_check_first_slot, key_slots)
        self.bank_frames[first_slot] = stream_frame

    def upload(self, pages: list[bytes]) -> None:
        key_slots: int = self.key_slots()
        for page in pages:
            slot: int = shader_check_slot(page, shader_check_first_slot, key_slots)
            if shader_check_page_fits_bank(page, key_slots, self.arguments.slots):
                self.held[slot] = page

    def check_render(self, label: str) -> bool:
        self.draw_world(label)
        # The model goes on as the client should, so each later frame the chain misses counts too.
        expected: numpy.ndarray | None = self.take_banks()
        should_decode: bool = expected is not None
        chain_decoded: bool
        picture: numpy.ndarray
        chain_decoded, picture = self.chain.render_frame()
        self.renders += 1
        if chain_decoded != should_decode:
            self.wrong += 1
            chain_action: str = "decoded" if chain_decoded else "skipped"
            client_action: str = "can" if should_decode else "cannot"
            print(f"  {label}: the chain {chain_action} it, the client model {client_action}")
            return False

        if chain_decoded and expected is not None:
            self.check_decoded(label, picture, expected)
        else:
            self.check_skipped(label, picture)
        self.check_wall(label)
        return True

    # The game draws its world before every render, so the text shaders write the strip again each time.
    def draw_world(self, label: str) -> None:
        pages: list[bytes] = list(self.held.values())
        self.chain.show(pages)
        if self.text is not None:
            self.check_strip(label, self.text, pages)

    def take_banks(self) -> numpy.ndarray | None:
        key_slots: int = self.key_slots()
        key_decoded: bool = self.take_bank(shader_check_first_slot, key_slots)
        predicted_decoded: bool = self.take_bank(shader_check_first_slot + key_slots, self.arguments.slots - key_slots)
        return self.shown if key_decoded or predicted_decoded else None

    def take_bank(self, first_slot: int, slots: int) -> bool:
        pending: StreamFrame | None = self.bank_frames.get(first_slot)
        if pending is None:
            return False

        frame: bytes
        pages: list[bytes]
        picture: numpy.ndarray | None
        frame, pages, picture = pending
        # Mcv3Channel.send refuses a frame with more pages than its bank, so the client never receives it.
        if not pages or len(pages) > slots:
            return False

        key_slots: int = self.key_slots()
        if any(self.held.get(shader_check_slot(page, shader_check_first_slot, key_slots)) != page for page in pages):
            return False

        width: int
        height: int
        width, height = struct.unpack_from(DIMENSIONS_FORMAT, frame, WIDTH_OFFSET)
        if (width, height) != (self.chain.width, self.chain.height):
            return False

        frame_id: int
        reference_id: int
        frame_id, reference_id = struct.unpack_from(FRAME_IDS_FORMAT, frame, FRAME_ID_OFFSET)
        if frame_id == reference_id:
            accepted: bool = self.key_id is None or frame_id != self.key_id
        else:
            delta: int | None = None if self.last_id is None else (frame_id - self.last_id) & ID_MASK
            newer: bool = delta is None or 0 < delta < ID_HALF_RANGE
            accepted = self.key is not None and reference_id == self.key_id and newer

        if not accepted:
            return False

        if picture is None:
            self.wrong += 1
            print("  the client model took a frame that the Java receiver refused")
            return False

        self.take_frame(frame, picture)

        return True

    def check_decoded(self, label: str, picture: numpy.ndarray, expected: numpy.ndarray) -> None:
        self.decoded += 1
        self.check_picture(label, picture, expected)

    def take_frame(self, frame: bytes, picture: numpy.ndarray) -> None:
        frame_id: int
        reference_id: int
        frame_id, reference_id = struct.unpack_from(FRAME_IDS_FORMAT, frame, FRAME_ID_OFFSET)
        if frame_id == reference_id:
            self.key = picture
            self.key_id = frame_id
        self.shown = picture
        self.last_id = frame_id

    def check_wall(self, label: str) -> None:
        if self.text is None or self.shown is None:
            return

        positions: tuple[numpy.ndarray, ...]
        texels: tuple[numpy.ndarray, ...]
        positions, texels = self.wall
        width: int
        height: int
        width, height = shader_check_screen
        screen: numpy.ndarray = numpy.frombuffer(self.chain.main.read(), numpy.uint8).reshape(height, width, RGBA_CHANNELS)
        drawn: numpy.ndarray = screen[positions][:, :CHANNELS]
        expected: numpy.ndarray = self.shown[texels]
        changed: int = int((drawn != expected).any(axis=1).sum())
        self.walls += 1
        if changed == 0:
            return

        self.walls_differ += 1
        print(f"  {label}: the wall differs from the picture in {changed} of {len(drawn)} pixels")

    def create_chain(self, width: Any, height: Any) -> "ShaderChain":
        chain: ShaderChain = ShaderChain(self.context, width, height, self.arguments.slots)
        if self.arguments.spirv:
            chain.compiled = shader_check_compile_via_spirv(chain.includes, self.arguments.spirv)

        return chain

    def create_text_pass(self, chain: "ShaderChain") -> "TextShaderPass | None":
        if not self.arguments.text_shaders:
            return None

        alphabet: str = shader_check_alphabet(self.arguments.text_shaders)
        return TextShaderPass(self.context, chain, alphabet)

    # show() wrote the model's strip; the text shaders draw over it
    def check_strip(self, label: str, text: "TextShaderPass", pages: list[bytes]) -> None:
        expected: numpy.ndarray = text.read_strip()
        text.draw(pages)
        actual: numpy.ndarray = text.read_strip()
        self.strips += 1
        difference: tuple[int, int] | None = shader_check_first_difference(expected, actual)
        if difference is None:
            return

        self.strips_differ += 1
        print(f"  {label}: the text shaders' strip differs first in slot {difference[0]}, row {difference[1]}")

    def check_skipped(self, label: str, picture: Any) -> None:
        self.skipped += 1
        if self.shown is not None and (not numpy.array_equal(picture, self.shown)):
            self.wrong += 1
            print(f"  {label} was skipped but the picture changed")

    def check_picture(self, label: str, picture: Any, expected: numpy.ndarray) -> None:
        if not numpy.array_equal(picture, expected):
            self.wrong += 1
            difference: Any = numpy.abs(picture.astype(int) - expected.astype(int))
            changed: int = int((difference.max(axis=2) > 0).sum())
            print(f"  {label} differs: {changed} pixels, max {difference.max()}")


# From the merge-th P frame on, every merge-th P frame starts a run of unseen ones.
def shader_check_is_unseen(ordinal: int, merge: int, unseen: int) -> bool:
    return merge > 0 and ordinal >= merge and ordinal % merge < unseen


# Each render's pages that arrive just before it, and whether it is the first render that holds the whole frame.
def shader_check_schedule(pages: list[bytes], split: bool, renders_per_upload: int) -> list[tuple[list[bytes], bool]]:
    uploads: list[list[bytes]] = [[page] for page in pages] if split else [pages]
    schedule: list[tuple[list[bytes], bool]] = []
    for upload_index, upload in enumerate(uploads):
        schedule.append((upload, upload_index == len(uploads) - 1))
        schedule.extend(([], False) for _ in range(renders_per_upload - 1))

    return schedule


# The screen pass's ray through each pixel center to the anchored wall, without pixels that float rounding moves to another texel.
def shader_check_wall_texels(video_width: int, video_height: int) -> tuple[tuple[numpy.ndarray, ...], tuple[numpy.ndarray, ...]]:
    width: int
    height: int
    width, height = shader_check_screen
    projection: numpy.ndarray = shader_timing_perspective(
        SHADER_TIMING_FIELD_OF_VIEW, width / height, SHADER_TIMING_NEAR, SHADER_TIMING_FAR
    ).astype(numpy.float64)
    rows: numpy.ndarray
    columns: numpy.ndarray
    rows, columns = numpy.mgrid[0:height, 0:width]
    normalized: numpy.ndarray = numpy.stack(
        [
            (columns + SHADER_CHECK_PIXEL_CENTER) / width * 2 - 1,
            (rows + SHADER_CHECK_PIXEL_CENTER) / height * 2 - 1,
            numpy.full(rows.shape, SHADER_CHECK_RAY_DEPTH),
            numpy.ones(rows.shape),
        ],
        axis=-1,
    )
    far: numpy.ndarray = normalized @ numpy.linalg.inv(projection)
    direction: numpy.ndarray = far[..., :-1] / far[..., -1:]
    top_left: numpy.ndarray = numpy.array(TEXT_WALL_TOP_LEFT)
    right: numpy.ndarray = numpy.array(TEXT_WALL_RIGHT)
    down: numpy.ndarray = numpy.array(TEXT_WALL_DOWN)
    normal: numpy.ndarray = numpy.cross(right, down)
    distance: numpy.ndarray = top_left @ normal / (direction @ normal)
    local: numpy.ndarray = direction * distance[..., None] - top_left
    across: numpy.ndarray = local @ right / (right @ right) / TEXT_WALL_TILES[0] * video_width
    along: numpy.ndarray = local @ down / (down @ down) / TEXT_WALL_TILES[1] * video_height
    inside: numpy.ndarray = (distance > 0) & (across >= 0) & (across < video_width) & (along >= 0) & (along < video_height)
    clear: numpy.ndarray = (numpy.abs(across - numpy.round(across)) > SHADER_CHECK_TEXEL_MARGIN) & (
        numpy.abs(along - numpy.round(along)) > SHADER_CHECK_TEXEL_MARGIN
    )
    positions: tuple[numpy.ndarray, ...] = numpy.nonzero(inside & clear)
    texels: tuple[numpy.ndarray, ...] = (along[positions].astype(int), across[positions].astype(int))
    return positions, texels


class ShaderChain:
    def __init__(self, context: Any | SimpleNamespace, width: Any | int, height: Any | int, slots: Any | int) -> None:
        self.context: Any | SimpleNamespace = context
        self.width: int = width
        self.height: int = height
        self.slots: int = slots
        self.key_slots: int = shader_check_key_slots(slots, width, height)
        self.includes: dict[str, str] = shader_check_generated(width, height, slots)
        self.programs: dict[tuple[Any, str], moderngl.Program] = {}
        self.framebuffers: dict[str, moderngl.Framebuffer] = {}
        self.arrays: dict[int, moderngl.VertexArray] = {}
        chain: dict[Any, Any] = shader_check_post_chain(width, height, slots)
        self.passes: list[dict[str, Any]] = chain[PASSES_KEY]
        self.main: moderngl.Texture = self.create_texture(*shader_check_screen)
        self.depth: moderngl.Texture = context.depth_texture(shader_check_screen)
        self.depth.compare_func = ""
        framebuffer: Any = context.framebuffer(depth_attachment=self.depth)
        framebuffer.clear(depth=0.0)
        framebuffer.release()
        self.targets: dict[str, moderngl.Texture] = {
            "minecraft:main": self.main,
            "minecraft:entity_outline": self.create_texture(*shader_check_screen),
        }
        self.persistent: list[str] = []
        for name, definition in chain[TARGETS_KEY].items():
            self.targets[name] = self.create_texture(
                definition.get("width", shader_check_screen[0]),
                definition.get("height", shader_check_screen[1]),
            )
            if definition.get("persistent"):
                self.persistent.append(name)
        for texture in self.targets.values():
            texture.filter = (context.NEAREST, context.NEAREST)
            texture.write(bytes(texture.width * texture.height * RGBA_CHANNELS))
        self.blit: moderngl.Program = context.program(vertex_shader=SHADER_CHECK_VERTEX, fragment_shader=SHADER_CHECK_BLIT)
        self.compiled: Path | None = None

    def create_texture(self, width: int, height: int) -> "moderngl.Texture":
        return self.context.texture((width, height), RGBA_CHANNELS, dtype="f1")

    def target(self, name: str) -> Any:
        target_name: str = (
            name if RESOURCE_NAMESPACE_SEPARATOR in name else f"{SHADER_CHECK_TARGET_PREFIX}{name}_{shader_check_screen_index}"
        )
        return self.targets[target_name]

    def program(self, name: str, vertex: str = SCREENQUAD_PROGRAM) -> Any:
        key: tuple[str, str] = (name, vertex)
        if key not in self.programs:
            source: str = self.shader_source(name, FRAGMENT_SHADER_SUFFIX)
            if vertex == SCREENQUAD_PROGRAM:
                vertex_source: str = SHADER_CHECK_VERTEX
            else:
                vertex_name: str = vertex.split(RESOURCE_PATH_SEPARATOR)[-1]
                vertex_source = self.shader_source(vertex_name, VERTEX_SHADER_SUFFIX)
            self.programs[key] = self.context.program(vertex_shader=vertex_source, fragment_shader=source)

        return self.programs[key]

    def shader_source(self, name: str, suffix: str) -> str:
        if self.compiled is not None:
            return (self.compiled / f"{name}{suffix}").read_text()

        source_name: str = name.removeprefix(KEY_SHADER_PREFIX)
        source: str = (shader_check_pack / SHADER_POST_PATH / f"{source_name}{suffix}").read_text()
        if name.startswith(KEY_SHADER_PREFIX):
            source = source.replace(SCREEN_INCLUDE, KEY_SCREEN_INCLUDE)

        return shader_check_desktop(shader_check_resolve(source, self.includes))

    def draw(self, program: Any | str, inputs: Any | dict[Any, Any], output: Any | str) -> None:
        for unit, (sampler, texture) in enumerate(inputs.items()):
            texture.use(unit)
            if f"{sampler}{SAMPLER_SUFFIX}" in program:
                program[f"{sampler}{SAMPLER_SUFFIX}"].value = unit
        if output not in self.framebuffers:
            self.framebuffers[output] = self.context.framebuffer(color_attachments=[self.targets[output]])
        self.framebuffers[output].use()
        if id(program) not in self.arrays:
            self.arrays[id(program)] = self.context.vertex_array(program, [])
        self.arrays[id(program)].render(mode=self.context.TRIANGLES, vertices=TRIANGLE_VERTICES)

    # Minecraft's outline passes (sobel, box blurs) only touch its outline target and are left out
    def steps(self) -> list[tuple[str, Any, dict[Any, Any], Any]]:
        steps: list[tuple[str, Any, dict[Any, Any], Any]] = []
        for step in self.passes:
            shader: Any = step["fragment_shader"]
            inputs: dict[Any, Any] = {}
            for entry in step.get(INPUTS_KEY, []):
                texture: Any = self.depth if entry.get("use_depth_buffer") else self.targets[entry[TARGET_KEY]]
                inputs[entry["sampler_name"]] = texture
            if shader == BLIT_SHADER:
                input_name: str = step[INPUTS_KEY][0][TARGET_KEY].split(RESOURCE_NAMESPACE_SEPARATOR)[-1]
                output_name: str = step[OUTPUT_KEY].split(RESOURCE_NAMESPACE_SEPARATOR)[-1]
                name: str = f"{BLIT_STEP_PREFIX}{input_name}{STEP_TARGET_SEPARATOR}{output_name}"
                steps.append((name, self.blit, inputs, step[OUTPUT_KEY]))
            elif shader.startswith(MCAV_SHADER_PREFIX):
                program_name: str = shader.split(RESOURCE_PATH_SEPARATOR)[-1]
                program_name = f"{KEY_SHADER_PREFIX}{program_name}" if KEY_SHADER_PREFIX in shader else program_name
                program: Any = self.program(program_name, step.get("vertex_shader", SCREENQUAD_PROGRAM))
                steps.append((program_name, program, inputs, step[OUTPUT_KEY]))

        return steps

    def reset(self) -> None:
        for name in self.persistent:
            texture: Any = self.targets[name]
            texture.write(bytes(texture.width * texture.height * RGBA_CHANNELS))

    def show(self, pages: list[bytes]) -> None:
        screen: numpy.ndarray = numpy.zeros((shader_check_screen[1], shader_check_screen[0], RGBA_CHANNELS), numpy.uint8)
        rows: int = page_rows(shader_check_screen[0])
        for page in pages:
            if not shader_check_page_fits_bank(page, self.key_slots, self.slots):
                continue
            symbols: numpy.ndarray = numpy.zeros(PAGE_SYMBOLS, numpy.uint32)
            symbols[: len(page)] = numpy.frombuffer(page, numpy.uint8)
            bits: numpy.ndarray = numpy.bitwise_or.reduce(
                [symbols[index::SYMBOLS_PER_PIXEL] << shift for index, shift in enumerate(SYMBOL_SHIFTS)]
            )
            packed: numpy.ndarray = numpy.stack(
                [
                    bits & MAXIMUM_CHANNEL,
                    bits >> BITS_PER_BYTE & MAXIMUM_CHANNEL,
                    bits >> 2 * BITS_PER_BYTE,
                    numpy.full_like(bits, MAXIMUM_CHANNEL),
                ],
                axis=1,
            ).astype(numpy.uint8)
            strip: numpy.ndarray = numpy.zeros((rows * shader_check_screen[0], RGBA_CHANNELS), numpy.uint8)
            strip[:PAGE_PIXELS] = packed
            slot: int = shader_check_slot(page, shader_check_first_slot, self.key_slots)
            first_row: int = shader_check_slot_row(slot, shader_check_screen[0])
            for row in range(rows):
                screen[shader_check_screen[1] - 1 - (first_row + row)] = strip[
                    row * shader_check_screen[0] : (row + 1) * shader_check_screen[0]
                ]
        self.main.write(screen.tobytes())

    def render_frame(self) -> tuple[bool, numpy.ndarray]:
        for _, program, inputs, output in self.steps():
            self.draw(program, inputs, output)
        status: numpy.ndarray = numpy.frombuffer(self.target(STATUS_TARGET).read(), numpy.uint8)
        picture: numpy.ndarray = numpy.frombuffer(self.target(PREVIOUS_TARGET).read(), numpy.uint8).reshape(
            self.height, self.width, RGBA_CHANNELS
        )[:, :, :CHANNELS]
        return (bool(status[0]), picture)


def page_rows(width: int) -> int:
    return (PAGE_PIXELS + width - 1) // width


class TextShaderPass:
    def __init__(self, context: Any, chain: ShaderChain, alphabet: str) -> None:
        self.context: Any = context
        self.chain: ShaderChain = chain
        self.colors: numpy.ndarray = shader_check_alphabet_colors(alphabet)
        includes: dict[str, str] = {**chain.includes, **TEXT_SHADER_MINECRAFT_INCLUDES, ALPHABET_INCLUDE: alphabet}
        self.program: Any = context.program(
            vertex_shader=self.resolve(VERTEX_SHADER_SUFFIX, includes),
            fragment_shader=self.resolve(FRAGMENT_SHADER_SUFFIX, includes),
        )
        self.framebuffer: Any = context.framebuffer(color_attachments=[chain.main])
        self.set_uniforms()

    def resolve(self, suffix: str, includes: dict[str, str]) -> str:
        source: str = (shader_check_pack / f"{TEXT_SHADER_PATH}{suffix}").read_text()
        return shader_check_resolve(source, includes)

    def set_uniforms(self) -> None:
        width: int
        height: int
        width, height = shader_check_screen
        projection: numpy.ndarray = shader_timing_perspective(
            SHADER_TIMING_FIELD_OF_VIEW, width / height, SHADER_TIMING_NEAR, SHADER_TIMING_FAR
        )
        model_view: numpy.ndarray = numpy.identity(len(projection), numpy.float32)
        self.program["ModelViewMat"].write(model_view.tobytes())
        self.program["ProjMat"].write(projection.tobytes())
        self.program["ScreenSize"].value = (width, height)
        self.program["ColorModulator"].value = TEXT_WHITE
        self.program["Sampler0"].value = TEXT_MAP_UNIT

    def draw(self, pages: list[bytes]) -> None:
        self.framebuffer.use()
        self.framebuffer.clear()
        for page in pages:
            symbols: numpy.ndarray = numpy.frombuffer(page, numpy.uint8)
            self.draw_map(symbols, TEXT_HIDDEN_CORNER)
        for stream in shader_check_screen_streams():
            anchor: numpy.ndarray = shader_check_anchor_symbols(stream)
            self.draw_map(anchor, TEXT_WALL_TOP_LEFT)

    def draw_map(self, symbols: numpy.ndarray, corner: tuple[float, float, float]) -> None:
        texture: Any = self.create_map(symbols)
        texture.use(TEXT_MAP_UNIT)
        quad: numpy.ndarray = shader_check_quad(corner)
        vertices: Any = self.context.buffer(quad.tobytes())
        indices: Any = self.context.buffer(numpy.array(TEXT_QUAD_INDICES, numpy.int32).tobytes())
        array: Any = self.context.vertex_array(
            self.program, [(vertices, TEXT_VERTEX_FORMAT, *TEXT_VERTEX_ATTRIBUTES)], index_buffer=indices
        )
        array.render(mode=self.context.TRIANGLES)
        for resource in (array, indices, vertices, texture):
            resource.release()

    def create_map(self, symbols: numpy.ndarray) -> Any:
        padded: numpy.ndarray = numpy.zeros(PAGE_SYMBOLS, numpy.uint8)
        padded[: len(symbols)] = symbols
        texels: numpy.ndarray = numpy.full((PAGE_SYMBOLS, RGBA_CHANNELS), MAXIMUM_CHANNEL, numpy.uint8)
        texels[:, :CHANNELS] = self.colors[padded]
        return self.context.texture((MAP_SIDE, MAP_SIDE), RGBA_CHANNELS, texels.tobytes())

    def read_strip(self) -> numpy.ndarray:
        width: int
        height: int
        width, height = shader_check_screen
        screen: numpy.ndarray = numpy.frombuffer(self.chain.main.read(), numpy.uint8).reshape(height, width, RGBA_CHANNELS)
        rows: int = page_rows(width) * (shader_check_first_slot + self.chain.slots)
        return screen[::-1][:rows]


def shader_check_alphabet_colors(alphabet: str) -> numpy.ndarray:
    table: re.Match[str] | None = ALPHABET_TABLE_PATTERN.search(alphabet)
    if table is None:
        message: str = "The alphabet has no symbol table!"
        raise ValueError(message)

    colors: numpy.ndarray = numpy.zeros((ALPHABET_SIZE, CHANNELS), numpy.uint8)
    for value in ALPHABET_ENTRY_PATTERN.findall(table.group(1)):
        entry: int = int(value)
        if entry == NO_SYMBOL_ENTRY:
            continue
        color: int = entry >> SYMBOL_BITS
        colors[entry & SYMBOL_MASK] = (color >> 2 * BITS_PER_BYTE, color >> BITS_PER_BYTE & MAXIMUM_CHANNEL, color & MAXIMUM_CHANNEL)

    return colors


def shader_check_screen_streams() -> list[int]:
    if shader_check_screen_index == 0:
        return [SHADER_CHECK_STREAM_ID]

    return [SHADER_CHECK_IDLE_STREAM_ID, SHADER_CHECK_STREAM_ID]


def shader_check_anchor_symbols(stream: int) -> numpy.ndarray:
    fields: list[int] = [*ANCHOR_TILE, *TEXT_WALL_TILES, ANCHOR_FACING, stream & SYMBOL_MASK, stream >> SYMBOL_BITS & SYMBOL_MASK]
    check: int = sum(fields) & SYMBOL_MASK
    return numpy.array([*ANCHOR_MAGIC, *fields, check], numpy.uint8)


def shader_check_quad(corner: tuple[float, float, float]) -> numpy.ndarray:
    origin: numpy.ndarray = numpy.array(corner, numpy.float32)
    right: numpy.ndarray = numpy.array(TEXT_WALL_RIGHT, numpy.float32)
    down: numpy.ndarray = numpy.array(TEXT_WALL_DOWN, numpy.float32)
    vertices: list[list[float]] = [
        [*(origin + across * right + along * down), *TEXT_WHITE, across, along] for across, along in TEXT_QUAD_CORNERS
    ]
    return numpy.array(vertices, numpy.float32)


def shader_check_alphabet(classpath: str) -> str:
    return shader_check_run_tools(classpath, ALPHABET_COMMAND)


def shader_check_first_difference(expected: numpy.ndarray, actual: numpy.ndarray) -> tuple[int, int] | None:
    differing: numpy.ndarray = numpy.flatnonzero((expected != actual).any(axis=(1, 2)))
    if differing.size == 0:
        return None

    rows: int = page_rows(shader_check_screen[0])
    first: int = int(differing[0])
    return (first // rows, first % rows)


def shader_check_generated(width: int, height: int, slots: int) -> dict[str, str]:
    configuration: str = LINE_SEPARATOR.join(
        shader_check_screens_configuration(slots, width, height)
        + ["const bool MCV3_DEBUG_VIEW = false;", "const ivec3 MCV3_OUTLINE_COLOR = ivec3(0, 0, 0);", ""]
    )
    key_slots: int = shader_check_key_slots(slots, width, height)
    bytes_height: int = shader_check_placeholders(width, height, slots)[BYTES_HEIGHT_PLACEHOLDER]
    screen: str = LINE_SEPARATOR.join(
        [
            f"const int MCV3_SCREEN_INDEX = {shader_check_screen_index};",
            f"const int MCV3_PAGE_SLOTS = {slots};",
            PREDICTED_BANK_DECLARATION,
            f"const int MCV3_KEY_SLOTS = {key_slots};",
            f"const int MCV3_FIRST_SLOT = {shader_check_first_slot};",
            f"const uint MCV3_STREAM_ID = {SHADER_CHECK_STREAM_ID}u;",
            f"const int MCV3_VIDEO_WIDTH = {width};",
            f"const int MCV3_VIDEO_HEIGHT = {height};",
            f"const int MCV3_BYTES_WIDTH = {SHADER_CHECK_BYTES_WIDTH};",
            f"const int MCV3_BYTES_HEIGHT = {bytes_height};",
            f"const int MCV3_CELLS_WIDTH = {shader_check_cells_width(width)};",
            f"const int MCV3_CELLS_HEIGHT = {shader_check_cells_height(height)};",
            "const int MCV3_DEBUG_TOP = 0;",
            "",
        ]
    )
    return {
        CONFIGURATION_INCLUDE: configuration,
        SCREEN_INCLUDE: screen,
        KEY_SCREEN_INCLUDE: screen.replace(PREDICTED_BANK_DECLARATION, KEY_BANK_DECLARATION),
    }


def shader_check_screens_configuration(slots: int, width: int, height: int) -> list[str]:
    key_slots: int = shader_check_key_slots(slots, width, height)
    if shader_check_screen_index == 0:
        return [
            "const int MCV3_SCREENS = 1;",
            f"{TOTAL_SLOTS_DECLARATION_PREFIX}{slots};",
            f"const uint MCV3_SCREEN_STREAMS[1] = uint[1]({SHADER_CHECK_STREAM_ID}u);",
            f"const int MCV3_SCREEN_SLOTS[1] = int[1]({slots});",
            f"const int MCV3_SCREEN_KEY_SLOTS[1] = int[1]({key_slots});",
            "const int MCV3_SCREEN_FIRST_SLOTS[1] = int[1](0);",
        ]

    total_slots: int = SHADER_CHECK_IDLE_SLOTS + slots
    idle_key_slots: int = shader_check_key_slots(SHADER_CHECK_IDLE_SLOTS, width, height)
    return [
        "const int MCV3_SCREENS = 2;",
        f"{TOTAL_SLOTS_DECLARATION_PREFIX}{total_slots};",
        f"const uint MCV3_SCREEN_STREAMS[2] = uint[2]({SHADER_CHECK_IDLE_STREAM_ID}u, {SHADER_CHECK_STREAM_ID}u);",
        f"const int MCV3_SCREEN_SLOTS[2] = int[2]({SHADER_CHECK_IDLE_SLOTS}, {slots});",
        f"const int MCV3_SCREEN_KEY_SLOTS[2] = int[2]({idle_key_slots}, {key_slots});",
        f"const int MCV3_SCREEN_FIRST_SLOTS[2] = int[2](0, {SHADER_CHECK_IDLE_SLOTS});",
    ]


def shader_check_placeholders(width: Any, height: Any, slots: Any) -> dict[Any, Any]:
    return {
        "VIDEO_WIDTH": width,
        "VIDEO_HEIGHT": height,
        "BYTES_WIDTH": SHADER_CHECK_BYTES_WIDTH,
        BYTES_HEIGHT_PLACEHOLDER: (slots * PAGE_CAPACITY // RGBA_CHANNELS + SHADER_CHECK_BYTES_WIDTH - 1) // SHADER_CHECK_BYTES_WIDTH,
        "PAGES_WIDTH": SHADER_CHECK_PAGE_TEXELS * slots,
        "CRC_WIDTH": SHADER_CHECK_CRC_TEXELS * slots,
        "CELLS_WIDTH": shader_check_cells_width(width),
        "CELLS_HEIGHT": shader_check_cells_height(height) + 1,
    }


def shader_check_cells_width(width: Any) -> Any:
    return (width + SHADER_CHECK_CELL_SIZE - 1) // SHADER_CHECK_CELL_SIZE


def shader_check_cells_height(height: Any) -> Any:
    return (height + SHADER_CHECK_CELL_SIZE - 1) // SHADER_CHECK_CELL_SIZE


def shader_check_post_chain(width: Any, height: Any, slots: Any) -> dict[Any, Any]:
    template_path: Path = shader_check_pack.parent / CHAIN_NAME
    text: str = template_path.read_text().replace("@S@", str(shader_check_screen_index))
    for name, value in shader_check_placeholders(width, height, slots).items():
        text = text.replace(f"@{name}@", str(value))
    template: Any = json.loads(text)
    targets: dict[Any, Any] = dict(template["screen_targets"])
    targets.update(template[TARGETS_KEY])
    return {TARGETS_KEY: targets, PASSES_KEY: template["decode"] + template["draw"] + template["tail"]}


# Minecraft 26.3 compiles the pack for Vulkan, whose vertex index is gl_VertexIndex
def shader_check_desktop(source: str) -> str:
    return source.replace("gl_VertexIndex", "gl_VertexID")


def shader_check_resolve(source: Any | str, includes: Any, seen: set[str] | None = None) -> str:
    seen = set() if seen is None else seen

    def include(match: re.Match[str]) -> str:
        name: Any = match.group(1)
        if name in seen:
            return ""

        seen.add(name)
        if name in includes:
            text: Any = includes[name]
        else:
            namespace: str
            path: str
            namespace, path = name.split(RESOURCE_NAMESPACE_SEPARATOR)
            text = (shader_check_pack / ASSETS_NAME / namespace / SHADER_INCLUDE_PATH / path).read_text()

        return shader_check_resolve(text, includes, seen)

    return INCLUDE_DIRECTIVE_PATTERN.sub(include, source)


def shader_check_page_number(page: bytes) -> int:
    return shader_check_page_bits(page, SHADER_CHECK_PAGE_NUMBER_FIRST_BIT, SHADER_CHECK_PAGE_NUMBER_BITS)


def shader_check_page_bits(page: bytes, first_bit: int, bit_count: int) -> int:
    value: int = 0
    for bit in range(bit_count):
        symbol_bit: int = first_bit + bit
        value |= (page[symbol_bit // SYMBOL_BITS] >> symbol_bit % SYMBOL_BITS & 1) << bit

    return value


def shader_check_key_slots(slots: int, width: int, height: int) -> int:
    half: int = (slots + SHADER_CHECK_BANKS - 1) // SHADER_CHECK_BANKS
    bound: int = shader_check_trivial_keyframe_bound(width, height)
    trivial_pages: int = (bound + PAGE_CAPACITY - 1) // PAGE_CAPACITY
    wanted: int = max(half, trivial_pages)
    return min(slots, wanted)


def shader_check_trivial_keyframe_bound(width: int, height: int) -> int:
    roots: int = ((width + SUPERBLOCK_SIZE - 1) // SUPERBLOCK_SIZE) * ((height + SUPERBLOCK_SIZE - 1) // SUPERBLOCK_SIZE)
    groups: int = (roots + MASK_BITS - 1) // MASK_BITS
    checkpoints: int = (groups + DIRECTORY_GROUPS - 1) // DIRECTORY_GROUPS
    walks: int = (roots + WALK_STRIDE - 1) // WALK_STRIDE
    words: int = groups + checkpoints + BLOCK_SIZES + walks
    return HEADER_BYTES + words * WORD_BYTES + roots * TRIVIAL_ROOT_BYTES


def shader_check_slot(page: bytes, first_slot: int, key_slots: int) -> int:
    number: int = shader_check_page_number(page)
    bank_first_slot: int = shader_check_bank_first_slot(page, first_slot, key_slots)
    return bank_first_slot + number


def shader_check_bank_first_slot(page: bytes, first_slot: int, key_slots: int) -> int:
    bank_offset: int = 0 if shader_check_page_is_keyframe(page) else key_slots
    return first_slot + bank_offset


def shader_check_page_fits_bank(page: bytes, key_slots: int, slots: int) -> bool:
    number: int = shader_check_page_number(page)
    bank_slots: int = key_slots if shader_check_page_is_keyframe(page) else slots - key_slots
    return number < bank_slots


def shader_check_page_is_keyframe(page: bytes) -> bool:
    return shader_check_page_bits(page, SHADER_CHECK_PAGE_TYPE_FIRST_BIT, SHADER_CHECK_PAGE_TYPE_BITS) == KEYFRAME


def shader_check_slot_row(slot: int, window_width: int) -> int:
    return slot * page_rows(window_width)


def shader_check_strip_rows(total_slots: int, screens: int, window_width: int) -> int:
    return shader_check_slot_row(total_slots, window_width) + screens


def shader_check_compile_via_spirv(includes: dict[str, str], classpath: str) -> Path:
    work: Path = Path(tempfile.mkdtemp(prefix=SPIRV_DIRECTORY_PREFIX))
    generated: Path = work / GENERATED_INCLUDES_NAME
    generated.mkdir()
    for name, text in includes.items():
        (generated / name.split(RESOURCE_NAMESPACE_SEPARATOR)[1]).write_text(text)
    compiled: Path = work / COMPILED_SHADERS_NAME
    variants: tuple[tuple[str, Path], ...] = (
        (includes[SCREEN_INCLUDE], compiled),
        (includes[KEY_SCREEN_INCLUDE], compiled / KEY_SHADER_PREFIX),
    )
    screen_file: Path = generated / SCREEN_INCLUDE.split(RESOURCE_NAMESPACE_SEPARATOR)[1]
    for screen, output in variants:
        screen_file.write_text(screen)
        shader_check_run_tools(
            classpath, SHADER_COMPILE_COMMAND, str(shader_check_pack), str(generated), str(output), POST_ONLY_FLAG
        )

    return compiled


# a restarted keyframe may move the id backwards, a P frame may not
def shader_check_check_restart(
    context: "moderngl.Context", slots: Any, tools_classpath: str, classpath: str | None = None
) -> int:
    chain: ShaderChain = ShaderChain(context, SUPERBLOCK_SIZE, SUPERBLOCK_SIZE, slots)
    if classpath:
        chain.compiled = shader_check_compile_via_spirv(chain.includes, classpath)
    restart_pages: list[list[bytes]] = shader_check_restart_pages(tools_classpath)
    failures: int = 0
    committed: int = 0
    held_id: int | None = None
    for index, (frame_id, _, _, should_decode, expected_color) in enumerate(SHADER_CHECK_RESTART_CASES):
        chain.show(restart_pages[index])
        chain_decoded: bool
        picture: numpy.ndarray
        chain_decoded, picture = chain.render_frame()
        if should_decode:
            held_id = frame_id
            committed += 1
        state: tuple[Any, ...] = struct.unpack(SHADER_CHECK_STATE_FORMAT, chain.target(STATE_TARGET).read())
        state_held_id: int = state[STATE_HELD_ID_FIELD]
        state_commits: int = state[STATE_COMMITS_FIELD]
        expected: numpy.ndarray = numpy.full((SUPERBLOCK_SIZE, SUPERBLOCK_SIZE, CHANNELS), expected_color, numpy.uint8)
        if (
            chain_decoded != should_decode
            or not numpy.array_equal(picture, expected)
            or state_held_id != held_id
            or (state_commits != committed)
        ):
            failures += 1
            print(
                f"  restart case {index} (id {frame_id}): decoded {chain_decoded}, expected {should_decode}; "
                f"held id {state_held_id}, expected {held_id}; commits {state_commits}, expected {committed}"
            )
    print(f"keyframe restart: {len(SHADER_CHECK_RESTART_CASES)} checks, {failures} wrong")

    return failures


def shader_check_restart_pages(classpath: str) -> list[list[bytes]]:
    specifications: list[str] = [
        FRAME_FIELD_SEPARATOR.join(map(str, (frame_id, reference_id, *color)))
        for frame_id, reference_id, color, _, _ in SHADER_CHECK_RESTART_CASES
    ]
    with tempfile.TemporaryDirectory() as folder:
        archive: Path = Path(folder) / RESTART_ARCHIVE_NAME
        size: str = str(SUPERBLOCK_SIZE)
        shader_check_run_tools(classpath, SOLID_FRAMES_COMMAND, str(archive), size, size, *specifications)
        return shader_check_java_pages(classpath, archive, Path(folder))


def shader_timing_main() -> None:
    global shader_check_pack
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Time GPU passes for new and repeated pages; the first round warms up and is excluded. Exit 1 if a "
            "frame does not decode on arrival, decodes again from the same pages, or gives different pixels in a "
            "later round; 2 on invalid options. Pages come from Mcv3Tools pages; --reference supplies an archived "
            "v2 mcvideo package to make them instead."
        ),
    )
    parser.add_argument("streams", nargs="+")
    parser.add_argument(BACKEND_OPTION, choices=(EGL_BACKEND, GLX_BACKEND), default=None)
    parser.add_argument(SLOTS_OPTION, type=int, default=DEFAULT_SLOTS)
    parser.add_argument("--rounds", type=int, default=SHADER_TIMING_DEFAULT_ROUNDS)
    parser.add_argument("--repeats", type=int, default=SHADER_TIMING_DEFAULT_REPEATS)
    parser.add_argument(JSON_OPTION, type=Path)
    parser.add_argument(PACK_OPTION, type=Path, help="another pack source folder, with its sibling chain.json")
    parser.add_argument(CLASSPATH_OPTION, metavar=SPIRV_USAGE_NAME, help=CLASSPATH_HELP)
    parser.add_argument("--reference", type=Path, help="reference package root for an archived v2 baseline")
    parser.add_argument(SPIRV_OPTION, metavar=SPIRV_USAGE_NAME, help=SPIRV_HELP)
    arguments: argparse.Namespace = parser.parse_args()
    if arguments.rounds < SHADER_TIMING_MINIMUM_ROUNDS or arguments.repeats < 1 or arguments.slots < 1:
        message: str = "The run needs at least two rounds, one repeat and one page slot!"
        parser.error(message)

    if arguments.pack:
        shader_check_pack = arguments.pack

    if arguments.reference:
        sys.path.insert(0, str(arguments.reference))
        from mcvideo.transport import make_pages as page_maker
    else:
        page_maker = None
        arguments.classpath = shader_check_tools_classpath(parser, arguments.classpath)
    context: moderngl.Context = shader_check_create_context(arguments.backend)
    renderer: Any = context.info[GL_RENDERER_KEY]
    version: Any = context.info[GL_VERSION_KEY]
    print(renderer, version)
    report: dict[str, Any] = dict(
        renderer=renderer,
        version=version,
        rounds=arguments.rounds,
        repeats=arguments.repeats,
        streams={},
    )
    failures: int = 0
    for stream in arguments.streams:
        result: dict[str, Any]
        stream_failures: int
        result, stream_failures = shader_timing_stream(context, arguments, page_maker, stream)
        report["streams"][Path(stream).name] = result
        failures += stream_failures
    if arguments.json:
        arguments.json.write_text(json.dumps(report, indent=REPORT_INDENT))
    sys.exit(FAILURE_EXIT_CODE if failures else SUCCESS_EXIT_CODE)


def shader_timing_stream(
    context: "moderngl.Context",
    arguments: argparse.Namespace,
    page_maker: Any,
    stream: str
) -> tuple[dict[str, Any], int]:
    frames: list[bytes] = list(read_archive(stream))
    width: int
    height: int
    width, height = struct.unpack_from(DIMENSIONS_FORMAT, frames[0], WIDTH_OFFSET)
    chain: TimedShaderChain = TimedShaderChain(context, width, height, arguments.slots)
    pages: list[Any] = shader_timing_pages(arguments, page_maker, stream, frames)
    keyframes: list[bool] = [
        frame[FRAME_ID_OFFSET:REFERENCE_ID_OFFSET] == frame[REFERENCE_ID_OFFSET:HEADER_BYTES]
        if frame[VERSION_OFFSET] == VERSION
        else bool(frame[VERSION_2_FLAGS_OFFSET] & 1)
        for frame in frames
    ]
    if arguments.spirv:
        chain.compiled = shader_check_compile_via_spirv(chain.includes, arguments.spirv)
    rounds: ShaderTimingRounds = ShaderTimingRounds(chain, pages, keyframes, arguments.repeats)
    for round_index in range(arguments.rounds):
        rounds.run(round_index)
    result: dict[str, Any] = dict(
        width=width,
        height=height,
        frames=len(frames),
        mismatches=rounds.mismatches,
        new_keyframe=shader_timing_summarize(rounds.new_keyframes, rounds.names),
        new_predicted_frame=shader_timing_summarize(rounds.new_predicted_frames, rounds.names),
        idle=shader_timing_summarize(rounds.idle, rounds.names),
    )
    shader_timing_print(Path(stream).name, result, rounds.names, arguments.rounds - 1)

    return result, rounds.failures + rounds.mismatches


def shader_timing_pages(arguments: argparse.Namespace, page_maker: Any, stream: str, frames: list[bytes]) -> list[list[bytes]]:
    if page_maker is not None:
        return [page_maker(frame, SHADER_CHECK_STREAM_ID, SYMBOL_BITS) for frame in frames]

    with tempfile.TemporaryDirectory() as folder:
        return shader_check_java_pages(arguments.classpath, stream, Path(folder))


class TimedShaderChain(ShaderChain):
    def __init__(self, context: "moderngl.Context", width: Any, height: Any, slots: Any) -> None:
        super().__init__(context, width, height, slots)
        self.queries: dict[str, moderngl.Query] = {}

    def show(self, pages: list[bytes]) -> None:
        super().show(pages)
        rows: int = page_rows(shader_check_screen[0])
        row: int = (
            shader_check_screen[1]
            - 1
            - (shader_check_first_slot + self.slots) * rows
            - shader_check_screen_index
        )
        self.main.write(
            shader_timing_descriptor_row(shader_check_screen[0]).tobytes(),
            viewport=(0, row, shader_check_screen[0], 1),
        )

    # untimed load, so the timed chain does not start at an idle GPU clock
    def warm(self) -> None:
        for _ in range(SHADER_TIMING_WARM_UP_FRAMES):
            self.draw(self.blit, {BLIT_INPUT_SAMPLER: self.main}, SCREEN_TARGET)

    def timed_frame(self, repeats: int) -> tuple[bool, dict[str, float]]:
        self.warm()
        times: dict[str, Any] = {}
        for name, program, inputs, output in self.steps():
            if name.startswith(BLIT_STEP_PREFIX):
                self.draw(program, inputs, output)
                continue
            if name == COPY_STEP:
                target_name: str = output.split(RESOURCE_NAMESPACE_SEPARATOR)[-1].removeprefix(MCV3_TARGET_PREFIX)
                name = f"{name}{STEP_TARGET_SEPARATOR}{target_name}"
            if name not in self.queries:
                self.queries[name] = self.context.query(time=True)
            query: Any = self.queries[name]
            count: int = repeats if name == DECODE_STEP else 1
            with query:
                self.draw_repeatedly(count, program, inputs, output)
            times[name] = query.elapsed / count / NANOSECONDS_PER_MILLISECOND
        status: numpy.ndarray = numpy.frombuffer(self.target(STATUS_TARGET).read(), numpy.uint8)
        return (bool(status[0]), times)

    def draw_repeatedly(self, count: int, program: str, inputs: Any, output: str) -> None:
        for _ in range(count):
            self.draw(program, inputs, output)


def shader_timing_descriptor_row(width: int) -> numpy.ndarray:
    floats: list[float] = [
        *SHADER_TIMING_TOP_LEFT,
        SHADER_TIMING_CELLS[0],
        *SHADER_TIMING_RIGHT,
        SHADER_TIMING_CELLS[1],
        *SHADER_TIMING_DOWN,
        0.0,
    ]
    perspective: numpy.ndarray = shader_timing_perspective(
        SHADER_TIMING_FIELD_OF_VIEW, SHADER_TIMING_ASPECT_RATIO, SHADER_TIMING_NEAR, SHADER_TIMING_FAR
    )
    floats += list(perspective.reshape(-1))
    row: numpy.ndarray = numpy.zeros((width, RGBA_CHANNELS), numpy.uint8)
    row[:, ALPHA_CHANNEL] = MAXIMUM_CHANNEL
    row[0, :CHANNELS] = tuple(STRIP_MAGIC)
    row[1, 0] = DESCRIPTOR_MARKER
    for index, value in enumerate(floats):
        packed: bytes = struct.pack(FLOAT_FORMAT, value)
        pixel: int = SHADER_TIMING_FIRST_FLOAT_PIXEL + index * SHADER_TIMING_PIXELS_PER_FLOAT
        row[pixel, :CHANNELS] = tuple(packed[:CHANNELS])
        row[pixel + 1, 0] = packed[CHANNELS]

    return row


# column-major, like GLSL's mat4 constructor
def shader_timing_perspective(field_of_view_y: float, aspect_ratio: float, near: float, far: float) -> numpy.ndarray:
    focal_length: Any = 1.0 / numpy.tan(numpy.radians(field_of_view_y) / 2)
    matrix: numpy.ndarray = numpy.zeros((4, 4), numpy.float32)
    matrix[0, 0] = focal_length / aspect_ratio
    matrix[1, 1] = focal_length
    matrix[2, 2] = (far + near) / (near - far)
    matrix[2, 3] = -1.0
    matrix[3, 2] = 2 * far * near / (near - far)
    return matrix


class ShaderTimingRounds:
    def __init__(self, chain: TimedShaderChain, pages: list[list[bytes]], keyframes: list[bool], repeats: int) -> None:
        self.chain: TimedShaderChain = chain
        self.pages: list[list[bytes]] = pages
        self.keyframes: list[bool] = keyframes
        self.repeats: int = repeats
        self.names: tuple[str, ...] | None = None
        self.first_pictures: list[bytes] | None = None
        self.new_keyframes: list[dict[str, float]] = []
        self.new_predicted_frames: list[dict[str, float]] = []
        self.idle: list[dict[str, float]] = []
        self.mismatches: int = 0
        self.failures: int = 0

    def run(self, round_index: int) -> None:
        self.chain.reset()
        pictures: list[bytes] = []
        for index, page_list in enumerate(self.pages):
            pictures.append(self.time_frame(round_index, index, page_list))
        self.compare(pictures)

    def time_frame(self, round_index: int, index: int, page_list: list[bytes]) -> bytes:
        self.chain.show(page_list)
        decoded: bool
        times: dict[str, float]
        decoded, times = self.chain.timed_frame(self.repeats)
        self.names = tuple(times)
        times[TOTAL_TIMING_NAME] = sum(times[name] for name in self.names)
        self.chain.show(page_list)
        decoded_again: bool
        idle_times: dict[str, float]
        decoded_again, idle_times = self.chain.timed_frame(1)
        idle_times[TOTAL_TIMING_NAME] = sum(idle_times[name] for name in self.names)
        picture: Any = self.chain.target(PREVIOUS_TARGET).read()
        if not decoded or decoded_again:
            self.failures += 1
            print(f"  frame {index}: decoded {decoded}, decoded again {decoded_again}")
        if round_index > 0:
            samples: list[dict[str, float]] = self.new_keyframes if self.keyframes[index] else self.new_predicted_frames
            samples.append(times)
            self.idle.append(idle_times)

        return picture

    def compare(self, pictures: list[bytes]) -> None:
        if self.first_pictures is None:
            self.first_pictures = pictures
        else:
            self.mismatches += sum(
                1 for first_picture, picture in zip(self.first_pictures, pictures) if first_picture != picture
            )


def shader_timing_summarize(samples: list[dict[str, float]], names: tuple[str, ...]) -> dict[str, dict[str, float | int]]:
    summary: dict[str, dict[str, float]] = {}
    for name in names + (TOTAL_TIMING_NAME,):
        values: numpy.ndarray = numpy.array([sample[name] for sample in samples]) if samples else numpy.zeros(1)
        summary[name] = dict(mean=float(values.mean()), p95=float(numpy.percentile(values, TAIL_PERCENTILE)), count=len(samples))

    return summary


def shader_timing_print(
    stream_name: str,
    result: dict[str, dict[str, dict[str, float | int]] | int],
    names: tuple[str, ...],
    rounds_counted: int
) -> None:
    print(
        f"{stream_name} ({result['width']}x{result['height']}, {result['frames']} frames, {rounds_counted} rounds counted, "
        f"{result['mismatches']} picture mismatches between rounds)"
    )
    print(f"  {'pass (ms)':<24} {'new P frame mean/p95':>22} {'new keyframe mean/p95':>22} {'no new video mean/p95':>22}")
    for name in names + (TOTAL_TIMING_NAME,):
        cells: list[dict[str, float | int] | Any] = [result[kind][name] for kind in ("new_predicted_frame", "new_keyframe", "idle")]
        shown: list[str] = [f"{cell['mean']:9.3f} / {cell['p95']:9.3f}" for cell in cells]
        print(f"  {name:<24} {shown[0]:>22} {shown[1]:>22} {shown[2]:>22}")


def strip_check_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Validate six-bit transport pages, anchor descriptors, decision squares and monotonic decoded-frame "
            "counters in debug-view PNG screenshots. Exit 1 if any check fails; 2 if no PNG screenshots exist or "
            "options are invalid."
        ),
    )
    parser.add_argument("captures", type=Path)
    parser.add_argument(SLOTS_OPTION, type=int, required=True)
    parser.add_argument("--video-width", type=int, required=True)
    parser.add_argument(
        "--screens", type=int, default=STRIP_CHECK_DEFAULT_SCREENS, help="number of screens sharing the strip (default: %(default)s)"
    )
    parser.add_argument(
        "--screen", type=int, default=0, help="zero-based screen index for its anchor descriptor (default: 0)",
    )
    parser.add_argument(
        "--first-slot", type=int, default=0, help="first global page slot for this screen (default: 0)"
    )
    parser.add_argument(
        "--total-slots", type=int, help="total page slots across all screens (defaults to --slots)"
    )
    parser.add_argument(
        "--debug-top", type=int, default=0, help="rows between the anchor descriptors and debug view (default: 0)",
    )
    arguments: argparse.Namespace = parser.parse_args()
    from PIL import Image

    captures: list[Any] = sorted(arguments.captures.glob(SCREENSHOT_GLOB))
    if not captures:
        message: str = f"Folder {arguments.captures} holds no PNG screenshots!"
        parser.error(message)

    check: StripCheck = StripCheck(arguments)
    for capture in captures:
        screen: numpy.ndarray = numpy.asarray(Image.open(capture).convert(RGB_MODE))
        check.check_capture(capture.name, screen)
    summary: dict[Any, Any] = check.summary(len(captures))
    for name, reason in check.failures[:STRIP_CHECK_PRINTED_FAILURES]:
        print(f"{name}: {reason}")
    print(json.dumps(summary))
    sys.exit(FAILURE_EXIT_CODE if check.failures else SUCCESS_EXIT_CODE)


class StripCheck:
    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments: argparse.Namespace = arguments
        self.total_slots: int = arguments.total_slots if arguments.total_slots is not None else arguments.slots
        self.valid: Counter[int] = Counter()
        self.invalid: Counter[tuple[int, str]] = Counter()
        self.distinct_pages: set[tuple[int, int]] = set()
        self.descriptors: int = 0
        self.decisions: Counter[str] = Counter()
        self.failures: list[tuple[str, str]] = []
        self.counts: list[int] = []
        self.captures_with_squares: int = 0

    def check_capture(self, name: Any, screen: numpy.ndarray) -> None:
        width: Any = screen.shape[1]
        rows: Any = page_rows(width)
        pages: dict[int, bool] = self.read_pages(screen, rows)
        self.check_descriptor(name, screen, rows)

        if self.arguments.video_width + STRIP_CHECK_MARGIN + (self.arguments.slots + STRIP_CHECK_EXTRA_SQUARES) * STRIP_CHECK_STEP > width:
            return

        self.captures_with_squares += 1
        top: Any = self.total_slots * rows + self.arguments.screens + self.arguments.debug_top
        colors: list[tuple[int, ...]] = self.read_squares(name, screen, top)
        self.check_slot_squares(name, colors, pages)
        self.check_decision(name, colors)
        self.check_counter(name, colors)

    def read_pages(self, screen: numpy.ndarray, rows: Any) -> dict[int, bool]:
        pages: dict[int, bool] = {}
        for slot in range(self.arguments.slots):
            try:
                page: PageHeader = strip_check_read_strip_page(
                    strip_check_page_symbols(screen, self.arguments.first_slot + slot, rows)
                )
                pages[slot] = True
                self.valid[slot] += 1
                self.distinct_pages.add((page.frame_id, page.number))
            except ValueError as exception:
                pages[slot] = False
                self.invalid[slot, str(exception)] += 1

        return pages

    def check_descriptor(self, name: Any, screen: numpy.ndarray, rows: Any) -> None:
        descriptor_row: Any = self.total_slots * rows + self.arguments.screen
        colors: list[tuple[int, ...]] = [
            tuple(int(channel) for channel in screen[descriptor_row, column]) for column in range(len(STRIP_CHECK_DESCRIPTOR))
        ]
        if colors == STRIP_CHECK_DESCRIPTOR:
            self.descriptors += 1
        else:
            self.failures.append((name, "descriptor"))

    def read_squares(self, name: Any, screen: numpy.ndarray, top: Any) -> list[tuple[int, ...]]:
        colors: list[tuple[int, ...]] = []
        for square in range(self.arguments.slots + STRIP_CHECK_EXTRA_SQUARES):
            left: Any = self.arguments.video_width + STRIP_CHECK_MARGIN + square * STRIP_CHECK_STEP
            region: numpy.ndarray = screen[top : top + STRIP_CHECK_SQUARE, left : left + STRIP_CHECK_SQUARE].reshape(-1, CHANNELS)
            if numpy.any(region != region[0]):
                self.failures.append((name, f"square {square} is not one color"))
            colors.append(tuple(int(channel) for channel in region[0]))

        return colors

    def check_slot_squares(self, name: Any, colors: list[tuple[int, ...]], pages: dict[int, bool]) -> None:
        for slot in range(self.arguments.slots):
            if colors[slot] != (STRIP_CHECK_GREEN if pages[slot] else STRIP_CHECK_RED):
                self.failures.append((name, f"slot {slot} square {colors[slot]}, page valid {pages[slot]}"))

    def check_decision(self, name: Any, colors: list[tuple[int, ...]]) -> None:
        decision: str = STRIP_CHECK_DECISIONS.get(colors[self.arguments.slots], STRIP_CHECK_OTHER_DECISION)
        self.decisions[decision] += 1
        if decision in (STRIP_CHECK_CANNOT_DECODE, STRIP_CHECK_OTHER_DECISION):
            self.failures.append((name, f"decision {colors[self.arguments.slots]}"))

    def check_counter(self, name: Any, colors: list[tuple[int, ...]]) -> None:
        count: int = 0
        for index, color in enumerate(colors[self.arguments.slots + 1 :]):
            if len(set(color)) != 1:
                self.failures.append((name, f"counter byte {index} not gray: {color}"))
            count |= color[0] << BITS_PER_BYTE * index
        if self.counts and count < self.counts[-1]:
            self.failures.append((name, f"counter went down from {self.counts[-1]} to {count}"))
        self.counts.append(count)

    def summary(self, captures: int) -> dict[Any, Any]:
        return {
            "captures": captures,
            "valid_pages_per_slot": {slot: self.valid[slot] for slot in sorted(self.valid)},
            "slots_without_a_page": {f"{slot}: {reason}": count for (slot, reason), count in sorted(self.invalid.items())},
            "distinct_pages": len(self.distinct_pages),
            "descriptor_rows": self.descriptors,
            "captures_with_squares": self.captures_with_squares,
            "decisions": dict(self.decisions),
            "counter": [self.counts[0], self.counts[-1]] if self.counts else None,
            "failures": len(self.failures),
        }


class PageHeader(NamedTuple):
    magic: bytes
    version: int
    symbol_bits: int
    flags: int
    stream_id: int
    frame_id: int
    number: int
    count: int
    reference_id: int
    frame_bytes: int
    crc: int


def strip_check_read_strip_page(symbols: numpy.ndarray) -> PageHeader:
    if len(symbols) < STRIP_CHECK_HEADER_SYMBOLS:
        message: str = "The strip page header is truncated!"
        raise ValueError(message)

    header: PageHeader = strip_check_read_header(symbols)
    if not strip_check_is_header_supported(header):
        message = "The page header is not supported!"
        raise ValueError(message)

    if not strip_check_is_metadata_valid(header):
        message = "The page metadata is invalid!"
        raise ValueError(message)

    raw: bytes = strip_check_read_page_bytes(symbols, header)
    if strip_check_page_crc(raw) != header.crc:
        message = "The page CRC does not match!"
        raise ValueError(message)

    return header


def strip_check_read_header(symbols: numpy.ndarray) -> PageHeader:
    bits: numpy.ndarray = strip_check_unpack_symbols(symbols[:STRIP_CHECK_HEADER_SYMBOLS])
    raw: bytes = numpy.packbits(bits[: PAGE_HEADER.size * BITS_PER_BYTE], bitorder=BIT_ORDER).tobytes()
    return PageHeader._make(PAGE_HEADER.unpack(raw))


def strip_check_unpack_symbols(symbols: numpy.ndarray) -> numpy.ndarray:
    return (symbols[:, None] >> numpy.arange(SYMBOL_BITS) & 1).astype(numpy.uint8).ravel()


def strip_check_is_header_supported(header: PageHeader) -> bool:
    return (
        header.magic == PAGE_MAGIC
        and header.version == PAGE_VERSION
        and header.symbol_bits == SYMBOL_BITS
        and header.flags <= MAXIMUM_PAGE_FLAGS
    )


def strip_check_is_metadata_valid(header: PageHeader) -> bool:
    page_count: int = (header.frame_bytes + PAGE_CAPACITY - 1) // PAGE_CAPACITY
    return MINIMUM_FRAME_BYTES <= header.frame_bytes <= MAXIMUM_FRAME_BYTES and header.count == page_count and header.number < header.count


def strip_check_read_page_bytes(symbols: numpy.ndarray, header: PageHeader) -> bytes:
    size: int = min(PAGE_CAPACITY, header.frame_bytes - header.number * PAGE_CAPACITY)
    bit_count: int = (PAGE_HEADER.size + size) * BITS_PER_BYTE
    symbol_count: int = (bit_count + SYMBOL_BITS - 1) // SYMBOL_BITS
    bits: numpy.ndarray = strip_check_unpack_symbols(symbols[:symbol_count])
    if numpy.any(bits[bit_count:]):
        message: str = "The symbol padding is not zero!"
        raise ValueError(message)

    return numpy.packbits(bits[:bit_count], bitorder=BIT_ORDER).tobytes()


def strip_check_page_crc(raw: bytes) -> int:
    zeroed: bytes = raw[:PAGE_CRC_OFFSET] + bytes(PAGE_CRC_BYTES) + raw[PAGE_HEADER.size :]
    return zlib.crc32(zeroed)


def strip_check_page_symbols(screen: numpy.ndarray, slot: int, rows: int) -> numpy.ndarray:
    pixels: numpy.ndarray = (
        screen[slot * rows : (slot + 1) * rows].reshape(-1, CHANNELS)[:PAGE_PIXELS].astype(numpy.uint32)
    )
    bits: numpy.ndarray = pixels[:, 0] | pixels[:, 1] << BITS_PER_BYTE | pixels[:, 2] << 2 * BITS_PER_BYTE
    return numpy.stack([bits >> shift & SYMBOL_MASK for shift in SYMBOL_SHIFTS], axis=1).astype(numpy.uint8).ravel()


def strip_fit_check_main() -> int:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Require the pack to preserve the scene when the transport strip cannot fit, and to cover a fitting "
            "strip with the scene row below it, in the first screen's pass only. Exit 1 if any check fails; "
            "2 on invalid options."
        ),
    )
    parser.add_argument(BACKEND_OPTION, choices=(EGL_BACKEND, GLX_BACKEND), default=None)
    parser.add_argument(SPIRV_OPTION, metavar=SPIRV_USAGE_NAME, help=SPIRV_HELP)
    arguments: argparse.Namespace = parser.parse_args()

    context: moderngl.Context = shader_check_create_context(arguments.backend)
    print(context.info[GL_RENDERER_KEY])
    failures: list[str] = []
    for screen in STRIP_FIT_CHECK_UNFIT_SCREENS:
        assert strip_fit_check_strip_rows(screen[0]) >= screen[1], f"Screen {screen[0]}x{screen[1]} must be too small for the strip!"
        scene: numpy.ndarray | Any
        after: numpy.ndarray
        decoded: bool
        scene, after, decoded = strip_fit_check_frame(context, screen, arguments.spirv)
        changed: int = int(numpy.count_nonzero(numpy.any(after != scene, axis=2)))
        if changed:
            failures.append(f"{screen[0]}x{screen[1]}, where the strip does not fit: {changed} pixels of the scene changed")
        if decoded:
            failures.append(f"{screen[0]}x{screen[1]}, where the strip does not fit: a frame was decoded")
    fit_screen: tuple[int, int] = STRIP_FIT_CHECK_FIT_SCREEN
    rows: int = strip_fit_check_strip_rows(fit_screen[0])
    _: bool
    scene, after, _ = strip_fit_check_frame(context, fit_screen, arguments.spirv)
    below: int = fit_screen[1] - 1 - rows
    if not numpy.array_equal(after[: below + 1], scene[: below + 1]):
        failures.append(f"{fit_screen[0]}x{fit_screen[1]}: the scene below the strip changed")
    if not numpy.array_equal(
        after[below + 1 :], numpy.broadcast_to(scene[below], (rows,) + scene[below].shape)
    ):
        failures.append(f"{fit_screen[0]}x{fit_screen[1]}: the strip is not covered with the scene row below it")
    # Later screens' passes read what earlier screens drew, so covering the strip again smears their pictures.
    scene, after, _ = strip_fit_check_frame(context, fit_screen, arguments.spirv, screen_index=1)
    changed = int(numpy.count_nonzero(numpy.any(after != scene, axis=2)))
    if changed:
        failures.append(
            f"{fit_screen[0]}x{fit_screen[1]}, second screen: the screen pass changed {changed} pixels the first screen's pass drew"
        )
    print(json.dumps({"checks": STRIP_FIT_CHECK_TOTAL_CHECKS, "failures": failures}))

    return FAILURE_EXIT_CODE if failures else SUCCESS_EXIT_CODE


def strip_fit_check_strip_rows(width: int) -> int:
    return STRIP_FIT_CHECK_SLOTS * page_rows(width) + 1


# one random scene for every size, so strip coverage compares exactly
def strip_fit_check_frame(
    context: "moderngl.Context",
    screen: tuple[int, int],
    classpath: str | None = None,
    screen_index: int = 0
) -> tuple[numpy.ndarray | Any, numpy.ndarray, bool]:
    global shader_check_screen, shader_check_screen_index, shader_check_first_slot
    shader_check_screen = screen
    shader_check_screen_index = screen_index
    shader_check_first_slot = SHADER_CHECK_IDLE_SLOTS if screen_index else 0
    chain: ShaderChain = ShaderChain(context, STRIP_FIT_CHECK_VIDEO[0], STRIP_FIT_CHECK_VIDEO[1], STRIP_FIT_CHECK_SLOTS)
    if classpath:
        chain.compiled = shader_check_compile_via_spirv(chain.includes, classpath)
    scene: numpy.ndarray | Any = numpy.random.default_rng(STRIP_FIT_CHECK_SEED).integers(
        0, BYTE_VALUES, (screen[1], screen[0], RGBA_CHANNELS), dtype=numpy.uint8
    )
    scene[..., ALPHA_CHANNEL] = MAXIMUM_CHANNEL
    chain.main.write(scene.tobytes())
    decoded: bool
    _: numpy.ndarray
    decoded, _ = chain.render_frame()
    after: numpy.ndarray = numpy.frombuffer(chain.main.read(), numpy.uint8).reshape(screen[1], screen[0], RGBA_CHANNELS)
    return (scene, after, decoded)


def latency_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Match server JFR events to timestamped counter-video captures on the same clock. --stream N uses "
            "send events and frame ids modulo the archived stream length instead of encoder events. Exit 1 on "
            "input/analysis failure; 2 on invalid options."
        ),
    )
    parser.add_argument("recording")
    parser.add_argument("capture")
    parser.add_argument(JSON_OPTION, type=Path)
    parser.add_argument("--jfr", default=JFR_COMMAND)
    parser.add_argument(
        "--stream", type=int, default=0, help="the frames of a pre-encoded stream played by /mcav mcv3 stream"
    )
    arguments: argparse.Namespace = parser.parse_args()
    if arguments.stream < 0:
        message: str = f"Stream length {arguments.stream} must not be negative!"
        parser.error(message)

    frames: list[Any]
    if arguments.stream:
        frames = latency_sends(arguments.recording, arguments.jfr, arguments.stream)
    else:
        frames = latency_events(arguments.recording, arguments.jfr)

    shots: list[tuple[float, Any]] = latency_captures(arguments.capture)
    numbered: list[Any] = [event for event in frames if event["number"] is not None and math.isfinite(event["arrived"])]
    by_number: dict[Any, Any] = {}
    for event in numbered:
        by_number.setdefault(event["number"], []).append(event)
    first_seen: dict[tuple[int, float | int], float]
    ambiguous: set[tuple[int, float | int]]
    first_seen, ambiguous = latency_first_seen(shots, by_number)
    latencies: list[float | int] = [timestamp - arrival for (number, arrival), timestamp in first_seen.items()]
    arrived: dict[Any, Any] = {event["number"]: event for event in numbered}
    server: list[Any] = [event["sent"] - event["arrived"] for event in frames]
    duration: float = math.nan
    if len(shots) > 1:
        duration = (shots[-1][0] - shots[0][0]) / MILLISECONDS_PER_SECOND

    source: int = 0
    if arrived:
        source = max(arrived) - min(arrived) + 1

    displayed_rate: float = math.nan
    if duration > 0:
        displayed_rate = len(first_seen) / duration

    report: dict[str, Any] = dict(
        source_frames=source,
        encoded=len(frames),
        keyframes=sum(1 for event in frames if event["keyframe"]),
        sent_to_viewers=sum(event["sent_to"] for event in frames),
        held_back_for_backlog=sum(event["behind"] for event in frames),
        held_back_for_reference=sum(event["waiting"] for event in frames),
        not_sent_too_large=sum(1 for event in frames if event["colors"] < 0),
        backlog_maximum=max((event["backlog"] for event in frames), default=0),
        backlog_p95=latency_percentile([event["backlog"] for event in frames], TAIL_PERCENTILE),
        captured=len(shots),
        capture_seconds=duration,
        displayed=len(first_seen),
        ambiguous_displayed=len(ambiguous),
        displayed_frames_per_second=displayed_rate,
        server_milliseconds_mean=float(numpy.mean(server)) if server else math.nan,
        server_milliseconds_p95=latency_percentile(server, TAIL_PERCENTILE),
        glass_to_glass_milliseconds_mean=float(numpy.mean(latencies)) if latencies else math.nan,
        glass_to_glass_milliseconds_p50=latency_percentile(latencies, MEDIAN_PERCENTILE),
        glass_to_glass_milliseconds_p95=latency_percentile(latencies, TAIL_PERCENTILE),
        glass_to_glass_milliseconds_maximum=max(latencies, default=math.nan),
    )
    for key, value in report.items():
        shown: float | int = round(value, LATENCY_PRINTED_DIGITS) if isinstance(value, float) else value
        print(f"{key:<26} {shown}")
    if arguments.json:
        arguments.json.write_text(json.dumps(report, indent=REPORT_INDENT))


def latency_sends(path: Any, jfr: Any, span: Any) -> list[Any]:
    output: str = subprocess.run(
        [jfr, JFR_PRINT_COMMAND, JFR_JSON_FLAG, JFR_EVENTS_FLAG, SEND_EVENT, str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    found: list[dict[str, Any]] = []
    for event in json.loads(output)[JFR_RECORDING_KEY][JFR_EVENTS_KEY]:
        values: Any = event[JFR_VALUES_KEY]
        sent: float = latency_milliseconds(values[SENT_FIELD]) if values[COLORS_FIELD] >= 0 else math.nan
        found.append(
            dict(
                frame=values[FRAME_ID_FIELD],
                keyframe=values[KEYFRAME_FIELD],
                bytes=values[BYTES_FIELD],
                colors=values[COLORS_FIELD],
                arrived=sent,
                sent=sent,
                sent_to=values[SENT_TO_FIELD],
                behind=values[BEHIND_FIELD],
                waiting=values[WAITING_FIELD],
                backlog=values[BACKLOG_FIELD],
                number=values[FRAME_ID_FIELD] % span,
            )
        )

    return sorted(found, key=lambda event: event["frame"])


def latency_milliseconds(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)

    return datetime.fromisoformat(value).timestamp() * MILLISECONDS_PER_SECOND


def latency_events(path: Any, jfr: Any) -> list[Any]:
    output: str = subprocess.run(
        [jfr, JFR_PRINT_COMMAND, JFR_JSON_FLAG, JFR_EVENTS_FLAG, FRAME_EVENT, str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    found: list[dict[str, Any]] = []
    for event in json.loads(output)[JFR_RECORDING_KEY][JFR_EVENTS_KEY]:
        values: Any = event[JFR_VALUES_KEY]
        fingerprint: Any | str = values.get(FINGERPRINT_FIELD) or ""
        luma: list[int] = list(bytes.fromhex(fingerprint))
        found.append(
            dict(
                frame=values[FRAME_ID_FIELD],
                keyframe=values[KEYFRAME_FIELD],
                bytes=values[BYTES_FIELD],
                colors=values[COLORS_FIELD],
                arrived=latency_milliseconds(values[ARRIVED_FIELD]),
                sent=latency_milliseconds(values[SENT_FIELD]),
                sent_to=values[SENT_TO_FIELD],
                behind=values[BEHIND_FIELD],
                waiting=values[WAITING_FIELD],
                backlog=values[BACKLOG_FIELD],
                number=counter_video_read(luma),
            )
        )

    return sorted(found, key=lambda event: event["frame"])


def counter_video_read(luma: list[int] | Any) -> Any | int | None:
    bits: list[int] = [1 if value >= COUNTER_VIDEO_THRESHOLD else 0 for value in luma]
    if (
        len(bits) < COUNTER_VIDEO_BITS + len(COUNTER_VIDEO_SYNCHRONIZATION_BITS)
        or tuple(bits[COUNTER_VIDEO_BITS : COUNTER_VIDEO_BITS + len(COUNTER_VIDEO_SYNCHRONIZATION_BITS)])
        != COUNTER_VIDEO_SYNCHRONIZATION_BITS
    ):
        return None

    return sum(bit << position for position, bit in enumerate(bits[:COUNTER_VIDEO_BITS]))


# one frame at a time: a 10-minute capture is 2.6 GB of pixels
def latency_captures(path: Any) -> list[tuple[float, Any]]:
    probe: str = subprocess.run(
        [
            FFPROBE_COMMAND,
            VERBOSITY_FLAG,
            ERROR_LOG_LEVEL,
            SELECT_STREAMS_FLAG,
            FIRST_VIDEO_STREAM,
            SHOW_ENTRIES_FLAG,
            LATENCY_PROBE_ENTRIES,
            OUTPUT_FORMAT_FLAG,
            JSON_FORMAT,
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    metadata: Any = json.loads(probe)
    stream: Any = metadata[FFPROBE_STREAMS_KEY][0]
    width: int = stream["width"]
    height: int = stream["height"]
    times: list[float] = [float(frame["pts_time"]) * MILLISECONDS_PER_SECOND for frame in metadata["frames"]]
    row: Any = min(LATENCY_SAMPLE_OFFSET, height - 1)
    columns: list[int] = [
        LATENCY_SAMPLE_OFFSET + COUNTER_VIDEO_BLOCK * block
        for block in range(LATENCY_SAMPLES)
        if LATENCY_SAMPLE_OFFSET + COUNTER_VIDEO_BLOCK * block < width
    ]
    size: Any = width * height * CHANNELS
    result: list[tuple[float, Any | int | None]] = []
    with subprocess.Popen(
        [
            FFMPEG_COMMAND,
            NO_STANDARD_INPUT_FLAG,
            VERBOSITY_FLAG,
            ERROR_LOG_LEVEL,
            INPUT_FLAG,
            str(path),
            FORMAT_FLAG,
            RAW_VIDEO_FORMAT,
            PIXEL_FORMAT_FLAG,
            RGB_PIXEL_FORMAT,
            STANDARD_STREAM,
        ],
        stdout=subprocess.PIPE,
    ) as decoder:
        # Drain every frame so ffmpeg cannot block on a full pipe when timestamps run out.
        frames: enumerate[bytes | Any] = enumerate(iter(lambda: decoder.stdout.read(size), b""))
        complete: Generator[tuple[int, bytes | Any], None, None] = (
            (index, raw) for index, raw in frames if index < len(times) and len(raw) >= size
        )
        for index, raw in complete:
            pixels: numpy.ndarray = numpy.frombuffer(raw, numpy.uint8).reshape(height, width, CHANNELS)[row, columns].astype(int)
            luma: Any = ((pixels[:, 0] + LATENCY_LUMA_GREEN_WEIGHT * pixels[:, 1] + pixels[:, 2]) // LATENCY_LUMA_WEIGHT_TOTAL).tolist()
            result.append((times[index], counter_video_read(luma)))

    if decoder.returncode != 0:
        raise subprocess.CalledProcessError(decoder.returncode, decoder.args)

    return result


def latency_first_seen(
    shots: list[tuple[float, Any]],
    by_number: dict[int, list[dict[str, bool | float | int] | dict[str, bool | int]]] | dict[int, list[dict[str, bool | int]]],
) -> tuple[dict[tuple[int, float | int], float], set[tuple[int, float | int]]]:
    first_seen: dict[tuple[int, float | int], float] = {}
    ambiguous: set[tuple[int, float | int]] = set()
    for timestamp, number in latency_number_changes(shots):
        candidates: list[dict[str, bool | float | int] | dict[str, bool | int]] = [
            event
            for event in by_number.get(number, [])
            if event["sent_to"] > 0
            and math.isfinite(event["sent"])
            and (event["arrived"] <= event["sent"] <= timestamp)
        ]
        if not candidates:
            continue
        latest: dict[str, bool | float | int] | dict[str, bool | int] = max(candidates, key=lambda event: event["sent"])
        occurrence: tuple[int, float | int] = (number, latest["arrived"])
        first_seen[occurrence] = timestamp
        if len(candidates) > 1:
            ambiguous.add(occurrence)

    return first_seen, ambiguous


def latency_number_changes(shots: list[tuple[float, Any]]) -> Iterator[tuple[float, Any]]:
    previous: int | None = None
    for timestamp, number in shots:
        if number is not None and number != previous:
            yield timestamp, number
        previous = number if number is not None else previous


def latency_percentile(values: list[float | int] | list[int], percent: int) -> float:
    if not values:
        return math.nan

    return float(numpy.percentile(values, percent))


def charts_main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser(
        description=(
            "Render the codec and ablation charts from committed measurements; --tables also prints the article "
            "tables. Exact pixels require the documented matplotlib/font versions. Exit 1 on data/render failure; "
            "2 on invalid options."
        ),
    )
    parser.add_argument("--tables", action="store_true", help="print the tables of mcav-docs/mcv3.md")
    arguments: argparse.Namespace = parser.parse_args()
    charts_prepare()
    data: Any = json.loads((CHARTS_DATA / CODEC_CURVES_DATA_NAME).read_text())
    charts_draw_codecs(data)
    ablation_file: Path = CHARTS_DATA / ABLATION_DATA_NAME
    ablation: Any = {}
    if ablation_file.exists():
        ablation = json.loads(ablation_file.read_text())

    rows: list[dict[str, Any]] = charts_ablation_rates(ablation)
    if rows:
        charts_draw_features(rows)
    if arguments.tables:
        charts_print_tables(data, rows, ablation.get("removed", []))


def charts_prepare() -> None:
    logging.getLogger(FONT_MANAGER_LOGGER).setLevel(logging.ERROR)
    charts_style()
    IMAGES.mkdir(parents=True, exist_ok=True)


def charts_style() -> None:
    pyplot: ModuleType = figure_pyplot()
    pyplot.rcParams.update(
        {
            "font.family": CHARTS_FONT,
            "font.size": CHARTS_FONT_SIZE,
            "axes.edgecolor": CHARTS_SECONDARY,
            "axes.labelcolor": CHARTS_INK,
            "xtick.color": CHARTS_SECONDARY,
            "ytick.color": CHARTS_SECONDARY,
            "text.color": CHARTS_INK,
            "axes.facecolor": CHARTS_SURFACE,
            "figure.facecolor": CHARTS_SURFACE,
        }
    )


def figure_pyplot() -> ModuleType:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as pyplot

    return pyplot


def charts_draw_codecs(data: Any) -> None:
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

    pyplot: ModuleType = figure_pyplot()
    figure: Any
    axes: Any
    figure, axes = pyplot.subplots(len(CHARTS_SOURCES), 1, figsize=CHARTS_CODECS_FIGURE_SIZE, sharex=True)
    for axis, (source, title) in zip(axes, CHARTS_SOURCES):
        for codec, name, color, marker in CHARTS_CODECS:
            rates: tuple[float, ...]
            scores: tuple[float, ...]
            rates, scores = zip(*charts_curve(data, source, codec))
            axis.plot(
                rates,
                scores,
                color=color,
                marker=marker,
                markersize=CHARTS_MARKER_SIZE,
                linewidth=CHARTS_CURVE_LINE_WIDTH,
                label=name,
                markeredgecolor=CHARTS_SURFACE,
                markeredgewidth=CHARTS_MARKER_EDGE_WIDTH,
                zorder=CHARTS_FRONT_LAYER if codec == MCV3_CODEC else CHARTS_BACK_LAYER,
            )
            offset: tuple[int, int]
            align: str
            offset, align = CHARTS_LABEL_PLACEMENTS.get(codec, CHARTS_DEFAULT_LABEL_PLACEMENT)
            axis.annotate(
                name,
                (rates[0], scores[0]),
                textcoords="offset points",
                xytext=offset,
                fontsize=CHARTS_SMALL_FONT_SIZE,
                color=CHARTS_SECONDARY,
                ha=align,
                va="center",
            )
        axis.set_xscale("log")
        axis.xaxis.set_major_locator(FixedLocator(CHARTS_TICKS))
        axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        axis.xaxis.set_minor_locator(NullLocator())
        axis.set_title(title, fontsize=CHARTS_TITLE_FONT_SIZE, color=CHARTS_INK, loc="left")
        axis.set_xlabel("Rate on the wire, Mbit/s (log scale)", color=CHARTS_SECONDARY)
        axis.grid(visible=True, color=CHARTS_GRID, linewidth=CHARTS_GRID_LINE_WIDTH, zorder=CHARTS_GRID_LAYER)
        axis.set_ylim(CHARTS_LOWEST_SCORE, CHARTS_HIGHEST_SCORE)
        axis.margins(x=CHARTS_RATE_MARGIN)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
    for axis in axes:
        axis.set_ylabel("VMAF (mean)", color=CHARTS_SECONDARY)
        axis.xaxis.set_tick_params(labelbottom=True)
    handles: list[Any]
    labels: list[str]
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False, fontsize=CHARTS_LEGEND_FONT_SIZE)
    figure.tight_layout(rect=(0, CHARTS_LEGEND_HEIGHT, 1, 1))
    figure.savefig(IMAGES / CODECS_FIGURE_NAME, dpi=CHARTS_DOTS_PER_INCH, facecolor=CHARTS_SURFACE)
    pyplot.close(figure)


def charts_curve(data: Any, source: str, codec: str) -> list[tuple[float, float]]:
    if codec == MCV3_CODEC:
        points: list[tuple[Any, Any]] = [
            (point[ZLIB_RATE_KEY], point[VMAF_MEAN_KEY]) for point in data[MCV3_CODEC] if point[SOURCE_KEY] == source
        ]
    else:
        points = [
            (point[CONTAINER_RATE_KEY], point[VMAF_MEAN_KEY])
            for point in data[CODECS_KEY]
            if point[SOURCE_KEY] == source and point[CODEC_KEY] == codec
        ]

    return sorted(points)


def charts_ablation_rates(ablation: Any | dict[Any, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for feature in ablation.get("features", []):
        row: dict[str, Any] = {FEATURE_ID_KEY: feature[FEATURE_ID_KEY], FEATURE_NAME_KEY: feature[FEATURE_NAME_KEY]}
        for source, _ in CHARTS_SOURCES:
            baseline: list[tuple[Any, Any]] = [(point[ZLIB_RATE_KEY], point[VMAF_MEAN_KEY]) for point in ablation["baseline"][source]]
            test_points: list[tuple[Any, Any]] = [(point[ZLIB_RATE_KEY], point[VMAF_MEAN_KEY]) for point in feature["points"][source]]
            row[source] = bd_rate(baseline, test_points)
        results.append(row)

    return results


def charts_draw_features(rows: list[dict[str, Any]]) -> None:
    pyplot: ModuleType = figure_pyplot()
    rows = sorted(rows, key=charts_combined_rate)
    values: list[float] = [row[source][0] for row in rows for source, _ in CHARTS_SOURCES]
    ordered: list[float] = sorted(values, reverse=True)
    limit: float | None = charts_clipped_limit(ordered)
    height: float = CHARTS_BAR_HEIGHT
    figure: Any
    axis: Any
    figure, axis = pyplot.subplots(figsize=(CHARTS_FEATURES_WIDTH, CHARTS_FEATURES_ROW_HEIGHT * len(rows) + CHARTS_FEATURES_BASE_HEIGHT))
    for index, (source, title) in enumerate(CHARTS_SOURCES):
        positions: list[float] = [row_index + (0.5 - index) * (height + CHARTS_BAR_GAP) for row_index in range(len(rows))]
        shown: list[float] = [min(row[source][0], limit) if limit else row[source][0] for row in rows]
        axis.barh(positions, shown, height=height, color=CHARTS_SOURCE_COLORS[source], label=title, zorder=CHARTS_FRONT_LAYER)
        clipped: list[tuple[float, dict[str, Any], float]] = [
            (position, row, value) for position, row, value in zip(positions, rows, shown) if limit and row[source][0] > limit
        ]
        for position, row, value in clipped:
            axis.annotate(
                f"{row[source][0]:+.0f}% →",
                (value, position),
                textcoords="offset points",
                xytext=CHARTS_BAR_LABEL_OFFSET,
                ha="right",
                va="center",
                fontsize=CHARTS_BAR_LABEL_FONT_SIZE,
                color=CHARTS_SURFACE,
                zorder=CHARTS_LABEL_LAYER,
            )
    axis.set_yticks(range(len(rows)))
    axis.set_yticklabels([row[FEATURE_NAME_KEY] for row in rows], color=CHARTS_INK)
    axis.axvline(0, color=CHARTS_SECONDARY, linewidth=CHARTS_AXIS_LINE_WIDTH, zorder=CHARTS_BACK_LAYER)
    axis.set_xlabel("Extra rate on the wire with the feature turned off (BD-rate, %)", color=CHARTS_SECONDARY)
    axis.grid(visible=True, axis="x", color=CHARTS_GRID, linewidth=CHARTS_GRID_LINE_WIDTH, zorder=CHARTS_GRID_LAYER)
    if limit:
        axis.set_xlim(right=limit * CHARTS_CLIPPED_MARGIN)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.legend(loc="lower right", frameon=False, fontsize=CHARTS_LEGEND_FONT_SIZE)
    figure.tight_layout()
    figure.savefig(IMAGES / FEATURES_FIGURE_NAME, dpi=CHARTS_DOTS_PER_INCH, facecolor=CHARTS_SURFACE)
    pyplot.close(figure)


def charts_combined_rate(row: dict[str, Any]) -> float:
    return row[GAMEPLAY_SOURCE][0] + row[PROXY_SOURCE][0]


def charts_clipped_limit(ordered: list[float]) -> float | None:
    has_outlier: bool = len(ordered) > 1 and ordered[0] > CHARTS_OUTLIER_RATIO * ordered[1]
    if not has_outlier:
        return None

    return max(ordered[1] * CHARTS_CLIPPED_HEADROOM, CHARTS_MINIMUM_CLIPPED_LIMIT)


def charts_print_tables(data: Any, rows: list[dict[str, Any]], removed: Any) -> None:
    charts_print_rate_table(data)
    charts_print_codec_comparison(data)
    if rows:
        charts_print_feature_table(rows)
    if removed:
        charts_print_removed_table(removed)


def charts_print_rate_table(data: Any) -> None:
    print(f"Rate on the wire (Mbit/s) for the same VMAF mean, log-linear between measured points:{LINE_SEPARATOR}")
    names: str = MARKDOWN_CELL_SEPARATOR.join(name for _, name, _, _ in CHARTS_CODECS)
    print(f"| VMAF mean | {names}{MARKDOWN_ROW_END}")
    rule: str = MARKDOWN_RIGHT_ALIGNED_RULE * len(CHARTS_CODECS)
    print(f"{MARKDOWN_RIGHT_ALIGNED_HEADER_RULE}{rule}")
    for source, title in CHARTS_SOURCES:
        row_end: str = MARKDOWN_ROW_END * len(CHARTS_CODECS)
        print(f"| **{title}** |{row_end}")
        for level in CHARTS_LEVELS:
            cells: list[str] = [charts_rate_cell(data, source, codec, level) for codec, _, _, _ in CHARTS_CODECS]
            cells_text: str = MARKDOWN_CELL_SEPARATOR.join(cells)
            print(f"| {level} | {cells_text}{MARKDOWN_ROW_END}")


def charts_print_codec_comparison(data: Any) -> None:
    print(
        f"{LINE_SEPARATOR}BD-rate of MCV3 against each codec (positive: MCV3 needs more), over the VMAF range both cover:{LINE_SEPARATOR}"
    )
    for source, title in CHARTS_SOURCES:
        mcv3: list[tuple[float, float]] = charts_curve(data, source, MCV3_CODEC)
        cells: list[str] = []
        for codec, name, _, _ in CHARTS_CODECS[1:]:
            percent: float
            low: numpy.float64
            high: numpy.float64
            percent, low, high = bd_rate(charts_curve(data, source, codec), mcv3)
            cells.append(f"{name} {percent:+.1f}% (VMAF {low:.1f}-{high:.1f})")
        cells_text: str = CLAUSE_SEPARATOR.join(cells)
        print(f"- {title}: {cells_text}")


def charts_print_feature_table(rows: list[dict[str, Any]]) -> None:
    print(f"{LINE_SEPARATOR}Extra rate on the wire without each feature (BD-rate against the full encoder):{LINE_SEPARATOR}")
    names: str = MARKDOWN_CELL_SEPARATOR.join(title for _, title in CHARTS_SOURCES)
    print(f"| Feature turned off | {names}{MARKDOWN_ROW_END}")
    rule: str = MARKDOWN_RIGHT_ALIGNED_RULE * len(CHARTS_SOURCES)
    print(f"{MARKDOWN_HEADER_RULE}{rule}")
    for row in sorted(rows, key=charts_combined_rate, reverse=True):
        cells: list[str] = [
            f"{charts_signed(row[source][0])} ({row[source][1]:.0f}-{row[source][2]:.0f})"
            for source, _ in CHARTS_SOURCES
        ]
        cells_text: str = MARKDOWN_CELL_SEPARATOR.join(cells)
        print(f"| {row[FEATURE_NAME_KEY]} | {cells_text}{MARKDOWN_ROW_END}")


def charts_print_removed_table(removed: Any) -> None:
    print(f"{LINE_SEPARATOR}What each feature MCV3 no longer has was worth (BD-rate when it was measured):{LINE_SEPARATOR}")
    names: str = MARKDOWN_CELL_SEPARATOR.join(title for _, title in CHARTS_SOURCES)
    print(f"| Feature | {names} | Mean |")
    rule: str = MARKDOWN_RIGHT_ALIGNED_RULE * (len(CHARTS_SOURCES) + 1)
    print(f"{MARKDOWN_HEADER_RULE}{rule}")
    for row in sorted(removed, key=lambda row: -row[BD_RATE_KEY][BD_RATE_MEAN_KEY]):
        cells: list[str] = [charts_signed(row[BD_RATE_KEY][source]) for source, _ in CHARTS_SOURCES]
        mean: str = charts_signed(row[BD_RATE_KEY][BD_RATE_MEAN_KEY])
        cells_text: str = MARKDOWN_CELL_SEPARATOR.join(cells)
        print(f"| {row[FEATURE_NAME_KEY]} | {cells_text} | {mean} |")


def charts_rate_cell(data: Any, source: str, codec: str, level: int) -> str:
    rate: float | None = charts_rate_at(charts_curve(data, source, codec), level)
    return "-" if rate is None else f"{rate:.2f}"


def charts_rate_at(points: list[tuple[float, float]], level: int) -> float | None:
    by_quality: list[tuple[float, float]] = sorted(points, key=lambda point: point[1])
    for (low_rate, low), (high_rate, high) in zip(by_quality, by_quality[1:]):
        if low <= level <= high and high > low:
            share: float = (level - low) / (high - low)
            return math.exp(math.log(low_rate) + share * (math.log(high_rate) - math.log(low_rate)))

    return None


def charts_signed(value: Any) -> str:
    text: str = f"{value:+.1f}%"
    return "0.0%" if text in ("+0.0%", "-0.0%") else text


if __name__ == "__main__":
    sys.exit(main())
