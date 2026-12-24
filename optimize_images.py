from pathlib import Path
from PIL import Image, ImageOps

img_dir = Path("assets/images")
count = 0

for p in sorted(img_dir.iterdir()):
    if not p.is_file() or "Zone.Identifier" in p.name:
        continue
    name = p.name.lower()
    while name.endswith(".jpg.jpg"):
        name = name[:-4]
    if not name.endswith((".jpg", ".jpeg", ".png", ".webp")):
        continue

    stem = Path(name).stem
    target = img_dir / f"{stem}.jpg"

    with Image.open(p) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        # Crop tengah semua foto ke rasio 2:1 (sama kayak Rubber & Terrazzo)
        im = ImageOps.fit(im, (800, 400), method=Image.Resampling.LANCZOS)
        im.save(target, "JPEG", quality=82, optimize=True)

    if target != p:
        p.unlink()

    count += 1
    print(f"OK: {target.name} ({target.stat().st_size // 1024} KB)")

print(f"\nSelesai! Total gambar diproses: {count}")