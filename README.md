# S/PDIF switch 8x1 — eight coaxial inputs to one output, with relays and without a microcontroller

<p>
  <img alt="Status: designed, not built" src="https://img.shields.io/badge/status-designed%2C%20not%20built-orange">
  <a href="https://github.com/TechnikWeber/spdif-8x1-rca/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/TechnikWeber/spdif-8x1-rca?style=flat&color=yellow"></a>
  <a href="https://github.com/TechnikWeber/spdif-8x1-rca/actions/workflows/hardware.yml"><img alt="ERC and DRC" src="https://img.shields.io/github/actions/workflow/status/TechnikWeber/spdif-8x1-rca/hardware.yml?branch=main&label=ERC%20%2B%20DRC"></a>
  <img alt="KiCad 10" src="https://img.shields.io/badge/KiCad-10-blue">
  <img alt="S/PDIF coax, 75 Ohm" src="https://img.shields.io/badge/S%2FPDIF-coax%2C%2075%20%CE%A9-blue">
  <a href="#ordering-at-jlcpcb"><img alt="PCB: 2 $ each (5 pcs at JLCPCB, net)" src="https://img.shields.io/badge/PCB-2%20%24%20each%20%285%20pcs%2C%20net%29-blue"></a>
  <a href="#license"><img alt="License: CERN-OHL-P / MIT / CC BY" src="https://img.shields.io/badge/license-CERN--OHL--P%20%2F%20MIT%20%2F%20CC%20BY-green"></a>
  <a href="https://discord.gg/M7bQbTjmQw"><img alt="Join TechnikWeber on Discord" src="https://img.shields.io/badge/Discord-TechnikWeber-5865F2?logo=discord&amp;logoColor=white"></a>
</p>

<p>
  <a href="https://technikweber.github.io/spdif-8x1-rca/"><b>3D model</b></a> &nbsp;·&nbsp;
  <a href="#how-it-works"><b>How it works</b></a> &nbsp;·&nbsp;
  <a href="hardware/spdif-8x1-rca/spdif-8x1-rca-schematic.pdf"><b>Schematic</b></a> &nbsp;·&nbsp;
  <a href="hardware/spdif-8x1-rca/spdif-8x1-rca-assembly.pdf"><b>Assembly drawing</b></a> &nbsp;·&nbsp;
  <a href="hardware/spdif-8x1-rca/spdif-8x1-rca-bom.csv"><b>BOM</b></a> &nbsp;·&nbsp;
  <a href="hardware/fab/"><b>Gerbers and JLCPCB files</b></a> &nbsp;·&nbsp;
  <a href="#building-it"><b>Building it</b></a> &nbsp;·&nbsp;
  <a href="hardware/README.md"><b>Hardware details</b></a> &nbsp;·&nbsp;
  <a href="https://technikweber.github.io/2026/spdif-umschalter-8x1-mit-relais/"><b>Blog post (German)</b></a>
</p>

<br>

![The board in 3D from the front left: buttons and LEDs at the front, eight white relays, the RCA jacks at the back](docs/images/spdif-8x1-rca-3d.png)

*Rev 1.0 as fitted, from the front left: buttons and LEDs along the front edge, the eight relays in the middle, the
nine orange RCA jacks along the back edge, supply and logic on the left.*

**[→ Interactive 3D model](https://technikweber.github.io/spdif-8x1-rca/)**: turn the board in the browser, zoom in,
and hide the RCA jacks to see their footprints and the wire pads.

## What it does

- It switches one of eight coaxial S/PDIF sources (RCA, 75 Ω) to one output. A button on the front selects an
  input; the LED next to it shows the active one.
- Every input has its own relay. Only the selected input reaches the output, with its signal **and** its ground.
  The others are terminated with 75 Ω and stay isolated from each other, from the output and from the logic, so
  the switch makes no ground loops between the sources.
- Discrete 74HC logic: no microcontroller and no firmware. A coin cell (CR2032) keeps the selected input while
  the power is off, so the switch comes back on with it. Built without the cell, it can start at input 1 instead
  (solder jumper JP2).
- Either or both ways of control can be fitted: eight direct select buttons, or one NEXT button that steps
  1 → 2 → … → 8 → 1.
- 24 V DC from a plug-in supply (barrel jack 5.5/2.1 mm, centre positive), about 30 mA.
- Board 179.5 × 63 mm, two layers, all parts on the top except the holder of the coin cell, which sits on the
  bottom. JLCPCB can fit the SMD parts; the relays, jacks, buttons, LEDs and the holder are through-hole.
- Each jack can be a board-mounted RCA jack (Same Sky RCJ-047, orange: the usual colour of digital audio on coax) or
  a panel jack on a short coax cable, soldered to
  two pads (SIG, GND) between the jack and its relay.

## Status

Rev 1.0 is designed and routed in KiCad 10. ERC and DRC (with schematic parity) report nothing; the workflow
[hardware.yml](.github/workflows/hardware.yml) checks both on every change. **It has not been ordered or built
yet.** The footprints of the relay, the RCA jack and the coin cell holder were drawn from their datasheets, and
the rotations in the placement file for JLCPCB are the usual corrections, not yet checked on a real order: see
[Before ordering](#before-ordering).

## How it works

**Signal path.** Each input k has a relay Kk (Panasonic HB2E-DC24V, two changeover contacts). Operated, one contact
connects the inner conductor of the input to the output, the other its shield to the ground of the output.
Released, both contacts close through RTk, so the input sees 75 Ω between its inner conductor and its shield.
Only one relay is on at a time.

The lines from the jacks to the relays and on to the output are coplanar waveguides over ground (CPWG): 1.2 mm wide
with 1.5 mm gaps on 1.6 mm FR4, which gives 75 Ω with the εr of about 4.5 of JLCPCB's standard material.

**Control.** U1 (74HC148, priority encoder) turns a pressed direct select button into a three-bit code, which U2
(74HC161, counter) loads; the NEXT button makes U2 count on instead. U3 (74HC238, one of eight) switches one of its
outputs high: that lights the LED of the input and, through a transistor (MMBT3904, open collector), turns on its
relay. U4 (74HC14, Schmitt trigger) makes a debounced clock from every press, and a power-on reset during which no
relay is on. U2 and U3 run from the 5 V through a Schottky diode, or from a CR2032 coin cell while the power is off:
U2 keeps the selected input, and the reset holds its clock low until the clock has settled, so that switching on
does not step it on. Without a cell the switch starts with a random input, or with input 1 when the solder jumper
JP2 is changed over: then the reset clears U2. The 24 V come in through a diode against
reverse polarity; a 78L05 makes the 5 V of the logic.

**Isolation.** Every input has its own ground island around its jack, on both layers. The solder jumper JP1 can tie
the ground of the logic to the ground of the output; it is open by default. The four M3 mounting holes have no
copper.

![Copper of both layers: separate ground islands at the jacks along the top, the relays below them, the logic on the left and along the bottom](docs/images/spdif-8x1-rca-copper.png)

*Top copper (red) and bottom copper (blue, seen from above). The 75 Ω lines run from the jacks to the relays and on
to the output J9 at the right, over the output ground under the relays; the logic and its ground take the left and
the front.*

## The board

![The board in 3D from the back right: the row of nine RCA jacks along the back edge](docs/images/spdif-8x1-rca-3d-back.png)

*From the back right: eight inputs and the output (right) at a pitch of 15 mm, the barrel jack at the left end.*

![The board from above, without perspective](docs/images/spdif-8x1-rca-3d-top.png)

![The bottom of the board, seen from below: the coin cell holder at the right, the ground islands of the jacks and the control lines](docs/images/spdif-8x1-rca-3d-bottom.png)

*From above and from below. All parts are on the top except the holder of the coin cell, which sits on the bottom
under the supply; the wire pads SIG and GND sit between each jack and its relay. The silkscreen names the supply
(24 V DC, centre positive) and carries a title block in front of the buttons; the back carries the revision, the
address of this repository and the licence.*

![Page 1 of the assembly drawing: overview of the board with every reference](docs/images/spdif-8x1-rca-assembly.png)

*Page 1 of the [assembly drawing](hardware/spdif-8x1-rca/spdif-8x1-rca-assembly.pdf); pages 2 and 3 enlarge the
logic and one channel, page 4 is the bill of materials.*

## Building it

### Ordering at JLCPCB

1. **Board:** upload [`hardware/fab/spdif-8x1-rca-v1.0-gerbers.zip`](hardware/fab/spdif-8x1-rca-v1.0-gerbers.zip).
   2 layers, 1.6 mm FR4, 1 oz copper; surface finish and colour as you like. At 179.5 × 63 mm the board is larger
   than 100 × 100 mm and does not get the cheapest price.
2. **SMD assembly (optional):** upload
   [`spdif-8x1-rca-jlcpcb-bom.csv`](hardware/fab/spdif-8x1-rca-jlcpcb-bom.csv) and
   [`spdif-8x1-rca-jlcpcb-cpl.csv`](hardware/fab/spdif-8x1-rca-jlcpcb-cpl.csv), side "Top". Check the stock and the
   basic or extended status of the parts (extended parts cost a setup fee each).
3. **Through-hole parts**, to buy and solder yourself:
   - 8 × relay Panasonic HB2E-DC24V
   - 9 × RCA jack Same Sky RCJ-047 (orange; any jack of the series RCJ-04 fits), or panel jacks on coax cable
   - up to 9 × button Würth 431256031726 (WS-TATU, 6 × 6 mm, right angle, 260 gf), or the C&K PTS645VL31-2 LFS
   - 8 × LED 3 mm, mounted lying
   - 1 × barrel jack Würth 694106301002 (WR-DC, for plugs 5.5/2.1 mm)
   - 1 × coin cell holder Würth 79528211 (WA-BCPH), fitted on the bottom, and a CR2032 cell

The complete list is the [BOM](hardware/spdif-8x1-rca/spdif-8x1-rca-bom.csv), also on page 4 of the assembly drawing.

**Cost (December 2026):** five bare boards cost 10 $ at JLCPCB, plus 9 $ shipping with Global Standard Direct Line
and 9 $ customs for a delivery to Germany, 28 $ in all. One board thus costs 2 $ net, without shipping and taxes.

### Before ordering

- **Own footprints:** the relay HB2E, the RCA jack (series RCJ-04) and the holder of the coin cell were drawn from
  their datasheets and have not been tried with real parts; Würth's 3D model of the holder fits its footprint. Print
  [`spdif-8x1-rca-print-1to1.pdf`](hardware/spdif-8x1-rca/spdif-8x1-rca-print-1to1.pdf) at actual size (A4
  landscape) and hold a relay and a jack against it.
- **Rotations at JLCPCB:** the placement file carries the usual corrections from KiBot's table (SOIC +270°; SOT-23,
  SOT-89 and the electrolytic capacitor +180°). In JLCPCB's placement preview, check pin 1 of U1–U4, U10,
  Q1–Q8, D23 and D24 and the polarity of the other diodes and of C10.
- **Enclosure:** inside at least about 182 × 66 mm and 28 mm high: the relays stand 15.7 mm above the board and
  the holder of the coin cell 8.4 mm below it, so the board needs standoffs of at least 10 mm. The size was planned
  as about twice the enclosure of a bought 4x1 switch (95 × 47 × 15.5 mm), whose height is not enough here.
- **Coin cell:** while the power is off, U2, U3 and the leakage of D23 draw typically well under 1 µA from the
  CR2032 (the datasheets allow up to about 20 µA at room temperature). Without the cell, or after changing it while
  the power is off, the switch starts with a random input (or with input 1, see JP2); changed while the switch is
  on, the cell keeps the input.
- **Metal enclosure:** the sleeves of the jacks must not touch the back panel (holes larger than 8.3 mm, or
  insulated panel jacks); otherwise the enclosure joins the grounds of the inputs and the isolation is gone.
- **JP1:** leave it open, so that the logic stays isolated from the audio. Closed, it ties the ground of the logic
  to the ground of the output J9.
- **JP2** (next to U2): its pads 1 and 2 are joined by a thin copper trace (KEEP), so that U2 keeps the input on
  the coin cell. For a build without the cell, cut that trace and bridge the pads 2 and 3 with solder (IN1): the
  power-on reset then clears U2, and the switch starts at input 1. Always exactly one of the two: both would tie
  VBK to the reset, neither would leave /CLR of U2 open.
- **Front panel:** match the length of the button actuators and the position of the lying LEDs to the front panel.
  An actuator of the length H (from the contacts) ends H − 1.4 mm in front of the front edge: 1.75 mm with the
  431256031726. The WS-TATU also comes with H = 3.85, 5.85 and 8.35 mm (431256038726, 431256058726,
  431256083726), on the same holes.

## Repository layout

```
hardware/spdif-8x1-rca/   KiCad 10 project: schematic, board, schematic PDF, assembly drawing, 1:1 print, BOM
hardware/lib/             own symbol (HB2E), footprints (HB2E, RCA jack or cable, coin cell holder), 3D models
hardware/fab/             Gerbers (zip) and the BOM and placement files for JLCPCB
hardware/tools/           the Python scripts that generate all of the above — MIT
docs/images/              the pictures of this README
web/                      GitHub Pages: the 3D view of the board (three.js), published by .github/workflows/pages.yml
```

## Regenerating

The schematic, the board and every file made from them are generated by the scripts in
[`hardware/tools/`](hardware/tools/), with the Python of KiCad 10; `design.py` holds the parts, nets and geometry.
On Windows with KiCad 10.0.8:

```powershell
cd hardware\tools
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
& $py gen_libs.py     # own symbol, footprints and 3D models
& $py gen_sch.py      # schematic, with a netlist check against design.py
& $py gen_pcb.py      # placement, routing, zones
& $py export.py       # Gerbers, BOM and CPL, schematic PDF, assembly drawing, 1:1 print
& $py images.py       # pictures in docs/images
& $py export3d.py     # models of the 3D view in web/models
```

`gen_sch.py` and `gen_pcb.py` overwrite the schematic and the board: after editing them by hand in KiCad, do not run
them again. More in [hardware/README.md](hardware/README.md).

## Sources

- Panasonic HB relays, datasheet: https://www.komponenten.es.aau.dk/fileadmin/komponenten/Data_Sheet/Generelle/RELAY2.pdf
- Same Sky RCJ-04 RCA jacks, datasheet: https://www.sameskydevices.com/product/resource/rcj-04.pdf; RCJ-047
  (orange) at LCSC: C4992210
- Würth WA-BCPH 79528211 coin cell holder, datasheet: https://www.we-online.com/components/products/datasheet/79528211.pdf
- Rotation corrections for JLCPCB: `DEFAULT_ROTATIONS` in KiBot,
  https://github.com/INTI-CMNB/KiBot/blob/master/kibot/misc.py
- The LCSC numbers of all SMD parts are in the [BOM](hardware/spdif-8x1-rca/spdif-8x1-rca-bom.csv).

## Contributing

The board has not been built yet. Reports from building it are worth more right now than changes: open an issue.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

- Hardware (`hardware/`, except `hardware/tools/`): [CERN-OHL-P-2.0](hardware/LICENSE)
- Scripts (`hardware/tools/`) and the 3D view (`web/`): [MIT](LICENSE)
- Documents, figures and this README: [CC BY 4.0](docs/LICENSE)
- [three.js](https://threejs.org/) in [`web/lib/three/`](web/lib/three/), which the 3D view uses: © the three.js
  authors, [MIT](web/lib/three/LICENSE)
- The STEP models of the barrel jack and of the coin cell holder in
  [`hardware/lib/spdif-8x1-rca.3dshapes/`](hardware/lib/spdif-8x1-rca.3dshapes/) come from
  [Würth Elektronik](https://www.we-online.com) and are included with Würth's permission. They stay Würth's: the
  licences above do not cover them.

## Disclaimer

The S/PDIF switch 8x1 has not been built or measured yet: ERC and DRC check the files, not a working board. Build
and use it at your own risk.
