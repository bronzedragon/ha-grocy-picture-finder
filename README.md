# Grocy Product Picture Finder

A Home Assistant app that finds missing Grocy product pictures using Grocy external barcode lookup and Open Food Facts. Review images, upload approved candidates, or provide a manual image URL.

## Installation

Add this repository in **Settings → Apps → App Store → Repositories**:

`https://github.com/bronzedragon/ha-grocy-picture-finder`

Install **Grocy Product Picture Finder**, configure your Grocy URL and API key, and open the ingress UI. Supported architectures: `aarch64`, `amd64`.

See [app documentation](grocy-picture-finder/DOCS.md) for configuration, migration and usage.

## Development

```sh
python -m pip install pytest pillow requests
python -m pytest grocy-picture-finder/tests
```

The app is at version 0.1.0, migrated from a local installation. No license has yet been selected.
