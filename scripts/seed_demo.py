"""Run via the Kolam container with the intended test wardrobe configured."""

import os
import re

import httpx

SAMPLES = {
    15970: "shirt",
    39386: "jeans",
    21379: "pants",
    53759: "t-shirt",
    30805: "shirt",
    9204: "sneakers",
}


def main():
    email = os.environ["WARDROWBE_EMAIL"]
    print(f"Adding six sample garments to {email}")
    dataset = httpx.get(
        "https://datasets-server.huggingface.co/first-rows",
        params={
            "dataset": "ashraq/fashion-product-images-small",
            "config": "default",
            "split": "train",
        },
        timeout=30,
    )
    dataset.raise_for_status()
    rows = {int(entry["row"]["id"]): entry["row"] for entry in dataset.json()["rows"]}
    with httpx.Client(base_url=os.environ["WARDROWBE_URL"], timeout=60) as wardrobe:
        session = wardrobe.post(
            "/api/v1/auth/sync",
            json={
                "email": email,
                "external_id": re.sub("[^a-zA-Z0-9]", "-", email).lower(),
                "display_name": email.split("@")[0],
            },
        )
        session.raise_for_status()
        wardrobe.headers["Authorization"] = "Bearer " + session.json()["access_token"]
        for item_id, category in SAMPLES.items():
            row = rows[item_id]
            photo = httpx.get(row["image"]["src"], follow_redirects=True, timeout=60)
            photo.raise_for_status()
            result = wardrobe.post(
                "/api/v1/items",
                data={
                    "name": row["productDisplayName"],
                    "type": category,
                    "skip_ai": "true",
                    "primary_color": row["baseColour"],
                },
                files={"image": (f"{item_id}.jpg", photo.content, "image/jpeg")},
            )
            if (
                result.status_code == 409
                and result.json().get("error_code") == "DUPLICATE_ITEM"
            ):
                continue
            result.raise_for_status()


if __name__ == "__main__":
    main()
