# Product Vision & V1 Scope

## Vision

A local-first personal styling companion that transforms the clothes you already own into beautiful, personalized daily fashion inspiration.

The primary experience is an ambient digital art display in the dressing area, complemented by a mobile-friendly personal styling interface.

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

Communicate through its API without modifying upstream source code or directly accessing its database.

### 2. Daily outfit inspiration

Automatically select a coordinated outfit from the user's wardrobe.

Where available, consider:

- Weather and season.
- Personal preferences.
- Garment compatibility.
- Recently worn outfits.
- Underused wardrobe items.

Reuse Wardrowbe's existing recommendation capabilities whenever sufficient.

Allow each household member to receive personalized recommendations.

### 3. Generative fashion artwork

Transform the selected garments into a cohesive artistic composition using a local image generation model.

Possible artistic treatments include watercolor, fashion illustration, editorial collage, botanical illustration and vintage prints.

Preserve the recognizable colors, silhouettes, patterns and characteristics of the original garments.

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

Provide a dedicated fullscreen display interface that presents:

- The generated outfit artwork.
- An accompanying color palette.
- An optional short outfit title.
- An optional concise styling note.

The display should avoid unnecessary navigation, clocks, notifications and dashboard elements.

Support automatic updates once or twice per day, with configurable schedules.

Retain the most recent successful composition when the server or generation pipeline is temporarily unavailable.

### 6. Minimal companion web interface

Provide a mobile-friendly interface for:

- Viewing the current featured outfit.
- Identifying the actual garments depicted in the artwork.
- Viewing previous compositions.
- Requesting a new outfit.
- Selecting the active wardrobe and display preferences.
- Providing simple positive or negative feedback.

Avoid duplicating Wardrowbe's wardrobe management interface.

### 7. Deployment

Run the companion application alongside an unmodified Wardrowbe instance using Docker Compose.

Support existing local inference services for language, vision and image generation models.

Allow private remote access through Tailscale.

Keep personal photographs, generated artwork, credentials and databases outside version control.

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

The first version is successful when a household member can catalog their wardrobe using Wardrowbe and subsequently receive beautiful, automatically refreshed outfit inspiration on a dedicated display, without needing to actively manage the system.

The experience should remain useful even if no additional features are ever implemented.
