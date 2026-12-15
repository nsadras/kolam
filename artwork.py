import hashlib
import io
import json
import logging
import math
import os
import random
import subprocess
import tempfile
from pathlib import Path

import httpx
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageOps

import comfy
from wardrobe import Garment

logger = logging.getLogger(__name__)

STYLES = (
    "a loose gouache fashion study, broad brushstrokes on textured ivory paper",
    "a vintage fashion lithograph, fine ink contours and muted blocks of color",
    "an editorial cut-paper illustration, layered shapes and a quiet asymmetric layout",
)
PAPER = "#f2eee5"
SIZE = 1080
ART_HEIGHT = SIZE - 126


def read_photo(content: bytes) -> Image.Image:
    with Image.open(io.BytesIO(content)) as image:
        image = ImageOps.exif_transpose(image).convert("RGBA")
        paper = Image.new("RGB", image.size, "white")
        paper.paste(image, mask=image.getchannel("A"))
        return paper


def garment_color(photo: Image.Image) -> str:
    # Sample the interior to limit the contribution of studio backdrops.
    center = ImageOps.fit(photo, (80, 80)).crop((18, 14, 62, 66))
    bins = center.quantize(colors=6).convert("RGB").getcolors()
    ranked = sorted(bins, reverse=True)
    color = next((rgb for _, rgb in ranked if min(rgb) < 225), ranked[0][1])
    return "#{:02x}{:02x}{:02x}".format(*color)


def collage(photos: list[Image.Image], palette: list[str], style: int) -> Image.Image:
    canvas = Image.new("RGB", (SIZE, SIZE), PAPER)
    draw = ImageDraw.Draw(canvas)
    # A tinted paper disc ties the individual photographic plates together.
    pigment = Image.new("RGB", (1, 1), palette[style % len(palette)])
    tint = Image.blend(Image.new("RGB", (1, 1), PAPER), pigment, 0.22).getpixel((0, 0))
    draw.ellipse((75, 75, 1005, 1005), fill=tint)
    columns = math.ceil(math.sqrt(len(photos)))
    rows = math.ceil(len(photos) / columns)
    width, height = 896 / columns, 820 / rows
    for index, photo in enumerate(photos):
        row, column = divmod(index, columns)
        count = min(columns, len(photos) - row * columns)
        x = SIZE / 2 + (column + 0.5 - count / 2) * width
        y = 95 + (row + 0.5) * height
        plate = ImageOps.contain(photo, (int(width * 0.88), int(height * 0.9)))
        mounted = ImageOps.expand(plate, border=9, fill="#fffdf7").convert("RGBA")
        angle = (-4, 3, -2)[(index + style) % 3]
        mounted = mounted.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        canvas.paste(
            mounted,
            (round(x - mounted.width / 2), round(y - mounted.height / 2)),
            mounted,
        )
    return canvas


def generate_local(prompt: str, runtime: Path) -> Image.Image:
    binary_dir = runtime / "sd-9e2415c"
    with tempfile.TemporaryDirectory() as work:
        output = Path(work) / "art.png"
        subprocess.run(
            [
                str(binary_dir / "sd-cli"),
                "-m",
                str(runtime / "models/sd_turbo_q4_0.gguf"),
                "-p",
                prompt,
                "--sampling-method",
                "euler_a",
                "--prediction",
                "eps",
                "--scheduler",
                "sgm_uniform",
                "--steps",
                "4",
                "--cfg-scale",
                "1",
                "-W",
                "512",
                "-H",
                "512",
                "-t",
                "6",
                "-o",
                str(output),
            ],
            cwd=work,
            env={**os.environ, "LD_LIBRARY_PATH": str(binary_dir)},
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=300,
        )
        return read_photo(output.read_bytes())


def wet_stroke(palette: list[str]) -> Image.Image:
    """Let neighboring pigments bleed together in a single, tapering wash."""
    colors = [ImageColor.getrgb(color) for color in dict.fromkeys(palette)]
    rng = random.Random("|".join(palette))
    width, height = 240, 52

    def texture(cols: int, rows: int) -> bytes:
        noise = Image.frombytes("L", (cols, rows), rng.randbytes(cols * rows))
        return noise.resize((width, height), Image.Resampling.BICUBIC).tobytes()

    pools = texture(10, 4)
    grain = texture(63, 23)
    pixels = bytearray(width * height * 4)
    for x in range(width):
        t = x / (width - 1)
        # Pressure rises quickly at the wet end and trails off as the brush lifts.
        radius = 22 * math.sin(math.pi * t) ** 0.33 * (1 - 0.42 * t)
        center = height / 2 + 3 * math.sin(1.6 * math.pi * t)
        for y in range(height):
            i = y * width + x
            pool = pools[i] / 255
            fleck = grain[i] / 255
            depth = radius - abs(y - center) + 3 * (pool - 0.5) + fleck - 0.5
            edge = max(0, min(1, depth / 2.8))
            # Cloudy boundaries let each pigment keep a small patch of its own.
            location = (t + 0.13 * (pool - 0.5)) * len(colors) - 0.5
            location = max(0, min(len(colors) - 1, location))
            index = int(location)
            blend = location - index
            blend = blend * blend * (3 - 2 * blend)
            neighboring = colors[min(index + 1, len(colors) - 1)]
            rgb = tuple(
                round(a + (b - a) * blend) for a, b in zip(colors[index], neighboring)
            )
            dilution = 1 - t**4
            density = (0.39 + 0.45 * pool + 0.13 * fleck) * dilution
            pixels[4 * i : 4 * i + 4] = bytes((*rgb, round(255 * edge * density)))
    return Image.frombytes("RGBA", (width, height), bytes(pixels))


def finish_print(
    art: Image.Image, palette: list[str], *, cached_margins: bool = False
) -> Image.Image:
    canvas = Image.new("RGB", (SIZE, SIZE), PAPER)
    art = ImageOps.contain(art, (SIZE, ART_HEIGHT), Image.Resampling.LANCZOS)
    palette_width = art.width
    left = (SIZE - art.width) // 2
    canvas.paste(art, (left, (ART_HEIGHT - art.height) // 2))
    if cached_margins:
        # Older JPEGs already contain a paper mat. Ignore JPEG rounding when finding its edge.
        difference = ImageChops.difference(art, Image.new("RGB", art.size, PAPER))
        columns = difference.resize((art.width, 1), Image.Resampling.BOX)
        bounds = columns.point(lambda v: 255 if v > 3 else 0).getbbox()
        if bounds:
            left += bounds[0]
            palette_width = bounds[2] - bounds[0]

    stroke = wet_stroke(palette)
    stroke.thumbnail((palette_width, 46), Image.Resampling.LANCZOS)
    stroke_left = left + (palette_width - stroke.width) // 2
    canvas.paste(stroke, (stroke_left, SIZE - 56 - stroke.height // 2), stroke)
    return canvas


def unframed_print(image: Image.Image) -> Image.Image:
    # Earlier compositions reserved the bottom 75 pixels for their palette.
    return image.crop((0, 0, SIZE, SIZE - 75))


def render(
    directory: Path, garments: list[Garment], style: int
) -> tuple[str, str, list[str]]:
    photos = [read_photo(g.photo) for g in garments]
    palette = [garment_color(photo) for photo in photos]
    endpoint = os.environ.get("COMFY_URL", "")
    runtime = Path(os.environ.get("RENDERER_DIR", "data")).resolve()
    local = (runtime / "sd-9e2415c/sd-cli").is_file()
    workflow = b""
    if endpoint:
        try:
            export = runtime / "comfy_workflow.json"
            workflow = (
                export if export.exists() else runtime / "workflow.json"
            ).read_bytes()
        except OSError:
            logger.warning("ComfyUI workflow is unavailable, using collage")
    prompt = (
        f"Fashion illustration, {STYLES[style]}. A full-length outfit featuring "
        + ", ".join(g.description for g in garments)
        + ". The figure stands against a plain cream studio backdrop. Generous negative space."
    )
    sources = [(g.id, hashlib.sha256(g.photo).hexdigest()) for g in garments]
    digest = hashlib.sha256(
        json.dumps(
            [
                3,
                sources,
                prompt if not workflow or b"__KOLAM_PROMPT__" in workflow else "",
                endpoint,
                hashlib.sha256(workflow).hexdigest(),
                local,
            ]
        ).encode()
    ).hexdigest()
    generated = f"{digest}-generated-centered-stroke.jpg"
    fallback = f"{digest}-collage-centered-stroke.jpg"
    if (endpoint or local) and (directory / generated).is_file():
        return generated, "generated", palette
    image = None
    cached_margins = False
    if endpoint or local:
        try:
            previous = directory / f"{digest}-generated-circles.jpg"
            framed = next(
                (
                    path
                    for style_name in ("wet-stroke", "squares", "wash", "paint")
                    if (
                        path := directory / f"{digest}-generated-{style_name}.jpg"
                    ).is_file()
                ),
                None,
            )
            if framed is not None:
                with Image.open(framed) as saved:
                    image = saved.crop((0, 0, SIZE, ART_HEIGHT))
                    cached_margins = True
            elif previous.is_file():
                with Image.open(previous) as saved:
                    image = unframed_print(saved)
                    cached_margins = True
            elif endpoint:
                image = read_photo(comfy.generate(endpoint, workflow, prompt, garments))
            else:
                image = generate_local(prompt, runtime)
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
            OSError,
            subprocess.SubprocessError,
        ) as error:
            logger.warning(
                "Image generation unavailable (%s), using collage", type(error).__name__
            )
    if image is None and (directory / fallback).is_file():
        return fallback, "collage", palette
    if image is None:
        art = unframed_print(collage(photos, palette, style))
        filename, medium = fallback, "collage"
    else:
        art = image
        filename, medium = generated, "generated"
    canvas = finish_print(art, palette, cached_margins=cached_margins)
    temp = directory / "render.tmp"
    canvas.save(temp, format="JPEG", quality=92)
    temp.replace(directory / filename)
    return filename, medium, palette
