# Grocy Product Picture Finder

Finds Grocy products with no `picture_file_name`, searches for images, and uploads only the image you approve.

## Sources

1. Grocy's configured external barcode lookup plugin.
2. Open Food Facts exact barcode lookup.
3. Open Food Facts name search when no exact barcode image exists.
4. A direct image URL entered in the review page.

All uploaded images are converted to a square JPEG with a white background before being sent to Grocy.
