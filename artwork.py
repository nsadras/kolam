import hashlib
import io
import json
import logging
import math
import os
import subprocess
import tempfile
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageOps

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


def draw_palette(canvas: Image.Image, palette: list[str]) -> None:
    # Draw at 4x resolution for smooth edges on small, dark swatches.
    footer_height = 72
    scale = 4
    footer = Image.new("RGB", (SIZE * scale, footer_height * scale), PAPER)
    draw = ImageDraw.Draw(footer)
    colors = list(dict.fromkeys(palette))
    pitch = min(52, 800 / len(colors))
    radius = pitch * 0.33
    first_center = (SIZE - (len(colors) - 1) * pitch) / 2
    for index, color in enumerate(colors):
        x = first_center + index * pitch
        y = footer_height / 2
        bounds = (x - radius, y - radius, x + radius, y + radius)
        draw.ellipse(tuple(round(v * scale) for v in bounds), fill=color)
    footer = footer.resize((SIZE, footer_height), Image.Resampling.LANCZOS)
    canvas.paste(footer, (0, SIZE - footer_height))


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
    generated = f"{digest}-generated-circles.jpg"
    fallback = f"{digest}-collage-circles.jpg"
    if (endpoint or local) and (directory / generated).is_file():
        return generated, "generated", palette
    image = None
    if endpoint or local:
        try:
            if endpoint:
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
        canvas = collage(photos, palette, style)
        filename, medium = fallback, "collage"
    else:
        canvas = Image.new("RGB", (SIZE, SIZE), PAPER)
        art = ImageOps.contain(image, (SIZE, SIZE - 75))
        canvas.paste(art, ((SIZE - art.width) // 2, (SIZE - 75 - art.height) // 2))
        filename, medium = generated, "generated"
    draw_palette(canvas, palette)
    temp = directory / "render.tmp"
    canvas.save(temp, format="JPEG", quality=92)
    temp.replace(directory / filename)
    return filename, medium, palette
