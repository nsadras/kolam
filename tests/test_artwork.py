import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

import comfy
from artwork import render
from wardrobe import Garment


class ArtworkTests(unittest.TestCase):
    def test_renderer_recovery_and_cache(self):
        photo = io.BytesIO()
        Image.new("RGB", (50, 70), "navy").save(photo, format="PNG")
        garments = [Garment("shirt", "navy shirt", photo.getvalue())]
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                os.environ,
                {
                    "RENDERER_DIR": tmp,
                    "COMFY_URL": "http://comfy",
                },
            ),
        ):
            directory = Path(tmp)
            (directory / "workflow.json").write_text("{}")
            with patch(
                "comfy.generate", side_effect=[TimeoutError(), photo.getvalue()]
            ) as gen:
                fallback, medium, palette = render(directory, garments, 0)
                self.assertEqual((medium, palette), ("collage", ["#000080"]))
                final, medium, _ = render(directory, garments, 0)
                self.assertEqual(medium, "generated")
                self.assertEqual(render(directory, garments, 0)[0], final)
                self.assertEqual(gen.call_count, 2)
                for filename in [fallback, final]:
                    with Image.open(directory / filename) as image:
                        image.verify()

    def test_flux_reference_lists_follow_the_outfit_size(self):
        for count in (1, 3, 5):
            with self.subTest(count=count):
                graph = {
                    "scale": {
                        "class_type": "ImageScaleToTotalPixels",
                        "inputs": {"image": ["ref0", 0]},
                    },
                    "prompt": {
                        "class_type": "PrimitiveStringMultiline",
                        "inputs": {"value": "Watercolor still life"},
                    },
                    "batch": {"class_type": "BatchImagesNode", "inputs": {}},
                    "latent": {
                        "class_type": "ReferenceMultiLatent",
                        "inputs": {"resolution": "resize"},
                    },
                }
                for i in range(4):
                    node = f"ref{i}"
                    graph[node] = {
                        "class_type": "LoadImage",
                        "inputs": {"image": f"demo-{i}.jpg"},
                    }
                    graph["batch"]["inputs"][f"images.image{i}"] = [node, 0]
                    graph["latent"]["inputs"][f"images.image{i}"] = [
                        node if i else "scale",
                        0,
                    ]
                garments = []
                for i in range(count):
                    photo = io.BytesIO()
                    Image.new("RGB", (5, 5), (i, 0, 0)).save(photo, format="PNG")
                    garments.append(Garment(str(i), "shirt", photo.getvalue()))
                uploads = []

                def upload(request, uploads=uploads):
                    self.assertEqual(request.url.path, "/upload/image")
                    self.assertIn(b"image/png", request.content)
                    uploads.append(request.content)
                    return httpx.Response(
                        200, json={"subfolder": "kolam", "name": f"{len(uploads)}.png"}
                    )

                with httpx.Client(
                    base_url="http://comfy", transport=httpx.MockTransport(upload)
                ) as client:
                    comfy.bind_references(graph, garments, client)
                self.assertEqual(len(uploads), count)
                self.assertEqual(len(graph["batch"]["inputs"]), count)
                self.assertEqual(len(graph["latent"]["inputs"]), count + 1)
                self.assertEqual(
                    sum(n["class_type"] == "LoadImage" for n in graph.values()), count
                )
                for i in range(count):
                    node = graph["batch"]["inputs"][f"images.image{i}"][0]
                    self.assertEqual(
                        graph[node]["inputs"]["image"], f"kolam/{i + 1}.png"
                    )
                    self.assertEqual(
                        graph["latent"]["inputs"][f"images.image{i}"],
                        [node if i else "scale", 0],
                    )
                self.assertEqual(
                    graph["prompt"]["inputs"]["value"], "Watercolor still life"
                )

    def test_comfy_job_uses_its_own_output(self):
        workflow = {
            "2": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": "__KOLAM_PROMPT__"},
            },
            "8": {"class_type": "SaveImage", "inputs": {}},
        }

        def respond(request):
            if request.url.path == "/prompt":
                self.assertEqual(
                    json.loads(request.content)["prompt"]["2"]["inputs"]["text"],
                    "blue silk",
                )
                return httpx.Response(200, json={"prompt_id": "job-id"})
            if request.url.path == "/history/job-id":
                return httpx.Response(
                    200,
                    json={
                        "job-id": {
                            "outputs": {
                                "8": {
                                    "images": [
                                        {
                                            "filename": "art.png",
                                            "subfolder": "kolam",
                                            "type": "output",
                                        }
                                    ]
                                }
                            }
                        }
                    },
                )
            self.assertEqual(request.url.path, "/view")
            self.assertEqual(request.url.params["filename"], "art.png")
            self.assertEqual(request.url.params["subfolder"], "kolam")
            return httpx.Response(200, content=b"image")

        client = httpx.Client(
            base_url="http://comfy", transport=httpx.MockTransport(respond)
        )
        with patch("comfy.httpx.Client", return_value=client):
            self.assertEqual(
                comfy.generate(
                    "http://comfy", json.dumps(workflow).encode(), "blue silk"
                ),
                b"image",
            )
