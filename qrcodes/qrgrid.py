#!/usr/bin/env python3
"""Read "caption<TAB>value" lines from stdin; write a PNG grid of captioned QR codes to stdout."""
import argparse
import re
import sys

import qrcode
from qrcode.constants import (ERROR_CORRECT_L, ERROR_CORRECT_M,
                              ERROR_CORRECT_Q, ERROR_CORRECT_H)
from PIL import Image, ImageDraw, ImageFont

EC = {"L": ERROR_CORRECT_L, "M": ERROR_CORRECT_M,
      "Q": ERROR_CORRECT_Q, "H": ERROR_CORRECT_H}
MM_PER_INCH = 25.4


def length_mm(text):
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*(mm|cm|in)\s*", text)
    if not m:
        raise argparse.ArgumentTypeError(
            f"invalid length {text!r} (use e.g. 30mm, 3cm or 1.25in)")
    return float(m.group(1)) * {"mm": 1, "cm": 10, "in": MM_PER_INCH}[m.group(2)]


def padding_px(text, dpi):
    """Bare number = pixels; with a unit (mm, cm, in) = physical length."""
    try:
        return round(float(text))
    except ValueError:
        return round(length_mm(text) / MM_PER_INCH * dpi)


def make_qr(value, version, ec, border):
    qr = qrcode.QRCode(version=version, error_correction=ec, border=border)
    qr.add_data(value)
    qr.make(fit=version is None)
    return qr


def get_font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1: fixed-size bitmap font only
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-w", "--wrap", type=int, default=None,
                    help="number of QR codes per row (default: no wrap, single row)")
    ap.add_argument("-H", "--cell-height", type=length_mm, default=None,
                    metavar="LEN",
                    help="physical height of one grid cell (row pitch): QR code, quiet "
                         "zone, caption and spacing, e.g. 35mm or 1.5in "
                         "(overrides --box-size)")
    ap.add_argument("-d", "--dpi", type=int, default=300,
                    help="print resolution; used with --cell-height and written "
                         "to the PNG (default: 300)")
    ap.add_argument("-e", "--ec", choices=EC, default="M",
                    help="error correction level (default: M)")
    ap.add_argument("-s", "--box-size", type=int, default=8,
                    help="pixels per QR module (default: 8)")
    ap.add_argument("-b", "--border", type=int, default=4,
                    help="quiet zone in modules (default: 4)")
    ap.add_argument("-f", "--font-size", type=int, default=None,
                    help="caption font size in px (default: largest that fits the "
                         "longest caption under its QR code)")
    ap.add_argument("-p", "--padding", default="16", metavar="LEN",
                    help="spacing between cells, part of each cell; pixels, or a length "
                         "such as 2mm (default: 16)")
    args = ap.parse_args()
    if args.wrap is not None and args.wrap < 1:
        ap.error("--wrap must be >= 1")
    if args.dpi < 1:
        ap.error("--dpi must be >= 1")
    try:
        pad = padding_px(args.padding, args.dpi)
    except argparse.ArgumentTypeError as e:
        ap.error(f"--padding: {e}")

    items = []
    for n, line in enumerate(sys.stdin.read().splitlines(), 1):
        if not line.strip():
            continue
        caption, sep, value = line.partition("\t")
        if not sep:
            sys.exit(f"line {n}: expected caption<TAB>value")
        items.append((caption, value))
    if not items:
        sys.exit("no input")

    ec = EC[args.ec]
    # Smallest version that fits every value
    version = max(make_qr(v, None, ec, args.border).version for _, v in items)
    modules = 17 + 4 * version              # modules per side, without border
    total_modules = modules + 2 * args.border

    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    def layout(pitch):
        """Font, caption boxes, QR side and caption height for a module size in px."""
        if args.font_size:
            font = get_font(args.font_size)
        else:
            # largest size (capped at 4 modules tall) whose longest caption
            # fits within the QR code body (excluding the quiet zone)
            target = modules * pitch
            font = get_font(6)
            for size in range(int(4 * pitch), 5, -1):
                f = get_font(size)
                if max(measure.textbbox((0, 0), c, font=f)[2]
                       for c, _ in items) <= target:
                    font = f
                    break
        boxes = [measure.textbbox((0, 0), c, font=font) for c, _ in items]
        cap_h = max(b[3] - b[1] for b in boxes) + 4
        side = round(total_modules * pitch)  # QR image incl. quiet zone
        return font, boxes, side, cap_h

    if args.cell_height is not None:
        cell_pitch_h = round(args.cell_height / MM_PER_INCH * args.dpi)
        if cell_pitch_h <= pad:
            sys.exit("cell height must be larger than the padding")
        # largest module size (px, fractional) whose QR + caption + padding fits
        lo, hi = 0.0, cell_pitch_h / total_modules
        for _ in range(30):
            mid = (lo + hi) / 2
            _, _, side, cap_h = layout(mid)
            if side + cap_h + pad <= cell_pitch_h:
                lo = mid
            else:
                hi = mid
        pitch = lo
        if pitch < 1:
            sys.exit(f"cell height too small for a version-{version} QR code "
                     f"at {args.dpi} dpi")
        if pitch < 3:
            print(f"warning: only {pitch:.1f}px per module; consider a larger "
                  f"cell height or higher --dpi", file=sys.stderr)
    else:
        pitch = args.box_size
        cell_pitch_h = None

    font, boxes, side, cap_h = layout(pitch)
    images = [make_qr(v, version, ec, args.border)
              .make_image(fill_color="black", back_color="white")
              .convert("RGB").resize((side, side), Image.NEAREST)
              for _, v in items]

    content_h = side + cap_h
    cell_w = max(side, max(b[2] - b[0] for b in boxes)) + pad
    cell_h = cell_pitch_h or content_h + pad
    top = (cell_h - content_h) // 2          # centre content in the cell

    cols = min(args.wrap or len(items), len(items))
    rows = -(-len(items) // cols)
    img = Image.new("RGB", (cols * cell_w, rows * cell_h), "white")
    draw = ImageDraw.Draw(img)

    for i, ((caption, _), qimg, tb) in enumerate(zip(items, images, boxes)):
        r, c = divmod(i, cols)
        x = c * cell_w
        y = r * cell_h + top
        img.paste(qimg, (x + (cell_w - side) // 2, y))
        tw = tb[2] - tb[0]
        draw.text((x + (cell_w - tw) // 2 - tb[0], y + side - tb[1]),
                  caption, fill="black", font=font)

    img.save(sys.stdout.buffer, format="PNG", dpi=(args.dpi, args.dpi))


if __name__ == "__main__":
    main()
