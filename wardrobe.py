import os
import re
from dataclasses import dataclass
from uuid import UUID

import httpx


@dataclass
class Garment:
    id: str
    description: str
    photo: bytes


def select_outfit() -> tuple[str, list[Garment]]:
    origin = os.environ.get("WARDROWBE_URL", "http://localhost:8000").rstrip("/")
    email = os.environ.get("WARDROWBE_EMAIL", "kolam@example.com")
    with httpx.Client(base_url=origin, timeout=300) as client:
        # Match Wardrowbe's dev-credentials provider so the UI and display share one wardrobe.
        identity = re.sub(r"[^a-zA-Z0-9]", "-", email).lower()
        session = client.post(
            "/api/v1/auth/sync",
            json={
                "external_id": identity,
                "email": email,
                "display_name": email.split("@")[0],
            },
        )
        session.raise_for_status()
        client.headers["Authorization"] = "Bearer " + session.json()["access_token"]
        route = "/api/v1/outfits/suggest"
        response = client.post(route, json={})
        if response.status_code == 400 and response.json().get("error_code") in {
            "LOCATION_NOT_SET",
            "LOCATION_UNRESOLVED",
            "WEATHER_UNAVAILABLE",
        }:
            # Wardrowbe requires a weather context even for an indoor, unlocated display.
            response = client.post(
                route, json={"weather_override": {"temperature": 20}}
            )
        response.raise_for_status()
        outfit = response.json()
        garments = []
        for item in outfit["items"]:
            photo_url = item.get("image_url") or ""
            if not photo_url.startswith("/api/v1/images/"):
                raise ValueError("A recommended garment has no Wardrowbe photo")
            photo = client.get(photo_url)
            if photo.is_error:
                raise RuntimeError(
                    f"Wardrowbe photo request returned {photo.status_code}"
                )
            photo.raise_for_status()
            description = " ".join(
                filter(
                    None,
                    [
                        item.get("primary_color"),
                        item.get("subtype"),
                        item.get("type"),
                        item.get("name"),
                    ],
                )
            )
            garments.append(Garment(str(UUID(item["id"])), description, photo.content))
        if not garments:
            raise ValueError("Wardrowbe returned an empty outfit")
        return str(UUID(outfit["id"])), garments
