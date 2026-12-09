# Wiring

Every connection, pin by pin. Generated from `docs/wiring.yaml` by `tools/wiring.py` (`make build`); edit the YAML, not this page.

[README](README.md) · [wiring guide: one wire per step](https://normansrule.github.io/gonioreflectometer-open-source/wiring.html) · [parts](BOM.md)

<!-- wiring:start -->
<img src="docs/assets/wiring.svg" width="100%" alt="Wiring overview">

Every connection, pin by pin. No solder, no crimps: screw terminals, lever connectors (WAGO 221), plug-in leads and jumper wires. Source: [`docs/wiring.yaml`](docs/wiring.yaml) (`make build` writes this section; `make check` compares it with the firmware). **Press the e-stop and unplug the wall adapter before touching any terminal.** Step by step with pictures: [wiring guide](docs/wiring.html); the first wires drawn as the parts sit on the bench: [power wiring walkthrough](docs/power.html), then the [controller walkthrough](docs/controller.html), then the [machine walkthrough](docs/machine.html) and the [hub add-ons](docs/addons.html).

**Jump to:** [Power: wall adapter, jack, e-stop](#1--power-wall-adapter-jack-e-stop) · [Motor power: e-stop → limit switch → SKR Pico](#2--motor-power-e-stop--limit-switch--skr-pico) · [SKR Pico: motors](#3--skr-pico-motors) · [SKR Pico: endstops (home switches)](#4--skr-pico-endstops-home-switches) · [Lamp (white COB)](#5--lamp-white-cob) · [Hub: keypads and motor-power sense](#6--hub-keypads-and-motor-power-sense) · [USB data](#7--usb-data) · [Optional add-ons](#8--optional-add-ons) · [Standalone station (no laptop, optional)](#9--standalone-station-no-laptop-optional) · [Not wired: colour LED bank](#10--not-wired-colour-led-bank) · [SKR Pico port map](#skr-pico-port-map) · [ESP32-S3 header map](#esp32-s3-header-map)

### 1 · Power: wall adapter, jack, e-stop

*Stage 01.* The adapter stays outside the machine and goes into the wall **last** (M06; before that only for the jack check in M04.2). 18 AWG (PWR-15) red for `+`, black for `−`. Strip 8 mm for screw terminals, 11 mm for lever connectors; twist the strands; tug-test every wire. On the BAOMAIN e-stop the NC contact is terminals 1 and 2 (NO = 3 and 4): check with the meter, 1–2 beep with the button released and open when it is pressed. Either gap under a terminal screw is the same terminal.

<img src="docs/assets/wiring/wiring-01.svg" width="100%" alt="1 · Power: wall adapter, jack, e-stop: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **24 V wall adapter (PWR-30)** · round 24 V plug | **Screw-terminal jack (with PWR-30)** · socket | the adapter's own cable | push fully in; the wall plug stays out (except the jack check in M04.2) until M06 |
| 2 | **Screw-terminal jack (with PWR-30)** · + | **E-stop box (PWR-28)** · NC 1 | 18 AWG red | NC contact, not NO |
| 3 | **Screw-terminal jack (with PWR-30)** · − | **Lever connector MOT− (3-way, on the tray)** · 1 | 18 AWG black (the whole run to the tray) | ground never goes through the e-stop |
| 4 | **Lever connector MOT− (3-way, on the tray)** · 3 | **SKR Pico (CTL-01)** · POWER GND | 10 cm 18 AWG black offcut | from M08.3 |

**Check:** Adapter unplugged, e-stop released: continuity jack + to e-stop NC 2 (beep); press the e-stop: open. · Jack + to jack −: OL (no short).

### 2 · Motor power: e-stop → limit switch → SKR Pico

*Stage 01–04.* One + line. Until M14.1 a red wire runs from e-stop NC 2 straight to MOT+; M14.1 cuts that run beside the limit switch and splices the switch in with two 221-2401s, so its own leads only need to reach the run (their length is not on the listing). The switch has its own wires: find them with the meter first (COM–NC beeps with the lever untouched and opens when the lever is pressed; on the units bought black = COM, grey = NC, blue = NO). Press the e-stop before touching any terminal.

<img src="docs/assets/wiring/wiring-02.svg" width="100%" alt="2 · Motor power: e-stop → limit switch → SKR Pico: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **E-stop box (PWR-28)** · NC 2 | **Splice A, e-stop side (WAGO 221-2401)** · red in | 18 AWG red (the red run, e-stop part) | stage 04 (M14.1) cuts the run beside the switch; before that it runs on to MOT+ 1 |
| 2 | **Limit switch, over-travel (LAR-06)** · black (COM) | **Splice A, e-stop side (WAGO 221-2401)** · black | the switch's own wire | 11 mm stripped |
| 3 | **Limit switch, over-travel (LAR-06)** · grey (NC) | **Splice B, tray side (WAGO 221-2401)** · grey | the switch's own wire | connected to COM while the lever is untouched |
| 4 | **Splice B, tray side (WAGO 221-2401)** · red out | **Lever connector MOT+ (3-way, on the tray)** · 1 | 18 AWG red (the red run, tray part) |  |
| 5 | **Limit switch, over-travel (LAR-06)** · blue (NO) | **Blue-wire cap (WAGO 221-2401)** · blue | the switch's own wire | unused: alone in a 221-2401 so the bare end is covered |
| 6 | **Lever connector MOT+ (3-way, on the tray)** · 3 | **SKR Pico (CTL-01)** · POWER 12/24V | 10 cm 18 AWG red offcut | from M08.3 |

**Check:** Adapter unplugged: continuity e-stop NC 2 to MOT+ (beep); press the limit switch lever: open. · Live (M06, M14.1): adapter in, e-stop released, DC volts MOT+ to MOT− ≈ +24 V; e-stop pressed or lever pressed: 0 V.

### 3 · SKR Pico: motors

*Stage 02–09.* Motor sockets are 4-pin JST-XH 2.54 mm. Pins 1–4 = `2B 1B 1A 2A` (pin diagram, left to right). The schematic puts one driver coil on pins 1 + 4 (`2B`, `2A`) and the other on pins 2 + 3 (`1B`, `1A`). The 5-pack cables plug straight in. Check with the motor plugged in: meter on Ω at the plug's back, 1–4 and 2–3 each read a few ohms. Buzzing without turning = coil pairs crossed (move plug contacts until that check passes); wrong direction = `$3` in software, not wiring.

<img src="docs/assets/wiring/wiring-03.svg" width="100%" alt="3 · SKR Pico: motors: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **M4 motor, light arm (LAR-02)** · 6-pin socket | **SKR Pico (CTL-01)** · X pins 1–4 (2B 1B 1A 2A) | 5-pack cable (1 m) | grblHAL X · stage 04 |
| 2 | **M3 motor, table (TBL-01)** · 6-pin socket | **SKR Pico (CTL-01)** · Y pins 1–4 (2B 1B 1A 2A) | 5-pack cable (1 m) | grblHAL Y · stage 05 |
| 3 | **M2 motor, tilt (TLT-01)** · 6-pin socket | **SKR Pico (CTL-01)** · Z1 pins 1–4 (2B 1B 1A 2A) | 5-pack cable (1 m) | grblHAL Z · stage 08 (Z2 is the same driver: leave empty) |
| 4 | **M1 pancake, spin (SPN-01)** · coil pair 1 (2 bare leads) | **Lever connectors (WAGO 221-412 / 415)** · pair 1 (2 × 221-412) | motor leads, 11 mm stripped, folded double | pancake has bare leads: find the pairs first (M27.1) |
| 5 | **Lever connectors (WAGO 221-412 / 415)** · pair 1 (2 × 221-412) | **SKR Pico (CTL-01)** · E pin 1 (2B) + E pin 4 (2A) | spare 5-pack cable (6-pin plug cut off): the wires in plug pins 1 and 4 | driver coil 2B / 2A |
| 6 | **M1 pancake, spin (SPN-01)** · coil pair 2 (2 bare leads) | **Lever connectors (WAGO 221-412 / 415)** · pair 2 (221-412 + 221-415) | motor leads, 11 mm stripped, folded double |  |
| 7 | **Lever connectors (WAGO 221-412 / 415)** · pair 2 (221-412 + 221-415) | **SKR Pico (CTL-01)** · E pins 2–3 (1B 1A) | same cable: the wires in plug pins 2 and 3 | driver coil 1B / 1A · grblHAL A · stage 09 |

### 4 · SKR Pico: endstops (home switches)

*Stage 02–09.* STOP ports are 3-pin JST-XH: pin 1 signal, pin 2 GND, pin 3 5 V. Leads: 3 CTL-06 pre-crimped wires in a 3-pin XH housing at the board end. At the module, put each wire on the pin with the matching printed label (S/OUT, G/GND, V/VCC): the module's pin order may differ from the board's. Before plugging in, meter the module's V pin to STOP pin 3 (beep). The SKR Pico buffers these inputs, so the module's 5 V signal is safe.

<img src="docs/assets/wiring/wiring-04.svg" width="100%" alt="4 · SKR Pico: endstops (home switches): pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **M4 endstop (LAR-05)** · S / G / V (by label) | **SKR Pico (CTL-01)** · X-STOP pins 1–3 (IO4 GND 5V) | CTL-06 lead | M4 home at 20° · `Pn:X` |
| 2 | **M3 endstop (TBL-04)** · S / G / V (by label) | **SKR Pico (CTL-01)** · Y-STOP pins 1–3 (IO3 GND 5V) | CTL-06 lead | M3 home · `Pn:Y` |
| 3 | **M2 endstop (TLT-04)** · S / G / V (by label) | **SKR Pico (CTL-01)** · Z-STOP pins 1–3 (IO25 GND 5V) | CTL-06 lead | M2 home · `Pn:Z` |
| 4 | **M1 endstop (SPN-04)** · S / G / V (by label) | **SKR Pico (CTL-01)** · E0-STOP pins 1–3 (IO16 GND 5V) | CTL-06 lead | M1 home · `Pn:A` (needs a 4-axis grblHAL build) |

### 5 · Lamp (white COB)

*Stage 06.* The driver (NLDD-350HW) has five 22 AWG leads, 100 mm, stripped 5 mm: read which colour is which on its label. It is taped into its frame on the tray. HE is a low-side switch: its `IO23` terminal is the switched `−`. The holder's own leads are 15 cm of 18 AWG (PWR-15) pushed into its poke-in terminals (M18.1). Jumper ends that go into a lever connector: cut off the plug, strip 11 mm, fold double.

<img src="docs/assets/wiring/wiring-05.svg" width="100%" alt="5 · Lamp (white COB): pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **Lamp driver NLDD-350HW (LSR-02)** · +Vin | **SKR Pico (CTL-01)** · HE 12/24V | driver lead, bare end under the HE screw | HE `+`: always at motor-power voltage |
| 2 | **Lamp driver NLDD-350HW (LSR-02)** · −Vin | **SKR Pico (CTL-01)** · HE IO23 | driver lead, bare end under the HE screw | HE `−`, switched: `M62 P4` on / `M63 P4` off (check with `$PINS`) |
| 3 | **Lamp driver NLDD-350HW (LSR-02)** · +Vo | **COB lamp in holder (LSR-01 + LSR-06)** · + terminal | driver lead → lever connector → chain of 5 M-F jumpers along the arm → lever connector → holder's red lead | slack for 20–324° of arm travel |
| 4 | **Lamp driver NLDD-350HW (LSR-02)** · −Vo | **COB lamp in holder (LSR-01 + LSR-06)** · − terminal | driver lead → lever connector → chain of 5 M-F jumpers → lever connector → holder's black lead |  |
| 5 | **Lamp driver NLDD-350HW (LSR-02)** · DIM | — | its lead alone in a 2-way lever connector (insulated cap) | open = on: never tie it to −Vin (that turns the lamp off) |

### 6 · Hub: keypads and motor-power sense

*Stage 02.* ESP32-S3-DevKitC-1, header pin numbers from Espressif's user guide and pin-layout drawing: J1 = the long header on the side of the connector marked UART, J3 = the side of the connector marked USB; pin 1 at the antenna end, pins 21–22 next to the USB-C connectors. The hub is mounted upside down (pins up), which mirrors the top-view drawing: wire it before mounting, or count pins from the antenna end; clones don't always print labels underneath. Male–female jumpers (CTL-07). The keypads' 5-pin tails: find the common pin with the meter first (M07.2). Both keypad commons share one GND pin through a 3-way lever connector, so a GND pin stays free for the Pi (stage 15).

<img src="docs/assets/wiring/wiring-06.svg" width="100%" alt="6 · Hub: keypads and motor-power sense: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **Keypad A (CTL-05)** · common | **Lever connector keypad GND (3-way)** · 1 | M-F jumper, female end cut and stripped | fold the stripped end double in the lever connector |
| 2 | **Keypad A (CTL-05)** · key 1 | **ESP32-S3 hub (CTL-02)** · J1-4 (GPIO4) | M-F jumper | HOME |
| 3 | **Keypad A (CTL-05)** · key 2 | **ESP32-S3 hub (CTL-02)** · J1-5 (GPIO5) | M-F jumper | START |
| 4 | **Keypad A (CTL-05)** · key 3 | **ESP32-S3 hub (CTL-02)** · J1-6 (GPIO6) | M-F jumper | STOP |
| 5 | **Keypad A (CTL-05)** · key 4 | **ESP32-S3 hub (CTL-02)** · J1-7 (GPIO7) | M-F jumper | LIGHT |
| 6 | **Keypad B (CTL-05)** · common | **Lever connector keypad GND (3-way)** · 2 | M-F jumper, female end cut and stripped | fold double |
| 7 | **Lever connector keypad GND (3-way)** · 3 | **ESP32-S3 hub (CTL-02)** · J1-22 (GND) | M-F jumper, male end cut and stripped | GND · frees J3-1 for the Pi (stage 15) |
| 8 | **Keypad B (CTL-05)** · key 1 | **ESP32-S3 hub (CTL-02)** · J1-8 (GPIO15) | M-F jumper | NEXT |
| 9 | **Keypad B (CTL-05)** · key 2 | **ESP32-S3 hub (CTL-02)** · J1-9 (GPIO16) | M-F jumper | PAUSE (stops after the current pose) |
| 10 | **Keypad B (CTL-05)** · key 3, key 4 | — | not connected | spare keys |
| 11 | **Lever connector MOT+ (3-way, on the tray)** · 2 | **Opto module (PWR-10)** · IN+ | short 18 AWG red | 24 V module; its resistor is on board |
| 12 | **Lever connector MOT− (3-way, on the tray)** · 2 | **Opto module (PWR-10)** · IN− | short 18 AWG black | 8 mm under the module screw, 11 mm in the lever connector |
| 13 | **Opto module (PWR-10)** · VCC | **ESP32-S3 hub (CTL-02)** · J1-1 (3V3) | M-F jumper | 3V3 (not 5 V: the GPIO is 3.3 V) |
| 14 | **Opto module (PWR-10)** · GND | **ESP32-S3 hub (CTL-02)** · J3-21 (GND) | M-F jumper | GND |
| 15 | **Opto module (PWR-10)** · OUT | **ESP32-S3 hub (CTL-02)** · J1-10 (GPIO17) | M-F jumper | motion-power sense: low = motor power on |

### 7 · USB data

*Stage 02, 06.* Three USB ports on the laptop (Windows + WSL: `usbipd attach` each one). Use data cables, not charge-only.

<img src="docs/assets/wiring/wiring-07.svg" width="100%" alt="7 · USB data: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **SKR Pico (CTL-01)** · USB-C | **Laptop** · USB-A | CTL-03 USB-A to USB-C | VID 0x2E8A · grblHAL serial |
| 2 | **ESP32-S3 hub (CTL-02)** · USB (not UART) | **Laptop** · USB-A | CTL-03 USB-A to USB-C | VID 0x303A · panel + sensors |
| 3 | **Camera (CAM-01)** · USB | **Laptop** · USB-A | camera's own cable | UVC camera |

### 8 · Optional add-ons

*Stage 02, 10, 15.* Only when you fit the part. The OLED and the AS7341 share one I2C bus (OLED 0x3C: check, some are 0x3D; AS7341 0x39): with both fitted, wire the AS7341 to the hub and plug the OLED into the AS7341's second STEMMA QT socket (a STEMMA QT cable, not in the parts list yet [TBD]). Fan plug: check it fits FAN1 before relying on it. The hub has only two 3V3 and four GND pins, so the sensor and the status screen take 3V3 and GND from two lever connectors fed from J1-2 and J3-22 (cut jumper or cable ends, 11 mm stripped, folded double). Status screen (STA-09): Waveshare 2inch LCD Module, ST7789, 8-pin cable to female jumpers, on its printed stand (STA-10); it takes the pins of encoders 2-3, so send `SCREEN ON` to the hub once (it restarts) after wiring.

<img src="docs/assets/wiring/wiring-08.svg" width="100%" alt="8 · Optional add-ons: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **40 mm fan (CTL-08, optional)** · red (+) | **SKR Pico (CTL-01)** · FAN1 12/24V | fan lead | `M62 P2` (check with `$PINS`); advised above 0.8 A per motor |
| 2 | **40 mm fan (CTL-08, optional)** · black (−) | **SKR Pico (CTL-01)** · FAN1 IO17 | fan lead | switched side |
| 3 | **ESP32-S3 hub (CTL-02)** · J1-2 (3V3) | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 1 | M-F jumper, male end cut and stripped | 3V3 for the sensor and the screen |
| 4 | **ESP32-S3 hub (CTL-02)** · J3-22 (GND) | **Lever connector sensor GND (WAGO 221-413, 3-way)** · 1 | M-F jumper, male end cut and stripped | GND for the sensor and the screen |
| 5 | **AS7341 sensor (SPC-01, optional)** · VIN (red) | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 2 | SPC-02 JST-SH to female, female end cut and stripped | 3V3 |
| 6 | **AS7341 sensor (SPC-01, optional)** · GND (black) | **Lever connector sensor GND (WAGO 221-413, 3-way)** · 2 | SPC-02, female end cut and stripped | GND |
| 7 | **AS7341 sensor (SPC-01, optional)** · SCL (yellow) | **ESP32-S3 hub (CTL-02)** · J3-5 (GPIO2) | SPC-02 | first I2C pair |
| 8 | **AS7341 sensor (SPC-01, optional)** · SDA (blue) | **ESP32-S3 hub (CTL-02)** · J3-4 (GPIO1) | SPC-02 | first I2C pair |
| 9 | **OLED (STA-05, optional)** · VIN | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 2 | female–female jumper (STA-06), one end cut | only without the AS7341; with it, chain the OLED as above |
| 10 | **OLED (STA-05, optional)** · GND | **Lever connector sensor GND (WAGO 221-413, 3-way)** · 2 | F-F jumper, one end cut | only without the AS7341 |
| 11 | **OLED (STA-05, optional)** · SCL | **ESP32-S3 hub (CTL-02)** · J3-5 (GPIO2) | F-F jumper | only without the AS7341 |
| 12 | **OLED (STA-05, optional)** · SDA | **ESP32-S3 hub (CTL-02)** · J3-4 (GPIO1) | F-F jumper | only without the AS7341 |
| 13 | **Status screen, Waveshare 2 in (STA-09, optional)** · VCC | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 3 | screen cable, female end cut and stripped | 3V3 |
| 14 | **Status screen, Waveshare 2 in (STA-09, optional)** · GND | **Lever connector sensor GND (WAGO 221-413, 3-way)** · 3 | screen cable, female end cut and stripped | GND |
| 15 | **Status screen, Waveshare 2 in (STA-09, optional)** · RST | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 4 | screen cable, female end cut and stripped | held high: the firmware resets the screen by command |
| 16 | **Status screen, Waveshare 2 in (STA-09, optional)** · BL | **Lever connector hub 3V3 (WAGO 221-415, 5-way)** · 5 | screen cable, female end cut and stripped | backlight always on |
| 17 | **Status screen, Waveshare 2 in (STA-09, optional)** · CLK | **ESP32-S3 hub (CTL-02)** · J3-6 (GPIO42) | screen cable | SPI clock · `SCREEN ON` |
| 18 | **Status screen, Waveshare 2 in (STA-09, optional)** · DIN | **ESP32-S3 hub (CTL-02)** · J3-7 (GPIO41) | screen cable | SPI data |
| 19 | **Status screen, Waveshare 2 in (STA-09, optional)** · DC | **ESP32-S3 hub (CTL-02)** · J1-11 (GPIO18) | screen cable | data / command |
| 20 | **Status screen, Waveshare 2 in (STA-09, optional)** · CS | **ESP32-S3 hub (CTL-02)** · J3-10 (GPIO38) | screen cable | chip select |
| 21 | **Alignment laser (LAR-09, tool)** · + / − | **SKR Pico (CTL-01)** · RGB pin 3 (5V) / RGB pin 1 (GND) | 2 jumpers | bench tool: 5 V and GND of the unused RGB port |

### 9 · Standalone station (no laptop, optional)

*Stage 15.* The Pi runs jobs; the hub talks to it over UART at 3.3 V. Hub module must be an ESP32-S3-WROOM-1 (3.3 V flash, as the N8R8 / N16R8 / plain boards in the parts list): on modules with 1.8 V flash, GPIO 47/48 run at 1.8 V and the Pi's 3.3 V TX would overdrive GPIO 48 (check the ESP32-S3 datasheet before using another module). Never power the hub from the Pi while its USB is in the laptop. Set the buck to 5.1 V **before** connecting the Pi. The powered USB hub is not in the parts list yet: part and its supply [TBD] (stage 15).

<img src="docs/assets/wiring/wiring-09.svg" width="100%" alt="9 · Standalone station (no laptop, optional): pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **Pi Zero 2 W (STA-01)** · pin 8 (GPIO14 TXD) | **ESP32-S3 hub (CTL-02)** · J3-16 (GPIO48) | F-F jumper | Pi GPIO14 TX → hub GPIO48 RX |
| 2 | **Pi Zero 2 W (STA-01)** · pin 10 (GPIO15 RXD) | **ESP32-S3 hub (CTL-02)** · J3-17 (GPIO47) | F-F jumper | Pi GPIO15 RX ← hub GPIO47 TX |
| 3 | **Pi Zero 2 W (STA-01)** · pin 6 (GND) | **ESP32-S3 hub (CTL-02)** · J3-1 (GND) | F-F jumper | GND (UART and hub-power return) |
| 4 | **Pi Zero 2 W (STA-01)** · pin 4 (5V) | **ESP32-S3 hub (CTL-02)** · J1-21 (5V) | F-F jumper | Pi 5V powers the hub (5V pin) |
| 5 | **Screw-terminal jack (with PWR-30)** · + | **5 V buck (STA-03, optional)** · IN+ | thin red, second wire under the jack screw | before the e-stop: the Pi stays on when the motors stop |
| 6 | **Screw-terminal jack (with PWR-30)** · − | **5 V buck (STA-03, optional)** · IN− | thin black, second wire under the jack screw |  |
| 7 | **5 V buck (STA-03, optional)** · OUT+ | **Pi Zero 2 W (STA-01)** · pin 2 (5V) | cut F jumper | 5.1 V |
| 8 | **5 V buck (STA-03, optional)** · OUT− | **Pi Zero 2 W (STA-01)** · pin 14 (GND) | cut F jumper | GND |
| 9 | **SKR Pico (CTL-01)** · USB-C (+ camera USB) | **Powered USB hub ([TBD], optional)** · ports | same cables as with the laptop | hub on the Pi's micro-USB data port through the OTG adapter (STA-04); hub supply [TBD] |

### 10 · Not wired: colour LED bank

*Stage 10.* **BLOCKED (audit F09): do not wire or power.** The NLDD-350H cannot regulate one colour LED. Reserved pins, so nothing else takes them: SKR Pico HB (`M62 P3`, refused in software) and hub GPIO 8–14, 21.

<img src="docs/assets/wiring/wiring-10.svg" width="100%" alt="10 · Not wired: colour LED bank: pin-by-pin diagram">

| # | From | To | Wire | Notes |
|---:|---|---|---|---|
| 1 | **Colour LED bank (MSK-01…03)** · band 1 input | **ESP32-S3 hub (CTL-02)** · J1-12 (GPIO8) | - | reserved |
| 2 | **Colour LED bank (MSK-01…03)** · band 2 input | **ESP32-S3 hub (CTL-02)** · J1-15 (GPIO9) | - | reserved |
| 3 | **Colour LED bank (MSK-01…03)** · band 3 input | **ESP32-S3 hub (CTL-02)** · J1-16 (GPIO10) | - | reserved |
| 4 | **Colour LED bank (MSK-01…03)** · band 4 input | **ESP32-S3 hub (CTL-02)** · J1-17 (GPIO11) | - | reserved |
| 5 | **Colour LED bank (MSK-01…03)** · band 5 input | **ESP32-S3 hub (CTL-02)** · J1-18 (GPIO12) | - | reserved |
| 6 | **Colour LED bank (MSK-01…03)** · band 6 input | **ESP32-S3 hub (CTL-02)** · J1-19 (GPIO13) | - | reserved |
| 7 | **Colour LED bank (MSK-01…03)** · band 7 input | **ESP32-S3 hub (CTL-02)** · J1-20 (GPIO14) | - | reserved |
| 8 | **Colour LED bank (MSK-01…03)** · band 8 input | **ESP32-S3 hub (CTL-02)** · J3-18 (GPIO21) | - | reserved |
| 9 | **Colour LED bank (MSK-01…03)** · driver supply | **SKR Pico (CTL-01)** · HB IO21 | - | reserved |

### SKR Pico port map

Ports as named on the board; pins in the maker pin diagram's order [C12]. `·` = free.

| Port | Pins | Used by |
|---|---|---|
| X | motor socket, XH 4-pin | M4 motor, light arm |
| Y | motor socket, XH 4-pin | M3 motor, table |
| Z1 | motor socket, XH 4-pin | M2 motor, tilt |
| Z2 | second socket on the Z driver | · |
| E | motor socket, XH 4-pin | Lever connectors |
| X-STOP | IO4 · GND · 5V | M4 endstop |
| Y-STOP | IO3 · GND · 5V | M3 endstop |
| Z-STOP | IO25 · GND · 5V | M2 endstop |
| E0-STOP | IO16 · GND · 5V | M1 endstop |
| HE | MOSFET output: IO23 (switched −) · 12/24V | Lamp driver NLDD-350HW |
| HB | MOSFET output: IO21 (switched −) · 12/24V | Colour LED bank (blocked) |
| FAN1 | IO17 (switched −) · 12/24V | 40 mm fan |
| FAN2 | IO18 · 12/24V | · |
| FAN3 | IO20 · 12/24V | · |
| RGB | GND · IO24 · 5V | Alignment laser |
| POWER | screw terminal: GND · 12/24V | Lever connector MOT− / Lever connector MOT+ |
| USB-C | data to the laptop | Laptop / Powered USB hub |

### ESP32-S3 header map

Pin numbers as in Espressif's user guide (J1 on one long edge, J3 on the other). `·` = free; *italic* = kept free for an optional part the firmware already supports; *avoid* = strapping, console, USB or memory pins.

| J1 pin | Label | Used by | | J3 pin | Label | Used by |
|---:|---|---|---|---:|---|---|
| 1 | 3V3 | Opto module | | 1 | GND | Pi Zero 2 W |
| 2 | 3V3 | Lever connector hub 3V3 | | 2 | TX | avoid: UART0 console |
| 3 | RST | avoid: reset (EN) | | 3 | RX | avoid: UART0 console |
| 4 | GPIO4 | Keypad A | | 4 | GPIO1 | AS7341 sensor / OLED |
| 5 | GPIO5 | Keypad A | | 5 | GPIO2 | AS7341 sensor / OLED |
| 6 | GPIO6 | Keypad A | | 6 | GPIO42 | Status screen, Waveshare 2 in |
| 7 | GPIO7 | Keypad A | | 7 | GPIO41 | Status screen, Waveshare 2 in |
| 8 | GPIO15 | Keypad B | | 8 | GPIO40 | *AS5600 encoder 1 SCL (optional)* |
| 9 | GPIO16 | Keypad B | | 9 | GPIO39 | *AS5600 encoder 1 SDA (optional)* |
| 10 | GPIO17 | Opto module | | 10 | GPIO38 | Status screen, Waveshare 2 in |
| 11 | GPIO18 | Status screen, Waveshare 2 in | | 11 | GPIO37 | avoid: flash / PSRAM (octal modules) |
| 12 | GPIO8 | Colour LED bank (blocked) | | 12 | GPIO36 | avoid: flash / PSRAM (octal modules) |
| 13 | GPIO3 | avoid: strapping pin | | 13 | GPIO35 | avoid: flash / PSRAM (octal modules) |
| 14 | GPIO46 | avoid: strapping pin | | 14 | GPIO0 | avoid: strapping pin (BOOT button) |
| 15 | GPIO9 | Colour LED bank (blocked) | | 15 | GPIO45 | avoid: strapping pin |
| 16 | GPIO10 | Colour LED bank (blocked) | | 16 | GPIO48 | Pi Zero 2 W |
| 17 | GPIO11 | Colour LED bank (blocked) | | 17 | GPIO47 | Pi Zero 2 W |
| 18 | GPIO12 | Colour LED bank (blocked) | | 18 | GPIO21 | Colour LED bank (blocked) |
| 19 | GPIO13 | Colour LED bank (blocked) | | 19 | GPIO20 | avoid: USB D+ (the USB connector) |
| 20 | GPIO14 | Colour LED bank (blocked) | | 20 | GPIO19 | avoid: USB D− (the USB connector) |
| 21 | 5V | Pi Zero 2 W | | 21 | GND | Opto module |
| 22 | GND | Lever connector keypad GND | | 22 | GND | Lever connector sensor GND |

<!-- wiring:end -->
