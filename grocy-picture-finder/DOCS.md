# Installation and use

## Install from the Home Assistant App Store

1. Open **Settings → Apps → App Store**, then the menu → **Repositories**.
2. Add `https://github.com/bronzedragon/ha-grocy-picture-finder`.
3. Select **Grocy Product Picture Finder** and install.
4. Set `grocy_url` to your actual Grocy base URL (without `/api`) and `grocy_api_key` to a key with permission to edit master data. The example URL is a placeholder.
5. Start the app and optionally enable **Show in sidebar**.

The web interface is ingress-only; a direct host port is not exposed.

## Migrating an existing local installation

Back up the local app and record its configuration privately. Stop the local app before starting the repository-backed copy. Re-enter the Grocy URL, key and preferences. The hidden-product list resides in the original app's `/data/state.json`; it is not part of the source repository and is not automatically transferred. Pictures already assigned in Grocy remain in Grocy. Keep the local app stopped but installed until the new copy has been verified.

## Workflow

- **Scan now** refreshes the list of active Grocy products with no picture.
- **Use this picture** downloads, validates, normalizes, uploads, and assigns one candidate.
- **Upload exact barcode matches** processes all reviewed queue entries whose best result came from an exact barcode.
- **Hide** suppresses a product without changing Grocy.
- **Upload URL** handles items Open Food Facts cannot identify.

## Safety behavior

- Name-search results are never automatically uploaded by default.
- Exact barcode auto-upload is disabled by default.
- Image URL hostnames and redirects are checked for private, loopback, link-local, reserved, or multicast addresses unless `allow_private_image_urls` is enabled. This is not a complete defense against DNS rebinding.
- Downloads are limited to 12 MB and must decode as an image.
- Grocy receives a new unique filename; if assigning the filename to the product fails, the uploaded orphan file is deleted.

## Grocy API key

In Grocy, open **Manage API keys**, create an API key for a user with permission to edit master data, and paste it into the app configuration. The key is supplied to the container as an app option. Never commit or share it.

## Recommended settings

Replace the example URL with your Grocy server address.

```yaml
grocy_url: http://grocy.example.invalid:9192
scan_on_start: true
scan_interval_hours: 24
allow_name_search: true
auto_upload_barcode_matches: false
max_candidates: 5
minimum_name_score: 0.45
image_size: 800
jpeg_quality: 88
allow_private_image_urls: false
```
