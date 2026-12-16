"""The design in one place: parts, nets, placement on the board, and the paths of the repository.

Board coordinates in mm, KiCad convention (y down). The back edge with the RCA jacks lies at y = 0, the front edge
with the LEDs and buttons at y = BOARD_H. Where the symbols sit in the schematic is set in gen_sch.py.
"""
import os
import shutil
import uuid
from pathlib import Path

PROJECT = 'spdif-8x1-rca'
TITLE = 'S/PDIF switch 8x1 (coax, 75 Ohm)'
REVISION = '1.0'
DATE = '2026-12-16'                  # of the revision (title blocks, assembly drawing): change it with REVISION
REPO_URL = 'https://github.com/TechnikWeber/spdif-8x1-rca'      # also on the back of the board
LICENSE = 'CERN-OHL-P-2.0'           # of the hardware (hardware/LICENSE), on the back with REPO_URL
NS = uuid.UUID('6b1f3c1e-8a52-4b7e-9a7e-5d1c0f2a1b00')

# ---------------------------------------------------------------- files
HW = Path(__file__).resolve().parents[1]            # hardware/
REPO = HW.parent
BOARD_DIR = HW / PROJECT                            # the KiCad project
LIB_DIR = HW / 'lib'
PRETTY = LIB_DIR / (PROJECT + '.pretty')
SYMLIB = LIB_DIR / (PROJECT + '.kicad_sym')
SHAPES = LIB_DIR / (PROJECT + '.3dshapes')
FAB_DIR = HW / 'fab'
IMG_DIR = REPO / 'docs' / 'images'
PCB_FILE = BOARD_DIR / (PROJECT + '.kicad_pcb')
SCH_FILE = BOARD_DIR / (PROJECT + '.kicad_sch')


def kicad_cli():
    """kicad-cli: $KICAD_CLI, else the one on the PATH, else the default place on Windows."""
    for c in (os.environ.get('KICAD_CLI'), shutil.which('kicad-cli'),
              r'C:/Program Files/KiCad/10.0/bin/kicad-cli.exe'):
        if c and os.path.exists(c):
            return c
    raise SystemExit('kicad-cli not found: set KICAD_CLI')


def _kicad_lib(var, sub):
    for c in (os.environ.get(var), rf'C:/Program Files/KiCad/10.0/share/kicad/{sub}',
              f'/usr/share/kicad/{sub}', f'/usr/local/share/kicad/{sub}'):
        if c and os.path.isdir(c):
            return c
    raise SystemExit(f'KiCad {sub} not found: set {var}')


def kicad_symbols():
    """The KiCad symbol library: $KICAD10_SYMBOL_DIR, else the usual places on Windows and Linux."""
    return _kicad_lib('KICAD10_SYMBOL_DIR', 'symbols')


def kicad_footprints():
    """The KiCad footprint library: $KICAD10_FOOTPRINT_DIR, else the usual places on Windows and Linux."""
    return _kicad_lib('KICAD10_FOOTPRINT_DIR', 'footprints')


def uid(key):
    return str(uuid.uuid5(NS, key))


def g(v):
    """Rounded to the schematic grid of 1.27 mm."""
    return round(v / 1.27) * 1.27


# ---------------------------------------------------------------- geometry
N_CH = 8
PITCH = 15.0                      # pitch of the jacks and relays, centre to centre
X1 = 52.0                         # channel 1
XCH = [X1 + PITCH * i for i in range(N_CH)]
X_OUT = X1 + PITCH * N_CH         # output jack (position 9)
BOARD_W = X_OUT + 7.5             # 179.5
BOARD_H = 63.0

Y_REL = 28.0                      # centre of the relays (turned by 180 degrees)
Y_COM = Y_REL - 8.89              # 19.11  common pins (8/9)
Y_COIL = Y_REL + 3.81             # 31.81  coil (14/3)
Y_NO = Y_REL + 6.35               # 34.35  NO (15/2)
Y_NC = Y_REL + 8.89               # 36.89  NC (16/1)
Y_BUS = 26.5                      # output bus (75 Ohm) below the relays
Y_24V = 40.2                      # +24 V rail (bottom side)
Y_CH0 = 48.5                      # first line of the logic channel (bottom side)
CH_P = 0.55                       # pitch of the logic channel
Y_LED = 59.0
Y_SW = 61.6
X_CH_START = 44.0                 # left end of the logic channel

W_RF = 1.2                        # 75 Ohm (CPWG, gap 1.5 mm, h = 1.53 mm, er = 4.5)
GAP_RF = 1.5


def ych_y(k):           # line Y (decoder -> channel k), k = 1..8
    return Y_CH0 + CH_P * (k - 1)


def ych_i(k):           # line I (button k -> encoder)
    return Y_CH0 + CH_P * (16 - k)


# ---------------------------------------------------------------- parts
LIB = PROJECT                     # nickname of the project libraries
FP_R = 'Resistor_SMD:R_0805_2012Metric'
FP_C = 'Capacitor_SMD:C_0805_2012Metric'
FP_SOIC16 = 'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm'
FP_SOIC14 = 'Package_SO:SOIC-14_3.9x8.7mm_P1.27mm'
FP_SW = 'Button_Switch_THT:SW_Tactile_SPST_Angled_PTS645Vx31-2LFS'   # fits the Würth WS-TATU too
SW_MPN = 'Würth 431256031726 (WS-TATU 6 x 6 mm, right angle, 260 gf; or C&K PTS645VL31-2 LFS)'
FP_LED = 'LED_THT:LED_D3.0mm_Horizontal_O1.27mm_Z2.0mm'
FP_RCA = LIB + ':RCA_RCJ-04x_or_Wire'
RCA_MPN = 'Same Sky RCJ-047, orange (or an insulated panel jack on wires)'

COMPONENTS = []


def add(ref, value, symbol, footprint, pins, pcb, **kw):
    """pins: pin number -> net (None = not connected); pcb: (x, y, rotation), or None (placed in gen_pcb.py)."""
    c = dict(ref=ref, value=value, symbol=symbol, footprint=footprint, pins=pins, pcb=pcb, uuid=uid('sym-' + ref))
    c.update(kw)
    COMPONENTS.append(c)
    return c


# ---- channels -------------------------------------------------------------
for i in range(N_CH):
    k = i + 1
    X = XCH[i]
    add(f'J{k}', 'RCJ-047 / wire', 'Connector:Conn_Coaxial', FP_RCA,
        {'1': f'/IN{k}', '2': f'/SH{k}'}, (X, 0.0, 0),
        mpn=RCA_MPN, lcsc='C4992210', desc=f'Input {k} (S/PDIF coax, 75 Ohm)')
    add(f'K{k}', 'HB2E-DC24V', LIB + ':HB2E', LIB + ':Relay_DPDT_Panasonic_HB2E',
        {'9': f'/IN{k}', '15': '/OUT', '16': f'/T{k}',
         '8': f'/SH{k}', '2': '/GND_OUT', '1': f'/TS{k}',
         '14': f'/COL{k}', '3': '+24V'},
        (X, Y_REL, 180), mpn='Panasonic HB2E-DC24V', lcsc='',
        desc='Relay 2 Form C: pole B signal, pole A shield')
    add(f'RT{k}', '75R', 'Device:R', FP_R, {'1': f'/T{k}', '2': f'/TS{k}'},
        (X, 40.0, 0), mpn='0805 75R 1%', lcsc='C17949', desc='75 Ohm termination (relay released)')
    add(f'D{k}', '1N4148W', 'Diode:1N4148W', 'Diode_SMD:D_SOD-123',
        {'1': '+24V', '2': f'/COL{k}'}, (X - 4.35, 41.7, 180),
        mpn='1N4148W', lcsc='C81598', desc='Flyback diode')
    add(f'Q{k}', 'MMBT3904', 'Transistor_BJT:MMBT3904', 'Package_TO_SOT_SMD:SOT-23',
        {'1': f'/B{k}', '2': 'GND', '3': f'/COL{k}'}, (X - 4.0, 44.8, 180),
        mpn='MMBT3904', lcsc='C20526', desc='Relay driver (open collector)')
    add(f'RBE{k}', '100k', 'Device:R', FP_R, {'1': f'/B{k}', '2': 'GND'},
        (X - 1.0, 44.8, 90), mpn='0805 100k 1%', lcsc='C17407', desc='Base pull-down')
    add(f'RB{k}', '4k7', 'Device:R', FP_R, {'1': f'/Y{k}', '2': f'/B{k}'},
        (X + 1.0, 46.6, 90), mpn='0805 4k7 1%', lcsc='C17673', desc='Base resistor')
    add(f'RL{k}', '1k', 'Device:R', FP_R, {'1': f'/Y{k}', '2': f'/LA{k}'},
        (X + 4.2, 47.6, 0), mpn='0805 1k 1%', lcsc='C17513', desc='LED series resistor (5 V)')
    add(f'LED{k}', 'LED 3mm', 'Device:LED', FP_LED, {'1': 'GND', '2': f'/LA{k}'},
        (X + 2.572, Y_LED, 0), mpn='LED 3 mm, e.g. green, mounted lying', lcsc='',
        desc=f'Indicator input {k}')
    add(f'SW{k}', 'Button', 'Switch:SW_Push', FP_SW, {'1': f'/I{k}', '2': 'GND'},
        (X - 1.4, Y_SW, 180), mpn=SW_MPN, lcsc='',
        desc=f'Direct select input {k} (optional)')
    add(f'RP{k}', '10k', 'Device:R', FP_R, {'1': f'/I{k}', '2': '+5V'},
        None, mpn='0805 10k 1%', lcsc='C17414', desc='Pull-up of the button')

add('J9', 'RCJ-047 / wire', 'Connector:Conn_Coaxial', FP_RCA,
    {'1': '/OUT', '2': '/GND_OUT'}, (X_OUT, 0.0, 0),
    mpn=RCA_MPN, lcsc='C4992210', desc='Output (S/PDIF coax)')

# ---- logic ----------------------------------------------------------------
add('U1', '74HC148', '74xx:74LS148', FP_SOIC16,
    {'1': '/I4', '2': '/I3', '3': '/I2', '4': '/I1', '5': 'GND', '6': '/A2n', '7': '/A1n', '8': 'GND',
     '9': '/A0n', '10': '/I8', '11': '/I7', '12': '/I6', '13': '/I5', '14': '/GSn', '15': None, '16': '+5V'},
    None, mpn='SN74HC148DR', lcsc='C6819', desc='8-to-3 priority encoder',
    datasheet='https://www.ti.com/lit/gpn/sn74hc148')
add('U2', '74HC161', '74xx:74LS161', FP_SOIC16,
    {'1': '/CLRn', '2': '/CLKG', '3': '/A0n', '4': '/A1n', '5': '/A2n', '6': 'GND', '7': '+5V', '8': 'GND',
     '9': '/GSn', '10': '+5V', '11': None, '12': '/Q2', '13': '/Q1', '14': '/Q0', '15': None, '16': '/VBK'},
    None, mpn='74HC161D,653', lcsc='C5610', desc='4-bit counter, synchronous load',
    datasheet='https://www.ti.com/lit/gpn/sn74hc161')
add('U3', '74HC238', '74xx:74HC238', FP_SOIC16,
    {'1': '/Q0', '2': '/Q1', '3': '/Q2', '4': 'GND', '5': 'GND', '6': '/RSTn', '7': '/Y8', '8': 'GND',
     '9': '/Y7', '10': '/Y6', '11': '/Y5', '12': '/Y4', '13': '/Y3', '14': '/Y2', '15': '/Y1', '16': '/VBK'},
    None, mpn='74HC238D,653', lcsc='C5620', desc='3-to-8 decoder (one of eight, active high)')
add('U4', '74HC14', '74xx:74HC14', FP_SOIC14,
    {'1': '/VC', '2': '/CLK', '3': '/VR', '4': '/RST', '5': '/RST', '6': '/RSTn', '7': 'GND',
     '8': None, '9': 'GND', '10': None, '11': 'GND', '12': None, '13': 'GND', '14': '+5V'},
    None, mpn='74HC14D,653', lcsc='C5605', desc='Schmitt trigger (clock, power-on reset)')
for ref, val, pins, desc in [
        ('R20', '100k', {'1': '+5V', '2': '/VC'}, 'Clock RC, pull-up'),
        ('R21', '1k', {'1': '/VC', '2': '/DGS'}, 'Clock RC, discharge (direct select)'),
        ('R22', '10k', {'1': '/VC', '2': '/NXT'}, 'Clock RC, discharge (NEXT)'),
        ('R23', '100k', {'1': '+5V', '2': '/VR'}, 'Power-on reset')]:
    add(ref, val, 'Device:R', FP_R, pins, None, mpn=f'0805 {val} 1%',
        lcsc={'100k': 'C17407', '1k': 'C17513', '10k': 'C17414'}[val], desc=desc)
add('C20', '1u', 'Device:C', FP_C, {'1': '/VC', '2': 'GND'}, None,
    mpn='CL21B105KBFNNNE (0805 1uF 50V X7R)', lcsc='C28323', desc='Clock RC (debounce)')
add('C21', '4u7', 'Device:C', FP_C, {'1': '/VR', '2': 'GND'}, None,
    mpn='CL21A475KAQNNNE (0805 4.7uF 25V X5R)', lcsc='C1779', desc='Power-on reset, longer than the clock RC')
add('D21', '1N4148W', 'Diode:1N4148W', 'Diode_SMD:D_SOD-123', {'1': '/GSn', '2': '/DGS'}, None,
    mpn='1N4148W', lcsc='C81598', desc='Decouples /GS')
add('D22', '1N4148W', 'Diode:1N4148W', 'Diode_SMD:D_SOD-123', {'1': '+5V', '2': '/VR'}, None,
    mpn='1N4148W', lcsc='C81598', desc='Fast discharge of the power-on reset')
add('SW9', 'NEXT', 'Switch:SW_Push', FP_SW, {'1': '/NXT', '2': 'GND'}, None,
    mpn=SW_MPN, lcsc='', desc='Next input, 1-2-...-8-1 (optional)')
for ref, net in [('C1', '+5V'), ('C2', '/VBK'), ('C3', '/VBK'), ('C4', '+5V')]:
    add(ref, '100n', 'Device:C', FP_C, {'1': net, '2': 'GND'}, None,
        mpn='0805 100nF 50V X7R', lcsc='C49678', desc='Decoupling')

# ---- keeping the selected input while the power is off -------------------------------------------------------
# U2 (the selected input) and U3 run from /VBK: +5V through D23, or the coin cell BT1 through R24, which limits a
# current into the cell should D23 fail. The power-on reset no longer clears U2: it holds U3 off, and through R25/D24
# the clock of U2 low, until the clock RC (R20/C20, 0.1 s) has settled: with C21 = 4.7 uF its time constant is
# about five times as long. R26 keeps U3 off while U4 has no supply. JP2, bridged 1-2 by its copper, ties /CLR of
# U2 to VBK; cut and bridged 2-3, the reset clears U2 at power-on (input 1), for a build without the coin cell.
add('BT1', 'CR2032', 'Device:Battery_Cell', LIB + ':BatteryHolder_Wuerth_79528211_1x2032', {'1': '/BAT', '2': 'GND'},
    None, mpn='Würth 79528211 (WA-BCPH, THT, on the bottom side) with a CR2032 cell', lcsc='',
    desc='Keeps the selected input while the power is off',
    datasheet='https://www.we-online.com/components/products/datasheet/79528211.pdf')
add('R24', '1k', 'Device:R', FP_R, {'1': '/BAT', '2': '/BATR'}, None, mpn='0805 1k 1%', lcsc='C17513',
    desc='Limits a current into the coin cell')
add('D23', 'BAT54C', 'Diode:BAT54C', 'Package_TO_SOT_SMD:SOT-23', {'1': '+5V', '2': '/BATR', '3': '/VBK'}, None,
    mpn='BAT54C', lcsc='C2135', desc='Supply of U2 and U3: +5 V or the coin cell')
add('R25', '4k7', 'Device:R', FP_R, {'1': '/CLK', '2': '/CLKG'}, None, mpn='0805 4k7 1%', lcsc='C17673',
    desc='Clock of U2')
add('D24', 'BAT54C', 'Diode:BAT54C', 'Package_TO_SOT_SMD:SOT-23', {'1': '/CLKG', '2': None, '3': '/RSTn'}, None,
    mpn='BAT54C', lcsc='C2135', desc='Holds the clock of U2 low during the reset (one diode used)')
add('R26', '100k', 'Device:R', FP_R, {'1': '/RSTn', '2': 'GND'}, None, mpn='0805 100k 1%', lcsc='C17407',
    desc='Keeps U3 off while U4 has no supply')
add('JP2', 'KEEP/IN1', 'Jumper:SolderJumper_3_Bridged12', 'Jumper:SolderJumper-3_P1.3mm_Bridged12_RoundedPad1.0x1.5mm',
    {'1': '/VBK', '2': '/CLRn', '3': '/RSTn'}, None, mpn='Solder jumper (1-2 bridged by copper)', lcsc='',
    desc='1-2: keeps the input (coin cell); 2-3: input 1 at power-on (without the cell)')

# ---- supply ---------------------------------------------------------------
add('J10', '24V DC', 'Connector:Barrel_Jack_Switch', 'Connector_BarrelJack:BarrelJack_Wuerth_6941xx301002',
    {'1': '/VIN', '2': 'GND', '3': None}, None,          # 3: switch, for plug detection only (datasheet)
    mpn='Würth 694106301002 (WR-DC, 2.0 mm pin, for plugs 5.5/2.1 mm, centre positive)', lcsc='',
    desc='Supply 24 V DC')
add('D20', 'SS14', 'Diode:SS14', 'Diode_SMD:D_SMA', {'1': '+24V', '2': '/VIN'}, None,
    mpn='SS14', lcsc='C2480', desc='Reverse polarity protection')
add('C10', '47u 35V', 'Device:C_Polarized', 'Capacitor_SMD:CP_Elec_6.3x7.7', {'1': '+24V', '2': 'GND'}, None,
    mpn='Panasonic EEETC1V470XP (47uF 35V 6.3x7.7)', lcsc='C401876', desc='Reservoir 24 V')
add('C11', '1u', 'Device:C', FP_C, {'1': '+24V', '2': 'GND'}, None,
    mpn='CL21B105KBFNNNE (0805 1uF 50V X7R)', lcsc='C28323', desc='78L05 input')
add('U10', 'L78L05', 'Regulator_Linear:L78L05_SOT89', 'Package_TO_SOT_SMD:SOT-89-3',
    {'1': '+5V', '2': 'GND', '3': '+24V'}, None,
    mpn='UTC 78L05G-AB3-R (or L78L05ABUTR)', lcsc='C71136', desc='5 V for the logic')
add('C12', '10u', 'Device:C', FP_C, {'1': '+5V', '2': 'GND'}, None,
    mpn='0805 10uF 25V X5R', lcsc='C15850', desc='78L05 output')
add('JP1', 'GND link', 'Jumper:SolderJumper_2_Open', 'Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm',
    {'1': 'GND', '2': '/GND_OUT'}, None,
    mpn='Solder jumper (open)', lcsc='', desc='Optional: ties the logic ground to the output ground')
for n, (x, y) in enumerate([(4.0, 4.0), (4.0, 50.0), (BOARD_W - 4.0, 59.0), (BOARD_W - 4.0, 36.5)]):
    add(f'H{n + 1}', 'M3', 'Mechanical:MountingHole', 'MountingHole:MountingHole_3.2mm_M3', {},
        (x, y, 0), mpn='Mounting hole M3 (insulated)', lcsc='', desc='Mounting, no copper')


def comp(ref):
    for c in COMPONENTS:
        if c['ref'] == ref:
            return c
    raise KeyError(ref)


def nets():
    s = set()
    for c in COMPONENTS:
        for n in c['pins'].values():
            if n:
                s.add(n)
    return sorted(s)
