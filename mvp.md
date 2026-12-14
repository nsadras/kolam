# Product Vision & V1 Scope

## Vision

A local-first personal styling companion that transforms the clothes you already own into beautiful, personalized daily fashion inspiration.

The MVP is an ambient display in the dressing area. It shows one piece of wardrobe-inspired art at a time and refreshes at a set interval.

The product should encourage rediscovery, creativity and enjoyment of one's existing wardrobe rather than consumption.

## Design principles

- **Small and lovable:** Prioritize a handful of delightful, reliable features over breadth.
- **Ambient first:** Provide value without requiring active interaction.
- **Art first:** The display should resemble a piece of fashion artwork, not a dashboard.
- **Grounded in reality:** Recommendations must reference clothing and accessories the user actually owns.
- **Personal, not prescriptive:** Encourage experimentation without imposing rigid fashion rules.
- **Local first:** Keep personal data and AI inference on privately hosted infrastructure by default.
- **Minimal maintenance:** Reuse existing software wherever possible.
- **Hardware agnostic:** Support tablets, digital photo frames, e-ink displays and eventual smart mirrors through a shared backend.

## V1 features

### 1. Wardrowbe integration

Use Wardrowbe as the authoritative source for:

- Wardrobe inventory and garment photographs.
- Garment attributes and categories.
- Outfit recommendations.
- Existing preferences and outfit history.
- User and wardrobe management.

Start with the stock Wardrowbe API. If an integration gap would require a complicated workaround in Kolam, fork Wardrowbe and make the change there. Occasional upstream maintenance is an acceptable trade-off for a simpler MVP. Keep database access inside Wardrowbe.

### 2. Daily outfit inspiration

Automatically select a coordinated outfit from the user's wardrobe.

Where available, consider:

- Weather and season.
- Personal preferences.
- Garment compatibility.
- Recently worn outfits.
- Underused wardrobe items.

Reuse Wardrowbe's existing recommendation capabilities whenever sufficient.

Use a single configured wardrobe for one user.

### 3. Generative fashion artwork

Transform the selected garments into a cohesive artistic composition using a local image generation model.

Possible artistic treatments include watercolor, fashion illustration, editorial collage, botanical illustration and vintage prints.

Use the selected garments as inspiration. The artwork can interpret them freely, and garment recognizability is optional. If local image generation fails or is unavailable, compose a collage from the selected garment photos.

Store the original outfit item references alongside the generated artwork.

Cache generated artwork to avoid unnecessary inference.

### 4. Outfit color palette

Extract representative colors from the selected garments and display them as an elegant visual element within the composition.

Support simple palette presentations such as:

- Color swatch ribbons.
- Painted circles or organic shapes.
- Editorial color blocks.

Palette extraction should use the original garment images rather than relying on the image generation model to reproduce colors accurately.

### 5. Ambient display

Show one finished composition fullscreen, with its palette incorporated into the image. The display has no buttons, feedback controls or companion interface.

Set the refresh interval in deployment configuration. Keep the current piece visible while the next one is being prepared. Replace it only when the new artwork or fallback collage is ready. Retain the last successful composition on the display when the server is unavailable.

### 6. Deployment

Run Kolam alongside the chosen Wardrowbe build using Docker Compose.

Support existing local inference services for language, vision and image generation models.

Serve the display privately on the tailnet without an interactive Kolam login. Prefer credential-free access from Kolam to Wardrowbe if the deployed API supports it.

Keep personal photographs, generated artwork, credentials and databases outside version control.

## Initial MVP integration test

1. Seed a test wardrobe with downloaded garment photos spanning tops, bottoms and shoes. Personal photos are optional.
2. Against the deployed self-hosted Wardrowbe version, request an outfit for that wardrobe and fetch every recommended item ID and its corresponding photo. Try the full flow without credentials first. If the API requires authentication, verify a supported unattended method and keep any credential on the server. Record the version, endpoints and actual result.
3. Use those photos to produce a composition. With local image generation unavailable, verify that the same outfit produces a displayable collage.
4. Temporarily shorten the refresh interval and observe two successive compositions without interacting with the display. Interrupt the backend and check that the last complete piece stays visible.

## V1 non-goals

The initial release will not include:

- Advanced seasonal color analysis.
- Custom-trained recommendation models.
- Conversational AI styling.
- Virtual try-on.
- Shopping recommendations.
- Camera or microphone integration.
- Real-time outfit recognition.
- Dedicated mobile applications.
- Custom smart mirror hardware.
- Social features or public profiles.

These may be introduced later if they address needs that emerge through actual use.

## Definition of success

The first version is successful when one user can stock a wardrobe in Wardrowbe and see a new piece of outfit-inspired art appear on the display at the configured interval without taking any further action.

The experience should remain useful even if no additional features are ever implemented.
