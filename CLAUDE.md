# Notes for Claude Code

S/PDIF switch 8x1: eight coaxial S/PDIF inputs (RCA, 75 Ohm) on one output, switched by HB2E relays, without a
microcontroller. The owner writes in German; answer in German.

## Rules from the owner

- **Ask before changing** anything that was not approved. Give proposals and review findings as numbered items;
  the owner approves them one by one.
- **Languages:** everything in the repository is English: the documentation (README.md, hardware/README.md), code,
  comments and figures. German is only in the owner's blog post.
- **Names:** 8x1 means eight inputs to one output (the owner's bought switch with four inputs is a 4x1).
- **Privacy:** never put the owner's name or e-mail address into requests to outside services.
- **Git:** commit or push only when asked. Commit with the identity of the earlier commits
  (`git log -1 --format='%an <%ae>'`), passed with `git -c user.name=… -c user.email=…`, without changing the
  global git config.

## Hardware workflow

- **The scripts in `hardware/tools/` are the source**; the KiCad files are generated:
  `design.py` (parts, nets, geometry, paths), `gen_libs.py` (own symbol and footprints in `hardware/lib/`, with the
  3D models of `models3d.py`), `gen_sch.py` (schematic and a netlist check against design.py), `gen_pcb.py`
  (placement, routing with `router.py`/`autoroute.py`, zones), `export.py` (Gerbers, BOM/CPL, PDFs), `assembly.py`
  (assembly drawing), `images.py` (pictures in `docs/images/`), `export3d.py` (models of the 3D view in `web/`).
- `gen_sch.py` and `gen_pcb.py` overwrite the schematic and the board. If the owner starts editing in KiCad, the
  KiCad files become the source: ask before running them again.
- Windows, KiCad 10.0.8, in `hardware\tools`:

  ```powershell
  $py = "C:\Program Files\KiCad\10.0\bin\python.exe"
  & $py gen_libs.py; & $py gen_sch.py; & $py gen_pcb.py; & $py export.py; & $py images.py; & $py export3d.py
  ```

- Checks after every change: ERC with `--severity-all` and DRC with `--schematic-parity --severity-all` must stay
  at 0 (the workflow hardware.yml runs both).
- `web/models/` is committed: the `kicad/kicad` container image has no 3D models, so the workflow pages.yml only
  publishes `web/`. Run `export3d.py` after every change of the board and commit its output with it.
- KiCad's raytracer is not deterministic: every run of `images.py` changes the pixels of every picture a little, so
  commit only the pictures whose view has changed (`images.py 3d.png copper` renders single ones).
- `gen_libs.py`, `gen_sch.py` and `gen_pcb.py` write the same files while their sources stay the same (fixed UUIDs,
  a fixed seed for KiCad's, the date of the revision: `DATE` in design.py changes with `REVISION`). The Gerbers and
  PDFs of `export.py` then differ only in the dates of their creation: leave those out of a commit.
- Never run `convert` in Git Bash on Windows (it is the FAT-to-NTFS tool of Windows); scale pictures with PIL.
- The price in the README's PCB badge and the cost under "Ordering at JLCPCB" are kept by hand: change them together.
