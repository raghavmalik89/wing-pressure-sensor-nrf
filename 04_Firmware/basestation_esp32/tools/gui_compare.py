"""Create comparison PNGs and SSIM metrics from device captures and approved references."""

import argparse
from base64 import a85decode
import json
from math import exp
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import zlib


def magick(*args):
    return subprocess.run(["magick", *map(str, args)], check=True, capture_output=True, text=True)


def pdf_reference(pdf_path, output):
    pdf = pdf_path.read_bytes()
    page = re.search(rb"(?m)^11 0 obj\s*<<((?:(?!endobj).)*)endobj", pdf, re.S)
    if not page or b"/Type /Page" not in page[1]:
        raise RuntimeError("Could not locate page 3 of the approved PDF")
    image = re.search(rb"/FormXob\.\w+\s+(\d+) 0 R", page[1])
    pattern = rb"(?m)^" + image[1] + rb" 0 obj\s*<<([^>]+)>>\s*stream\r?\n"
    stream = re.search(pattern, pdf)
    if not stream or not all(key in stream[1] for key in (b"/Width 640", b"/Height 172", b"/FlateDecode")):
        raise RuntimeError("Page 3 does not contain the approved native discovery image")
    length = int(re.search(rb"/Length (\d+)", stream[1])[1])
    decoded = zlib.decompress(a85decode(pdf[stream.end():stream.end() + length], adobe=True))
    if len(decoded) != 640 * 172 * 3:
        raise RuntimeError("Unexpected discovery reference byte count")
    with TemporaryDirectory() as tmp:
        raw = Path(tmp) / "discovery.rgb"
        raw.write_bytes(decoded)
        magick("-size", "640x172", "-depth", "8", f"rgb:{raw}", output)


MASKS = {
    "01_flight_overview": [(307, 6, 334, 22)],
    "02_critical_alert": [(307, 6, 334, 22)],
    "03_sensor_pressure_trend": [(351, 6, 378, 22)],
    "04_sensor_binding": [(495, 6, 522, 22), (271, 141, 380, 162)],
    "05_discovery": [(512, 6, 539, 22)],
}


WIDTH, HEIGHT, RADIUS = 640, 172, 5
GAUSSIAN = [exp(-(i / 1.5) ** 2 / 2) for i in range(-RADIUS, RADIUS + 1)]
GAUSSIAN = [weight / sum(GAUSSIAN) for weight in GAUSSIAN]


def image_rgb(path):
    return subprocess.check_output(["magick", str(path), "-alpha", "off", "-depth", "8", "rgb:-"])


def excluded_centers(reference, actual, rectangles, wave):
    # An excluded source pixel affects a window within five pixels.
    mask = [False] * (WIDTH * HEIGHT)

    def exclude(x, y, right, bottom):
        left, right = max(0, x - RADIUS), min(WIDTH - 1, right + RADIUS)
        for row in range(max(0, y - RADIUS), min(HEIGHT - 1, bottom + RADIUS) + 1):
            start = row * WIDTH + left
            mask[start:start + right - left + 1] = [True] * (right - left + 1)

    for rectangle in rectangles:
        exclude(*rectangle)
    if wave:
        for y in range(42, 123):
            for x in range(45, 486):
                index = 3 * (WIDTH * y + x)
                colors = (reference[index:index + 3], actual[index:index + 3])
                if any(b > r + 25 and g > r + 25 and g > 48 for r, g, b in colors):
                    exclude(x, y, x, y)
    return mask


def gaussian_blur(samples):
    horizontal = [0.0] * len(samples)
    blurred = [0.0] * len(samples)
    weights = GAUSSIAN
    for row in range(HEIGHT):
        start = row * WIDTH
        for x in range(RADIUS, WIDTH - RADIUS):
            i = start + x
            horizontal[i] = sum(samples[i + j - RADIUS] * weight for j, weight in enumerate(weights))
    for row in range(RADIUS, HEIGHT - RADIUS):
        start = row * WIDTH
        for x in range(RADIUS, WIDTH - RADIUS):
            i = start + x
            blurred[i] = sum(horizontal[i + (j - RADIUS) * WIDTH] * weight for j, weight in enumerate(weights))
    return blurred


def similarity(reference, actual, rectangles, wave):
    ref, out = image_rgb(reference), image_rgb(actual)
    excluded = excluded_centers(ref, out, rectangles, wave)

    def luma(rgb):
        return [(54 * r + 183 * g + 19 * b) / 256 for r, g, b in zip(rgb[::3], rgb[1::3], rgb[2::3])]

    a, b = luma(ref), luma(out)
    mean_a, mean_b = gaussian_blur(a), gaussian_blur(b)
    squared_a, squared_b = gaussian_blur([x * x for x in a]), gaussian_blur([x * x for x in b])
    products = gaussian_blur([x * y for x, y in zip(a, b)])
    c1, c2 = (255 * 0.01) ** 2, (255 * 0.03) ** 2
    raw_score = masked_score = 0.0
    raw_count = masked_count = 0
    for y in range(RADIUS, HEIGHT - RADIUS):
        for x in range(RADIUS, WIDTH - RADIUS):
            i = y * WIDTH + x
            ma, mb = mean_a[i], mean_b[i]
            covariance = products[i] - ma * mb
            variance_sum = squared_a[i] - ma * ma + squared_b[i] - mb * mb
            score = (2 * ma * mb + c1) * (2 * covariance + c2) / ((ma * ma + mb * mb + c1) * (variance_sum + c2))
            raw_score += score
            raw_count += 1
            if not excluded[i]:
                masked_score += score
                masked_count += 1
    return raw_score / raw_count, masked_score / masked_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    metrics = []
    for fixture, masks in MASKS.items():
        output = args.evidence / fixture
        actual = output / "actual.png"
        reference = output / "reference.png"
        if fixture == "05_discovery":
            pdf_reference(args.references / "Wing_Pressure_GUI_Wireframes.pdf", reference)
        else:
            magick(args.references / (fixture + ".jpg"), reference)
        for image in (actual, reference):
            size = magick("identify", "-format", "%wx%h", image).stdout
            if size != "640x172":
                raise RuntimeError(f"Wrong dimensions for {image}: {size}")
        magick(reference, actual, "-define", "compose:args=50,50", "-compose", "blend",
               "-composite", output / "overlay.png")
        magick(reference, actual, "-compose", "difference", "-composite", output / "diff.png")
        wave = fixture == "03_sensor_pressure_trend"
        unmasked, masked = similarity(reference, actual, masks, wave)
        metrics.append({"screen": fixture, "unmasked_ssim": unmasked, "masked_ssim": masked,
                        "mask_rectangles": masks, "mask_waveform": wave, "target": 0.95, "pass": masked >= 0.95})
    (args.evidence / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    for result in metrics:
        print(f'{result["screen"]}: SSIM {result["unmasked_ssim"]:.4f} / masked {result["masked_ssim"]:.4f}')
    return 0 if all(result["pass"] for result in metrics) else 1


if __name__ == "__main__":
    raise SystemExit(main())
