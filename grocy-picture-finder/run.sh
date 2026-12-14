#!/usr/bin/with-contenv bashio
set -euo pipefail

export GPF_GROCY_URL="$(bashio::config 'grocy_url')"
export GPF_GROCY_API_KEY="$(bashio::config 'grocy_api_key')"
export GPF_SCAN_ON_START="$(bashio::config 'scan_on_start')"
export GPF_SCAN_INTERVAL_HOURS="$(bashio::config 'scan_interval_hours')"
export GPF_ALLOW_NAME_SEARCH="$(bashio::config 'allow_name_search')"
export GPF_AUTO_UPLOAD_BARCODE_MATCHES="$(bashio::config 'auto_upload_barcode_matches')"
export GPF_MAX_CANDIDATES="$(bashio::config 'max_candidates')"
export GPF_MINIMUM_NAME_SCORE="$(bashio::config 'minimum_name_score')"
export GPF_IMAGE_SIZE="$(bashio::config 'image_size')"
export GPF_JPEG_QUALITY="$(bashio::config 'jpeg_quality')"
export GPF_ALLOW_PRIVATE_IMAGE_URLS="$(bashio::config 'allow_private_image_urls')"
export GPF_OFF_CONTACT="$(bashio::config 'open_food_facts_contact')"
export GPF_DATA_DIR="/data"

bashio::log.info "Starting Grocy Product Picture Finder"
bashio::log.info "Grocy URL: ${GPF_GROCY_URL}"
cd /app
exec waitress-serve --listen=0.0.0.0:8099 --threads=6 app:app
