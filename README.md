# Kolam

Kolam turns an outfit from one Wardrowbe wardrobe into a fullscreen art print. The palette comes from the garment photos. When the selected image renderer is unavailable, Kolam makes a photo collage. If Wardrowbe is unavailable, the display keeps the last completed piece.

![Watercolor of a checked shirt, dark trousers, and black shoes arranged on a wooden chair, with a centered stroke of their colors beneath the painting.](docs/images/wardrobe-watercolor.jpg)

## Run locally

Use Docker Compose 2.24.4 or newer and an OpenAI-compatible local text/vision service reachable from Docker. The example uses Ollama with `gemma4:e2b`. Set `AI_BASE_URL`, `AI_TEXT_MODEL`, and `AI_VISION_MODEL` in `.env` to match your installation.

```sh
git submodule update --init
cp .env.example .env
python3 -c 'import secrets; print("SECRET_KEY=" + secrets.token_hex(32)); print("NEXTAUTH_SECRET=" + secrets.token_hex(32))' >> .env
ollama pull gemma4:e2b
python3 scripts/install_renderer.py
docker compose up --build -d
```

The renderer installer uses Python 3.11+ and downloads a checksum-verified Linux x86-64 build of stable-diffusion.cpp and 1.85 GB of SD-Turbo weights into the ignored `data/` directory. The renderer runs on CPU and releases the model between compositions. On another architecture, use ComfyUI or start directly in collage mode. [Renderer release](https://github.com/leejet/stable-diffusion.cpp/releases/tag/master-1221-9e2415c) · [SD-Turbo weights and license](https://huggingface.co/samoudi/sd-turbo-gguf)

Open Wardrowbe on the host, choose the development login, and enter the email configured by `WARDROWBE_EMAIL` (initially `kolam@example.com`). Add ready items that can form an outfit, such as a top, trousers, and shoes. For a demo, the following command populates that wardrobe with six public sample photos, skipping existing duplicates. [Wardrowbe](http://localhost:3000) · [Sample dataset](https://huggingface.co/datasets/ashraq/fashion-product-images-small)

```sh
docker compose exec -T kolam /app/.venv/bin/python - < scripts/seed_demo.py
```

Open the display in a fullscreen or kiosk browser. Its first refresh runs as soon as an outfit is available. Subsequent refreshes start `REFRESH_SECONDS` after the last successful publication (default 86400). To change the interval, edit `.env` and run `docker compose up -d kolam`. The database, wardrobe photos and compositions persist in Compose volumes. Logs are available with `docker compose logs kolam`. [Display](http://localhost:8787)

## Private display access

The default Compose configuration binds the display and wardrobe editor to loopback. The backend, database, and Redis stay on the Compose network. Kolam uses Wardrowbe's passwordless, single-user development configuration to acquire a server-side bearer token for the configured wardrobe. Only the art is served to the display.

For access from Windows and other devices on the same Wi-Fi, forward the Windows LAN address to the loopback display. On this host, the LAN address is `192.168.4.97` and the local subnet is `192.168.4.0/22`. Run the following once in an administrator PowerShell, adjusting both addresses for a different network.

```powershell
New-NetFirewallRule -Name Kolam-Display-LAN -DisplayName "Kolam display (LAN)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8789 -LocalAddress 192.168.4.97 -RemoteAddress 192.168.4.0/22
netsh interface portproxy add v4tov4 listenaddress=192.168.4.97 listenport=8789 connectaddress=127.0.0.1 connectport=8787
```

Open `http://192.168.4.97:8789/` from the LAN. Both the forwarding entry and firewall rule persist across restarts. If the host's DHCP address changes, update both. To remove LAN access, run the following commands.

```powershell
netsh interface portproxy delete v4tov4 listenaddress=192.168.4.97 listenport=8789
Remove-NetFirewallRule -Name Kolam-Display-LAN
```

On the Tailscale host, publish the display with the following command. Open the printed HTTPS address from the display device. HTTPS or localhost enables the service worker to cache both the page and image for offline reloads. [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve)

```sh
tailscale serve --bg --https=8788 http://127.0.0.1:8787
```

## Use ComfyUI

Kolam supports the FLUX 3 Image Klein multi-reference workflow with a `BatchImagesNode` feeding the upsampler and a `ReferenceMultiLatent` node feeding the sampler. Start with a successful ComfyUI run using garment photos, your scene prompt, and one final `SaveImage` node. [Official ComfyUI workflows](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy)

1. Export the working graph in **API format** to `data/comfy_workflow.json`.
2. Set `COMFY_URL` in `.env` to the private ComfyUI base URL reachable from the Kolam container.
3. Run `docker compose up --build -d kolam`. The next scheduled refresh uses the workflow.

Kolam uploads each recommended garment to ComfyUI’s input folder and passes the resulting filenames into both reference branches in outfit order. It adjusts the reference count per outfit and retains the exported scene prompt, first-image scaling, sampler settings and resolution. Uploaded photos stay in ComfyUI’s `input/kolam/` folder and the full-size output stays in ComfyUI’s output folder. The display adds a palette to the finished print.

Text-only exports can still use the exact string `__KOLAM_PROMPT__` as the positive scene description. Kolam also reads the previous filename `data/workflow.json` when the new export is absent.

## Integration checks

The checkout and deployed images use unmodified Wardrowbe **1.14.0** (`0fc352f`). In the live test, anonymous `POST /api/v1/outfits/suggest` returned 401. Kolam obtained a bearer token via `POST /api/v1/auth/sync` and the authenticated suggestion returned 200 with three item IDs and three readable JPEGs at the signed `/api/v1/images/…` URLs. For an unset location or unavailable weather, Kolam supplies Wardrowbe with a neutral 20 °C weather override.

The sample wardrobe exercised both local inference and collage publication. Stopping the live Wardrowbe backend caused a scheduled refresh to fail while the display continued serving its last JPEG with HTTP 200. Chromium displayed successive compositions on an accelerated interval and reloaded the cached 1080 × 1080 image offline. A live FLUX 3 multi-reference run on ComfyUI 0.48.0 used three uploaded Wardrowbe photos with a four-input export and published the finished watercolor. Reference resizing, job output retrieval, fallback recovery and cache reuse have separate regression coverage. Run those checks with `uv run python -m unittest discover -s tests`.
