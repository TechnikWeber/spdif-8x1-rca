"""Production files for JLCPCB, the bill of materials and the documents, from the board and the schematic.

    python export.py            # with KiCad's Python, after gen_sch.py and gen_pcb.py

hardware/fab/
  gerbers/                          Gerber and drill files
  spdif-8x1-rca-v1.0-gerbers.zip    the same in one zip, to upload
  spdif-8x1-rca-jlcpcb-bom.csv      BOM of the SMD assembly (LCSC part numbers)
  spdif-8x1-rca-jlcpcb-cpl.csv      positions of the SMD parts (top side)
hardware/spdif-8x1-rca/
  spdif-8x1-rca-schematic.pdf       the schematic
  spdif-8x1-rca-assembly.pdf        assembly drawing, 4 pages (assembly.py)
  spdif-8x1-rca-print-1to1.pdf      the parts' outlines at 1:1, to hold parts and the enclosure against
  spdif-8x1-rca-bom.csv             every part, SMD and through-hole
docs/images/spdif-8x1-rca-assembly.png   page 1 of the assembly drawing, for the README
"""
import collections
import csv
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew  # noqa: E402
import design as D  # noqa: E402
import assembly  # noqa: E402

PCB = str(D.PCB_FILE)
SCH = str(D.SCH_FILE)
FAB = str(D.FAB_DIR)
BOARD = str(D.BOARD_DIR)
NAME = D.PROJECT
COMP = {c['ref']: c for c in D.COMPONENTS}

# JLCPCB's rotation by package: angle at JLC = angle in KiCad + correction (top side only).
# Source: KiBot DEFAULT_ROTATIONS (kibot/misc.py). Check them in JLC's placement preview.
JLC_ROT = [(r'^SOIC-', 270), (r'^SOT-23', 180), (r'^SOT-89', 180), (r'^CP_Elec_', 180)]


def jlc_rotation(footprint, rot):
    for pat, corr in JLC_ROT:
        if re.match(pat, footprint):
            return (rot + corr) % 360
    return rot % 360


def function_text(qs):
    """What the parts of one line of the BOM do, from all their descriptions."""
    out = []
    for q in qs:
        t = re.sub(r'([Ii]nput) \d+', r'\1 1-8', q['desc'])
        if t not in out:
            out.append(t)
    return ' / '.join(out)


def run(*args):
    r = subprocess.run([D.kicad_cli(), *args], capture_output=True, text=True, encoding='utf8', errors='replace')
    if r.returncode != 0:
        raise RuntimeError(f'kicad-cli {" ".join(args[:3])}: {r.stdout}\n{r.stderr}')
    return r.stdout


def natural(ref):
    head = ref.rstrip('0123456789')
    return (head, int(ref[len(head):] or 0))


def gerbers():
    gdir = os.path.join(FAB, 'gerbers')
    if os.path.isdir(gdir):
        shutil.rmtree(gdir)
    os.makedirs(gdir)
    run('pcb', 'export', 'gerbers', '--layers',
        'F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts',
        '--subtract-soldermask', '--check-zones', '-o', gdir + '/', PCB)
    run('pcb', 'export', 'drill', '--format', 'excellon', '--excellon-units', 'mm',
        '--excellon-zeros-format', 'decimal', '--excellon-oval-format', 'alternate',
        '--excellon-separate-th', '-o', gdir + '/', PCB)
    for f in os.listdir(FAB):                       # the zip of an earlier revision
        if f.startswith(NAME) and f.endswith('-gerbers.zip'):
            os.remove(os.path.join(FAB, f))
    zpath = os.path.join(FAB, f'{NAME}-v{D.REVISION}-gerbers.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)
    return zpath, sorted(os.listdir(gdir))


def parts():
    """The parts on the board, sorted by reference, SMD or through-hole."""
    board = pcbnew.LoadBoard(PCB)
    out = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        attr = fp.GetAttributes()
        if attr & pcbnew.FP_EXCLUDE_FROM_BOM:
            continue
        c = COMP[ref]
        p = fp.GetPosition()
        out.append(dict(ref=ref, value=c['value'], footprint=str(fp.GetFPID().GetLibItemName()),
                        mpn=c.get('mpn', ''), lcsc=c.get('lcsc', ''), desc=c.get('desc', ''),
                        smd=bool(attr & pcbnew.FP_SMD) and not (attr & pcbnew.FP_EXCLUDE_FROM_POS_FILES),
                        x=pcbnew.ToMM(p.x), y=pcbnew.ToMM(p.y), rot=fp.GetOrientationDegrees() % 360))
    return sorted(out, key=lambda q: natural(q['ref']))


def boms(items):
    # JLCPCB: the SMD parts only, all on the top side
    groups = collections.OrderedDict()
    for q in items:
        if q['smd']:
            groups.setdefault((q['value'], q['footprint'], q['lcsc']), []).append(q['ref'])
    p1 = os.path.join(FAB, f'{NAME}-jlcpcb-bom.csv')
    with open(p1, 'w', newline='', encoding='utf8') as fh:
        w = csv.writer(fh)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (val, fpn, lcsc), refs in groups.items():
            w.writerow([val, ','.join(refs), fpn, lcsc])
    p2 = os.path.join(FAB, f'{NAME}-jlcpcb-cpl.csv')
    with open(p2, 'w', newline='', encoding='utf8') as fh:
        w = csv.writer(fh)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for q in items:
            if q['smd']:
                w.writerow([q['ref'], f"{q['x']:.4f}mm", f"{-q['y']:.4f}mm", 'Top',
                            f"{jlc_rotation(q['footprint'], q['rot']):.1f}"])
    # every part
    groups = collections.OrderedDict()
    for q in items:
        key = (q['value'], q['footprint'], q['mpn'], q['lcsc'], q['smd'])
        groups.setdefault(key, []).append(q)
    p3 = os.path.join(BOARD, f'{NAME}-bom.csv')
    with open(p3, 'w', newline='', encoding='utf8') as fh:
        w = csv.writer(fh)
        w.writerow(['Item', 'Qty', 'References', 'Value', 'Footprint', 'Part / maker no.', 'LCSC', 'Mounting',
                    'Function'])
        for n, ((val, fpn, mpn, lcsc, smd), qs) in enumerate(groups.items(), 1):
            w.writerow([n, len(qs), ', '.join(q['ref'] for q in qs), val, fpn, mpn, lcsc,
                        'SMD' if smd else 'THT', function_text(qs)])
    return p1, p2, p3, sum(1 for q in items if q['smd']), sum(1 for q in items if not q['smd'])


def docs():
    run('sch', 'export', 'pdf', '-o', os.path.join(BOARD, f'{NAME}-schematic.pdf'), SCH)
    pages = assembly.build(PCB, os.path.join(BOARD, f'{NAME}-assembly.pdf'))
    D.IMG_DIR.mkdir(parents=True, exist_ok=True)
    first = pages[0].convert('RGB')
    first.resize((1600, round(first.height * 1600 / first.width)), assembly.Image.LANCZOS).save(
        D.IMG_DIR / f'{NAME}-assembly.png', optimize=True)
    # Print at 1:1 (pads sketched, holes at their real size) to hold the parts against, with the outline of the
    # coin cell holder on the bottom (B.Fab). KiCad centres the board only at a scale other than 1, hence 0.99999
    # (2 um over 180 mm).
    run('pcb', 'export', 'pdf', '--layers', 'F.Fab,B.Fab,Edge.Cuts', '--mode-single', '--scale', '0.99999', '--sp', '--ev',
        '--black-and-white', '--drill-shape-opt', '2', '--include-border-title',
        '-o', os.path.join(BOARD, f'{NAME}-print-1to1.pdf'), PCB)


def rel(p):
    return os.path.relpath(p, D.REPO).replace(os.sep, '/')


if __name__ == '__main__':
    os.makedirs(FAB, exist_ok=True)
    z, files = gerbers()
    print('Gerber:', rel(z), '-', len(files), 'files:', ', '.join(files))
    p1, p2, p3, n_smd, n_tht = boms(parts())
    print(f'BOM/CPL: {n_smd} SMD parts, {n_tht} through-hole parts ->', ', '.join(rel(p) for p in (p1, p2, p3)))
    docs()
    print('documents in', rel(BOARD), 'and', rel(D.IMG_DIR))
