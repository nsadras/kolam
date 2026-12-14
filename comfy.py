"""Run a ComfyUI API-format workflow and retrieve the saved output image."""

import hashlib
import io
import json
import re
import time

import httpx
from PIL import Image, ImageOps

from wardrobe import Garment


def bind_references(graph: dict, garments: list[Garment], client: httpx.Client) -> None:
    """Resize the exported FLUX reference lists, preserving the first image's scale/box links."""
    (batch,) = [
        n["inputs"] for n in graph.values() if n["class_type"] == "BatchImagesNode"
    ]
    (latent,) = [
        n["inputs"] for n in graph.values() if n["class_type"] == "ReferenceMultiLatent"
    ]
    slots = sorted(
        (k for k in batch if re.fullmatch(r"images\.image\d+", k)),
        key=lambda k: int(k.split("image")[-1]),
    )
    loaders = [batch[k][0] for k in slots]
    if (
        not loaders
        or not 1 <= len(garments) <= 50
        or set(loaders)
        != {k for k, n in graph.items() if n["class_type"] == "LoadImage"}
        or len(loaders) != len(set(loaders))
        or any(latent.get(k) != batch[k] for k in slots[1:])
    ):
        raise ValueError("Unsupported FLUX reference wiring or garment count")
    for slot in slots[len(garments) :]:
        del latent[slot]
        del graph[batch.pop(slot)[0]]

    for index, garment in enumerate(garments):
        # Content-addressed uploads safely reuse the same ComfyUI input across outfits.
        with Image.open(io.BytesIO(garment.photo)) as image:
            photo = io.BytesIO()
            ImageOps.exif_transpose(image).convert("RGBA").save(photo, "PNG")
        content = photo.getvalue()
        filename = hashlib.sha256(content).hexdigest() + ".png"
        response = client.post(
            "/upload/image",
            files={"image": (filename, content, "image/png")},
            data={"type": "input", "subfolder": "kolam", "overwrite": "true"},
        )
        response.raise_for_status()
        upload = response.json()
        path = "/".join(filter(None, (upload.get("subfolder"), upload["name"])))
        if index < len(loaders):
            graph[loaders[index]]["inputs"]["image"] = path
        else:
            node_id = f"kolam-reference-{index}"
            graph[node_id] = {"class_type": "LoadImage", "inputs": {"image": path}}
            key = f"images.image{index}"
            batch[key] = latent[key] = [node_id, 0]


def generate(
    endpoint: str, workflow: bytes, prompt: str, garments: list[Garment] | None = None
) -> bytes:
    graph = json.loads(workflow)
    substituted = False
    output_nodes = []
    for node_id, node in graph.items():
        for key, value in node["inputs"].items():
            if value == "__KOLAM_PROMPT__":
                node["inputs"][key] = prompt
                substituted = True
        if node["class_type"] == "SaveImage":
            output_nodes.append(node_id)
    references = any(n["class_type"] == "ReferenceMultiLatent" for n in graph.values())
    if not (references or substituted) or len(output_nodes) != 1:
        raise ValueError(
            "Expected a reference workflow or __KOLAM_PROMPT__ and one SaveImage node"
        )

    with httpx.Client(base_url=endpoint.rstrip("/"), timeout=30) as client:
        if references:
            bind_references(graph, garments or [], client)
        queued = client.post("/prompt", json={"prompt": graph})
        queued.raise_for_status()
        job = queued.json()["prompt_id"]
        deadline = time.monotonic() + 900
        while time.monotonic() < deadline:
            history = client.get(f"/history/{job}")
            history.raise_for_status()
            entry = history.json().get(job)
            if entry:
                if entry.get("status", {}).get("status_str") == "error":
                    raise ValueError("ComfyUI could not execute the workflow")
                image = entry["outputs"][output_nodes[0]]["images"][0]
                response = client.get(
                    "/view",
                    params={
                        "filename": image["filename"],
                        "subfolder": image.get("subfolder", ""),
                        "type": image.get("type", "output"),
                    },
                )
                response.raise_for_status()
                return response.content
            time.sleep(1)
        raise TimeoutError("ComfyUI did not finish the image within fifteen minutes")
