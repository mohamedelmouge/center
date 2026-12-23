#!/usr/bin/env python3
"""Render the center's own student cards and turn them into camera-like frames.

The barcodes come from barcode/code128.py - the same function the web portal uses
to print a student card - so the decoder tests read the real card rather than a
re-implementation of it. Each frame is written as a `.gray` file: the first line
is "WIDTH HEIGHT", the rest is one luminance byte per pixel, which is exactly
what ScanActivity hands to CardDecoder.

    python3 manager-app/test/make_cards.py build/test-cards
"""
import os
import random
import re
import sys
import types

from PIL import Image, ImageDraw, ImageFilter

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load_barcode_module():
    """Import center/barcode.py without Django: it only needs escape/mark_safe."""
    html = types.ModuleType('django.utils.html')
    html.escape = lambda value: value
    safestring = types.ModuleType('django.utils.safestring')
    safestring.mark_safe = lambda value: value
    utils = types.ModuleType('django.utils')
    utils.html = html
    utils.safestring = safestring
    django = types.ModuleType('django')
    django.utils = utils
    sys.modules.update({
        'django': django,
        'django.utils': utils,
        'django.utils.html': html,
        'django.utils.safestring': safestring,
    })
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    # After the split the code lives in the barcode app, not in center/barcode.py.
    from barcode import code128
    return code128


def card_image(svg, scale=1.0):
    """Rasterise the SVG the portal prints: white paper, dark bars.

    Drawn at 8x and reduced, so bar edges are soft the way a printed card or a
    photograph of one is - not the hard pixel steps of a 1:1 bitmap.
    """
    box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    over = 8
    width = max(1, int(round(float(box.group(1)) * scale * over)))
    height = max(1, int(round(float(box.group(2)) * scale * over)))
    image = Image.new('L', (width, height), 255)
    draw = ImageDraw.Draw(image)
    for x, w, h in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="([\d.]+)"', svg):
        left = float(x) * scale * over
        draw.rectangle(
            [int(round(left)), 0,
             int(round(left + float(w) * scale * over)) - 1,
             int(round(float(h) * scale * over)) - 1],
            fill=16)
    return image.resize((max(1, int(round(float(box.group(1)) * scale))),
                         max(1, int(round(float(box.group(2)) * scale)))),
                        Image.LANCZOS)


def photograph(card, size=(720, 1280), blur=1.1, noise=14, seed=7, shift=0):
    """A card seen by a phone: portrait frame, barcode sideways, soft, grainy."""
    random.seed(seed)
    frame = Image.new('L', size, 148)
    turned = card.rotate(90, expand=True)
    scale = min((size[0] - 40) / turned.width, (size[1] - 120) / turned.height, 1.0)
    if scale < 1.0:
        turned = turned.resize((max(1, int(turned.width * scale)), max(1, int(turned.height * scale))),
                               Image.BILINEAR)
    frame.paste(turned, ((size[0] - turned.width) // 2 + shift,
                         (size[1] - turned.height) // 2))
    frame = frame.filter(ImageFilter.GaussianBlur(radius=blur))
    pixels = bytearray(frame.tobytes())
    for index in range(len(pixels)):
        pixels[index] = max(0, min(255, pixels[index] + random.randint(-noise, noise)))
    return Image.frombytes('L', size, bytes(pixels))


def write_gray(image, path):
    with open(path, 'wb') as handle:
        handle.write(("%d %d\n" % (image.width, image.height)).encode('ascii'))
        handle.write(image.tobytes())


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'build', 'test-cards')
    os.makedirs(target, exist_ok=True)
    barcode = _load_barcode_module()

    codes = ['1001', '1002', '1014', '10014', 'S-1002']
    made = []
    for code in codes:
        svg = barcode.barcode_svg(code)
        plain = card_image(svg, scale=1.0)          # as printed, 1.6 px per module
        big = card_image(svg, scale=3.0)            # held close
        small = card_image(svg, scale=0.75)         # printed small: 1.2 px per module
        # What the phone actually sees: the card a hand's length away, filling a
        # good part of the frame, soft and grainy.
        photo = photograph(card_image(svg, scale=2.2))
        # Deliberately hard: card across the room, and a very soft, grainy frame.
        far = photograph(card_image(svg, scale=0.9), blur=1.4, seed=5)
        blurry = photograph(card_image(svg, scale=2.2), blur=2.6, noise=26, seed=11, shift=60)

        # Exactly what ScanActivity hands the decoder: a sensor frame at the size
        # the app asks the camera for, card sideways, as the phone sees it.
        sensor = photograph(card_image(svg, scale=2.2), size=(1280, 960))
        # The preview shows the whole frame, so the card is not always in the middle:
        # one a third of the way down, one right against the edge.
        # (a steady hand for these two: what is being tested is the position in the
        # frame, not how soft the picture is - the soft cases above cover that)
        offset = photograph(card_image(svg, scale=2.2), size=(1280, 960), shift=300,
                            blur=0.9, noise=8)
        edge = photograph(card_image(svg, scale=2.2), size=(1280, 960), shift=420,
                          blur=0.9, noise=8)

        for name, image in (('plain', plain), ('big', big), ('small', small),
                            ('photo', photo), ('far', far), ('blurry', blurry),
                            ('phone', sensor), ('offset', offset), ('edge', edge)):
            path = os.path.join(target, '%s_%s.gray' % (code, name))
            write_gray(image, path)
            made.append((os.path.basename(path), image.size))

    for name, size in made:
        print('%-28s %dx%d' % (name, size[0], size[1]))
    print('%d frames written to %s' % (len(made), target))


if __name__ == '__main__':
    main()
