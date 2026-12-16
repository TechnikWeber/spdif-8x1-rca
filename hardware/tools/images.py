"""Pictures of the board in docs/images, from the board file.

    python images.py            # with KiCad's Python, after gen_pcb.py

- spdif-8x1-rca-3d.png: as fitted, slanted from the front, the RCA jacks at the back (the picture of the README);
- spdif-8x1-rca-3d-back.png: the same from the back, onto the row of jacks;
- spdif-8x1-rca-3d-top.png and spdif-8x1-rca-3d-bottom.png: from above and from below, without perspective;
- spdif-8x1-rca-copper.png: both copper layers, each seen from above.

The 3D pictures come from kicad-cli's raytracer on a transparent background with a floor (a soft shadow, taken out
of the view from below), cropped to the board and scaled to WIDTH. The copper layers are drawn here with pcbnew and PIL, oversampled by OVER: zones,
tracks, pads, vias, holes and the outline.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402
import design as D  # noqa: E402
from assembly import font  # noqa: E402
from pcbkit import poly_points, TOMM, MM  # noqa: E402

WIDTH = 1600                # px of the pictures
OVER = 4                    # oversampling of the copper layers
SLANT = ['--side', 'top', '--rotate', '-40,0,10', '--perspective', '--zoom', '1.3']
TOP = ['--side', 'top', '--zoom', '1.7']
BACK = ['--side', 'top', '--rotate', '-40,0,190', '--perspective', '--zoom', '1.2']    # room for the shadow of BT1
BOTTOM = ['--side', 'bottom', '--zoom', '1.7']
VIEWS = {'3d.png': (SLANT, (2800, 1600)), '3d-back.png': (BACK, (2800, 1600)), '3d-top.png': (TOP, (2800, 1100)),
         '3d-bottom.png': (BOTTOM + ['--solid'], (2800, 1100))}        # no shadow: it would lie behind the board
BG = (0, 16, 35)            # KiCad's dark background
EDGE = (208, 210, 205)
COPPER = {pcbnew.F_Cu: ((200, 52, 52), (128, 38, 44), 'Top copper (F.Cu)'),
          pcbnew.B_Cu: ((77, 127, 196), (44, 74, 124), 'Bottom copper (B.Cu), seen from above')}


def rel(p):
    return os.path.relpath(p, D.REPO).replace(os.sep, '/')


# ---------------------------------------------------------------------------------------------------- 3D views
def kicad_render(camera, size):
    """The render of kicad-cli on a transparent background."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / 'raw.png'
        subprocess.run([D.kicad_cli(), 'pcb', 'render', *camera, '--quality', 'high', '--floor',
                        '--background', 'transparent', '--width', str(size[0]), '--height', str(size[1]),
                        '-o', str(raw), str(D.PCB_FILE)], check=True, capture_output=True)
        with Image.open(raw) as im:
            return im.convert('RGBA')


def solid(im):
    """Only the opaque pixels and a seam of 2 px around them: the shadow taken out."""
    a = im.getchannel('A')
    near = a.point(lambda v: 255 if v == 255 else 0).filter(ImageFilter.MaxFilter(5))
    im.putalpha(ImageChops.multiply(a, near))
    return im


def render(name, camera, size):
    """Cropped to the board with its soft shadow (8 px around) and scaled to WIDTH; '--solid' in camera takes the
    shadow out."""
    im = kicad_render([c for c in camera if c != '--solid'], size)
    if '--solid' in camera:
        im = solid(im)
    x0, y0, x1, y1 = im.getchannel('A').point(lambda a: 255 if a > 6 else 0).getbbox()
    if x0 == 0 or y0 == 0 or x1 == im.width or y1 == im.height:
        print(f'warning: {name}: the shadow touches the frame, lower --zoom')
    im = im.crop((max(x0 - 8, 0), max(y0 - 8, 0), min(x1 + 8, im.width), min(y1 + 8, im.height)))
    im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
    path = D.IMG_DIR / f'{D.PROJECT}-{name}'
    im.save(path, optimize=True)
    print(f'{rel(path)}: {im.width} x {im.height}')


# ------------------------------------------------------------------------------------------------- copper layers
def copper_layer(board, layer, scale, box):
    """One copper layer on BG, oversampled: zones darker than tracks and pads, holes in BG."""
    x0, y0, x1, y1 = box
    w, h = round((x1 - x0) * scale), round((y1 - y0) * scale)
    img = Image.new('RGB', (w, h), BG)
    d = ImageDraw.Draw(img)
    bright, dark, _ = COPPER[layer]

    def P(x, y):
        return ((x - x0) * scale, (y - y0) * scale)

    def fill(sps, colour):
        for pts, holes in poly_points(sps):
            mask = Image.new('L', (w, h), 0)
            m = ImageDraw.Draw(mask)
            m.polygon([P(*q) for q in pts], fill=255)
            for hole in holes:
                m.polygon([P(*q) for q in hole], fill=0)
            img.paste(colour, mask=mask)

    for z in board.Zones():
        if not z.GetIsRuleArea() and z.IsOnLayer(layer):
            fill(z.GetFilledPolysList(layer), dark)
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != layer:
            continue
        a, b = t.GetStart(), t.GetEnd()
        r = TOMM(t.GetWidth()) / 2 * scale
        pa, pb = P(TOMM(a.x), TOMM(a.y)), P(TOMM(b.x), TOMM(b.y))
        d.line([pa, pb], fill=bright, width=max(1, round(2 * r)))
        for cx, cy in (pa, pb):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bright)
    holes = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.IsOnLayer(layer):
                sps = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(sps, layer, 0, MM(0.005), pcbnew.ERROR_INSIDE)
                fill(sps, bright)
            if p.HasHole():
                sps = pcbnew.SHAPE_POLY_SET()
                p.TransformHoleToPolygon(sps, 0, MM(0.005), pcbnew.ERROR_INSIDE)
                holes.append(sps)
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            cx, cy = P(TOMM(q.x), TOMM(q.y))
            r = TOMM(t.GetWidth(layer)) / 2 * scale
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=bright)
            r = TOMM(t.GetDrillValue()) / 2 * scale
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BG)
    for sps in holes:
        fill(sps, BG)
    for g in board.GetDrawings():
        if g.GetLayer() == pcbnew.Edge_Cuts:
            a, b = g.GetStart(), g.GetEnd()
            d.line([P(TOMM(a.x), TOMM(a.y)), P(TOMM(b.x), TOMM(b.y))], fill=EDGE, width=round(0.25 * scale))
    return img


def copper(board):
    bb = board.GetBoardEdgesBoundingBox()
    m = 1.5
    box = (TOMM(bb.GetLeft()) - m, TOMM(bb.GetTop()) - m, TOMM(bb.GetRight()) + m, TOMM(bb.GetBottom()) + m)
    scale = WIDTH / (box[2] - box[0])
    label_h, gap = 64, 26
    panels = []
    for layer in COPPER:
        big = copper_layer(board, layer, scale * OVER, box)
        panels.append(big.resize((WIDTH, round(big.height / OVER)), Image.LANCZOS))
    out = Image.new('RGB', (WIDTH, sum(label_h + p.height for p in panels) + gap), BG)
    d = ImageDraw.Draw(out)
    y = 0
    for layer, p in zip(COPPER, panels):
        d.text((20, y + 16), COPPER[layer][2], font=font(34, True), fill=(235, 235, 235))
        out.paste(p, (0, y + label_h))
        y += label_h + p.height + gap
    path = D.IMG_DIR / f'{D.PROJECT}-copper.png'
    out.save(path, optimize=True)
    print(f'{rel(path)}: {out.width} x {out.height}')


if __name__ == '__main__':
    D.IMG_DIR.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for name, (camera, size) in VIEWS.items():
        if not only or name in only:
            render(name, camera, size)
    if not only or 'copper' in only:
        copper(pcbnew.LoadBoard(str(D.PCB_FILE)))
