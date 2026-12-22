"""The landscape pictures shown in the introduction film and the documentation.

    python scripts/intro_photos.py FOLDER

Every picture is computed from the numbers in :data:`SCENES`: no photo of a person or a
place is used, and the same numbers give the same pictures.
"""
from __future__ import annotations

import argparse
import datetime
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from PIL.TiffImagePlugin import IFDRational

LONG, SHORT = 2400, 1600
Colour = tuple[int, int, int]


@dataclass(frozen=True)
class Scene:
    """What one picture shows; the heights are shares of the picture, from the top."""
    name: str
    seed: int
    sky: tuple[Colour, Colour, Colour]
    land: tuple[Colour, Colour]
    """The farthest and the nearest ridge."""
    sun: tuple[float, float, float] | None = None
    """Its place and radius."""
    glow: Colour = (255, 236, 200)
    horizon: float = 0.62
    ridges: int = 4
    relief: float = 0.20
    water: bool = False
    trees: int = 0
    snow: float = 0.0
    clouds: float = 0.35
    stars: int = 0
    aurora: bool = False
    smooth: bool = False
    """Dunes and hills instead of rock."""
    upright: bool = False


SCENES: tuple[Scene, ...] = (
    Scene("Lake at dawn", 11, ((44, 70, 122), (196, 146, 158), (255, 208, 158)),
          ((132, 124, 160), (30, 38, 58)), (0.64, 0.50, 0.020), water=True, trees=70, snow=0.35),
    Scene("Snow line", 23, ((38, 92, 162), (120, 176, 220), (218, 232, 240)),
          ((150, 176, 204), (44, 62, 74)), horizon=0.74, relief=0.34, snow=0.85, trees=90,
          clouds=0.5),
    Scene("Dunes", 5, ((66, 120, 178), (168, 190, 204), (248, 222, 184)),
          ((232, 178, 122), (150, 78, 42)), (0.24, 0.30, 0.016), horizon=0.50, ridges=6,
          relief=0.10, smooth=True, clouds=0.08),
    Scene("Northern lights", 37, ((6, 12, 34), (14, 44, 66), (30, 88, 92)),
          ((26, 48, 66), (6, 10, 18)), horizon=0.70, water=True, trees=60, stars=1400,
          aurora=True, clouds=0.0, snow=0.5),
    Scene("Red evening", 41, ((52, 34, 82), (206, 82, 74), (255, 178, 92)),
          ((156, 74, 92), (26, 16, 34)), (0.38, 0.58, 0.030), (255, 214, 150), horizon=0.66,
          ridges=5, relief=0.16, clouds=0.62),
    Scene("Morning mist", 53, ((150, 178, 190), (206, 218, 214), (240, 234, 214)),
          ((186, 204, 202), (38, 66, 62)), (0.70, 0.34, 0.026), horizon=0.52, ridges=7,
          relief=0.18, trees=150, clouds=0.2),
    Scene("Tall pines", 61, ((92, 140, 172), (178, 204, 206), (240, 232, 206)),
          ((140, 170, 170), (22, 44, 40)), horizon=0.58, ridges=5, relief=0.20, trees=210,
          upright=True, clouds=0.3),
    Scene("Night on the ridge", 71, ((8, 12, 36), (22, 34, 74), (62, 70, 112)),
          ((46, 54, 88), (8, 10, 20)), (0.30, 0.22, 0.022), (210, 222, 255), horizon=0.72,
          stars=1900, clouds=0.12, relief=0.26, snow=0.3),
    Scene("Coast", 83, ((58, 128, 184), (156, 204, 222), (236, 238, 222)),
          ((120, 160, 168), (40, 62, 54)), (0.80, 0.30, 0.018), horizon=0.56, ridges=2,
          relief=0.10, water=True, clouds=0.55),
    Scene("Violet hour", 97, ((40, 36, 98), (142, 94, 168), (246, 168, 170)),
          ((128, 98, 158), (28, 22, 54)), horizon=0.64, ridges=6, relief=0.24, clouds=0.4),
    Scene("Green hills", 103, ((70, 142, 206), (164, 208, 230), (232, 240, 230)),
          ((146, 186, 160), (56, 104, 46)), horizon=0.52, ridges=6, relief=0.12, smooth=True,
          trees=26, clouds=0.6),
    Scene("Alpenglow", 113, ((66, 78, 140), (178, 140, 176), (250, 202, 184)),
          ((222, 142, 138), (46, 36, 60)), horizon=0.76, relief=0.38, snow=0.7, clouds=0.25,
          upright=True, water=True),
    Scene("Gold water", 127, ((108, 82, 74), (232, 160, 86), (255, 224, 150)),
          ((170, 112, 78), (34, 24, 24)), (0.50, 0.46, 0.034), (255, 240, 190), horizon=0.54,
          ridges=3, relief=0.12, water=True, clouds=0.5, trees=40),
    Scene("Before the storm", 139, ((44, 54, 70), (96, 110, 124), (176, 178, 168)),
          ((92, 108, 118), (24, 32, 36)), horizon=0.60, relief=0.24, clouds=0.95, trees=80),
    Scene("Blue ridges", 151, ((104, 154, 200), (178, 206, 224), (236, 236, 226)),
          ((160, 188, 210), (24, 48, 82)), horizon=0.44, ridges=9, relief=0.14, clouds=0.25),
    Scene("Rose dunes", 163, ((120, 104, 158), (224, 162, 170), (255, 214, 186)),
          ((236, 170, 156), (118, 56, 76)), (0.72, 0.40, 0.022), horizon=0.54, ridges=5,
          relief=0.09, smooth=True, clouds=0.15, upright=True),
    Scene("Winter lake", 173, ((130, 164, 196), (196, 212, 224), (240, 238, 236)),
          ((176, 192, 210), (52, 66, 84)), horizon=0.58, water=True, snow=0.95, trees=110,
          relief=0.26, clouds=0.45),
    Scene("Milky way", 181, ((6, 8, 24), (18, 22, 54), (54, 46, 80)),
          ((34, 34, 62), (6, 6, 14)), horizon=0.80, stars=3200, clouds=0.0, relief=0.16,
          trees=120, upright=True),
)


def noise(rng: np.random.Generator, size: tuple[int, int], cells: tuple[int, int],
          octaves: int = 6) -> np.ndarray:
    """Smooth random values, about 0 to 1, *size* and *cells* as ``(width, height)``."""
    weights = [0.5 ** octave for octave in range(octaves)]
    field = None
    for octave, weight in enumerate(weights):
        shape = (cells[0] * 2 ** octave + 1, cells[1] * 2 ** octave + 1)
        layer = rng.random(shape[::-1], np.float32) * (weight / sum(weights))
        # Each finer layer is added to the coarser ones, enlarged to its own grid.
        field = layer if field is None else layer + _enlarged(field, shape)
    return _enlarged(field, size)


def _enlarged(field: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    return np.asarray(Image.fromarray(field, "F").resize(size, Image.Resampling.BICUBIC))


def mix(a, b, share) -> np.ndarray:
    """*a* and *b* mixed; *share* of *b*."""
    return np.asarray(a, np.float32) * (1 - share) + np.asarray(b, np.float32) * share


class Painter:
    """One picture under way."""

    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.w, self.h = (SHORT, LONG) if scene.upright else (LONG, SHORT)
        self.rng = np.random.default_rng(scene.seed)
        self.y, self.x = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self.y /= self.h
        self.x /= self.w
        self.image = self._sky()

    def _light(self, spread: float) -> np.ndarray:
        """How near each pixel is to the sun, 1 at its centre."""
        x, y, _ = self.scene.sun or (0.5, self.scene.horizon, 0.0)
        away = ((self.x - x) * self.w / self.h) ** 2 + (self.y - y) ** 2
        return np.exp(-away / spread)

    def _sky(self) -> np.ndarray:
        scene = self.scene
        high = np.clip(self.y / scene.horizon, 0, 1)[..., None]
        top, middle, low = scene.sky
        image = np.where(high < 0.6, mix(top, middle, high / 0.6),
                         mix(middle, low, (high - 0.6) / 0.4)).astype(np.float32)
        if scene.stars:
            image += self._stars()
        if scene.aurora:
            image += self._aurora()
        if scene.clouds:
            field = noise(self.rng, (self.w, self.h), (3, 7))
            cover = np.clip((field - 0.66 + 0.30 * scene.clouds) * 5, 0, 1) * 0.85
            lit = mix(np.asarray(low) * 1.02, np.asarray(top) * 0.9 + 26,
                      np.clip((field - 0.42) * 3.0, 0, 1)[..., None])
            image = mix(image, lit, (cover * (0.35 + 0.65 * (1 - high[..., 0] ** 3)))[..., None])
        if scene.sun:
            _, _, radius = scene.sun
            halo = 0.62 * self._light(0.09) * min(1, radius * 40)
            image = mix(image, scene.glow, halo[..., None])
            disc = np.clip((self._light(radius ** 2) - 0.33) * 9, 0, 1)
            image = mix(image, np.minimum(np.asarray(scene.glow) + 24, 255), disc[..., None])
        return image

    def _stars(self) -> np.ndarray:
        layer = np.zeros((self.h, self.w), np.float32)
        n = self.scene.stars
        ys = (self.rng.random(n) ** 1.3 * self.scene.horizon * self.h).astype(int)
        xs = (self.rng.random(n) * (self.w - 3)).astype(int)
        shine = self.rng.random(n) ** 5
        for dy, dx, part in ((0, 0, 1.0), (0, 1, 0.7), (1, 0, 0.7), (1, 1, 0.5)):
            layer[ys + dy, xs + dx] = 40 + 215 * shine * part
        band = np.exp(-((self.x - 0.2 - 0.55 * self.y) / 0.13) ** 2)
        dust = noise(self.rng, (self.w, self.h), (4, 6)) ** 2
        milky = (band * dust * 150)[..., None] * np.array((0.9, 0.85, 1.1), np.float32)
        return layer[..., None] + (milky if self.scene.upright else 0)

    def _aurora(self) -> np.ndarray:
        total = np.zeros((self.h, self.w, 3), np.float32)
        for lane, tint in ((0.30, (60, 255, 170)), (0.40, (90, 220, 210)), (0.24, (150, 110, 230))):
            wave = noise(self.rng, (self.w, 1), (4, 1), 3)[0]
            foot = lane + 0.26 * (wave - 0.5)
            rise = self.y - foot[None, :]
            curtain = np.where(rise > 0, np.exp(-(rise / 0.03) ** 2), np.exp(rise / 0.13))
            rays = 0.45 + 0.8 * noise(self.rng, (self.w, 1), (60, 1), 3)[0]
            total += (curtain * rays[None, :] * 0.62)[..., None] * np.asarray(tint, np.float32)
        return total

    def ridge(self, index: int) -> None:
        """Paint one ridge over what is behind it; the last is the nearest."""
        scene = self.scene
        near = (index + 1) / scene.ridges
        octaves = 3 if scene.smooth else 7
        line = noise(self.rng, (self.w, 1), (3 + index, 1), octaves)[0]
        if not scene.smooth:        # rock comes to points, dunes and hills do not
            line = 0.30 * line + 0.92 * (1 - np.abs(2 * line - 1)) - 0.36
        base = (scene.horizon - scene.relief * (1 - near) * 0.62
                + (1 - scene.horizon) * 0.42 * near ** 2)
        edge = base - scene.relief * (line - 0.36) * (1.55 - 0.75 * near)
        below = np.clip((self.y - edge[None, :]) * self.h / 1.6, 0, 1)
        depth = np.clip((self.y - edge[None, :]) / (scene.relief * 0.9 + 0.02), 0, 1)
        # Gullies run down the slope, so the texture is taller than it is wide.
        rock = noise(self.rng, (self.w, self.h), (5, 9) if scene.smooth else (11, 5),
                     3 if scene.smooth else 6)
        slope = np.gradient(rock, axis=1) * self.w * (0.006 if scene.smooth else 0.030)
        broad = np.gradient(edge)
        broad = np.convolve(np.pad(broad, 40, mode="edge"), np.ones(81) / 81, "valid")
        side = broad[None, :] * self.w * (0.45 if scene.smooth else 0.22) * np.exp(-depth * 1.6)
        shade = np.clip(1.0 + (slope - side) * (0.45 + 0.55 * near), 0.42, 1.55)
        colour = mix(scene.land[0], scene.land[1], near ** 0.8)
        body = colour[None, None, :] * shade[..., None]
        if scene.snow and not scene.smooth and near < 0.95:
            cap = np.clip((scene.snow * 0.85 - depth * 1.7 + (rock - 0.5) * 2.4) * 4, 0, 1)
            cap *= 1 - near * 0.6
            white = mix((236, 240, 248), scene.sky[2], 0.35) * np.clip(shade, 0.62, 1.12)[..., None]
            body = mix(body, white, cap[..., None])
        haze = (0.55 * (1 - near) + 0.40 * depth * (1 - near ** 3))[..., None]
        body = mix(body, mix(scene.sky[2], scene.sky[1], 0.35), np.clip(haze, 0, 0.9))
        self.image = mix(self.image, body, below[..., None])

    def water(self) -> None:
        """Turn everything under the shore into a mirror of what is above it."""
        shore = int(self.h * (self.scene.horizon + 0.10))
        rows = np.arange(self.h - shore)
        away = rows / max(1, self.h - shore)
        ripple = noise(self.rng, (self.w, self.h - shore), (5, 60), 4) - 0.5
        up = np.clip(shore - 1 - rows[:, None] * 0.92 - ripple * (10 + 110 * away[:, None]),
                     0, shore - 1).astype(int)
        side = np.clip(np.arange(self.w)[None, :] + ripple * (6 + 34 * away[:, None]),
                       0, self.w - 1).astype(int)
        mirror = self.image[up, side]
        deep = np.asarray(self.scene.sky[0], np.float32) * 0.5
        mirror = mix(mirror * 0.90, deep, (0.10 + 0.42 * away)[:, None, None])
        mirror += (np.clip(ripple - 0.12, 0, 1) * 150 * (1 - away[:, None]))[..., None]
        bank = np.exp(-rows / 5.0)[:, None, None]
        self.image[shore:] = mix(mirror, np.asarray(self.scene.land[1]) * 0.6, bank * 0.8)

    def trees(self) -> None:
        """A line of conifers in front."""
        scene = self.scene
        layer = Image.new("L", (self.w, self.h), 0)
        draw = ImageDraw.Draw(layer)
        foot = scene.horizon + (0.105 if scene.water else 0.24)
        for _ in range(scene.trees):
            across = self.rng.random()
            # Thicker towards the sides, so the view stays open in the middle.
            if self.rng.random() > 0.18 + 1.5 * abs(across - 0.5):
                continue
            tall = self.h * (0.05 + 0.13 * self.rng.random() ** 2) * (0.7 if scene.water else 1.25)
            self._conifer(draw, across * self.w, self.h * (foot + 0.03 * self.rng.random()), tall)
        shape = np.asarray(layer.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
        dark = np.asarray(scene.land[1], np.float32) * 0.55
        self.image = mix(self.image, dark, shape[..., None])
        if not scene.water:
            uneven = 0.02 * noise(self.rng, (self.w, 1), (8, 1))[0]
            ground = np.clip((self.y - foot - 0.02 - uneven) * 26, 0, 1)
            grass = noise(self.rng, (self.w, self.h), (90, 26), 4)[..., None]
            self.image = mix(self.image, dark * (0.45 + 1.1 * grass), ground[..., None])

    def _conifer(self, draw: ImageDraw.ImageDraw, x: float, foot: float, tall: float) -> None:
        half = tall * 0.012
        draw.rectangle((x - half, foot - tall, x + half, foot + tall * 0.05), fill=255)
        tiers = 13
        for tier in range(tiers):
            down = (tier + 1) / tiers
            reach = tall * 0.21 * down * (0.75 + 0.5 * self.rng.random())
            y = foot - tall * (1 - 0.94 * down)
            draw.polygon([(x, y - tall * 0.13), (x - reach, y + tall * 0.02),
                          (x, y - tall * 0.015), (x + reach, y + tall * 0.02)], fill=255)

    def finished(self) -> Image.Image:
        """The picture with everything on it, a little grain and darker corners."""
        for index in range(self.scene.ridges):
            self.ridge(index)
        if self.scene.trees and self.scene.water:
            self.trees()
        if self.scene.water:
            self.water()
        elif self.scene.trees:
            self.trees()
        if self.scene.sun:
            self.image += (self._light(0.05) * 34)[..., None] * np.asarray(self.scene.glow) / 255
        corners = 1 - 0.26 * ((self.x - 0.5) ** 2 + (self.y - 0.5) ** 2) / 0.5
        grain = self.rng.normal(0, 2.3, (self.h, self.w, 1))
        pixels = np.clip(self.image * corners[..., None] + grain, 0, 255).astype(np.uint8)
        return Image.fromarray(pixels, "RGB")


def taken(number: int) -> datetime.datetime:
    """When picture *number* was taken: one long walk in October."""
    return datetime.datetime(2026, 10, 17, 6, 40) + datetime.timedelta(minutes=23 * number)


def exif(number: int) -> Image.Exif:
    """The camera data of picture *number*, of a made-up camera."""
    data = Image.Exif()
    stamp = taken(number).strftime("%Y:%m:%d %H:%M:%S")
    data[0x010F], data[0x0110], data[0x0132] = "Imervue", "Sample", stamp
    detail = data.get_ifd(0x8769)
    detail[0x9003], detail[0x8827] = stamp, (100, 200, 400)[number % 3]
    detail[0x829A] = IFDRational(1, (250, 125, 60)[number % 3])
    detail[0x829D], detail[0x920A] = IFDRational(8), IFDRational((24, 35, 85)[number % 3])
    return data


def make_photos(folder: Path, *, count: int | None = None) -> list[Path]:
    """Write the missing pictures to *folder* (``DSC_2101.jpg`` and so on); return all paths."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for number, scene in enumerate(SCENES[:count]):
        path = folder / f"DSC_{2101 + number}.jpg"
        if not path.is_file():
            Painter(scene).finished().save(path, quality=92, exif=exif(number))
            os.utime(path, (taken(number).timestamp(),) * 2)
        written.append(path)
    return written


def main() -> int:
    """Write the pictures into the folder named on the command line."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("folder", type=Path)
    make_photos(parser.parse_args().folder)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
