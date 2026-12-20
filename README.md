# Standard cell hands-on: a parameterised inverter in SkyWater 130 nm

A small Python project that does, in miniature, what the IMMS project is about:

1. **Technology abstraction** (`sky130_tech.py`): SkyWater 130 layers and design rules as Python data, taken from the official [periphery rules](https://github.com/google/skywater-pdk/blob/main/docs/rules/periphery-rules.rst).
2. **Parameterised cell generator** (`inverter_gen.py`): builds an inverter GDS from NMOS/PMOS widths and a number of fingers (folding), in the sky130_fd_sc_hd template (2.72 µm high, 0.46 µm sites, VPWR/VGND rails, li1 routing).
3. **Validation** (`check_cell.py`): a mini DRC (19 real sky130 rules) and an LVS that extracts the transistors from the layout and compares them with the inverter schematic.
4. **Pictures** (`render.py`): PNG images of any cell.

Everything was tested with Python 3.12 and `klayout` 0.30.

## 1. Set up (about 15 minutes)

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install klayout
```

Also install the KLayout desktop app from [klayout.de](https://www.klayout.de/build.html) so you can look at the layouts.

## 2. Look at a real cell first

Open `ref_cells/sky130_fd_sc_hd__inv_1.gds` in the KLayout app (official SkyWater cell, Apache 2.0 licence, from [google/skywater-pdk-libs-sky130_fd_sc_hd](https://github.com/google/skywater-pdk-libs-sky130_fd_sc_hd)).

The layers show as numbers. Find these:

| GDS layer | Name | What to look for |
|---|---|---|
| 64/20 | nwell | Big region in the upper half, where the PMOS sits |
| 65/20 | diff | Two rectangles: PMOS (top) and NMOS (bottom) |
| 66/20 | poly | The vertical gate line crossing both diffusions |
| 66/44 | licon | Small squares: contacts from diff/poly up to li1 |
| 67/20 | li1 | Local interconnect: almost all wiring inside sky130 cells |
| 67/44 | mcon | Contacts from li1 up to metal 1 |
| 68/20 | met1 | VPWR rail (top) and VGND rail (bottom) |

Measure the cell with the ruler: 1.38 × 2.72 µm (3 sites wide).

## 3. Generate your own inverter

```bash
python inverter_gen.py                                   # X1: wn=0.65, wp=1.0, 1 finger
python inverter_gen.py --wn 1.3 --wp 2.0 --fingers 2     # X2
python inverter_gen.py --wn 2.6 --wp 4.0 --fingers 4     # X4
```

Open the GDS files in KLayout next to the reference. Try `--wn 1.3 --fingers 1`: the generator refuses, because one finger that wide doesn't fit in the cell height. That's exactly why folding exists.

## 4. Check it: DRC and LVS

```bash
python check_cell.py inv_wn0p65_wp1p0_f1.gds
python check_cell.py inv_wn2p6_wp4p0_f4.gds --wn 2.6 --wp 4.0
```

Expected: `0 violation(s)` and `MATCH`. For 4 fingers the LVS merges the parallel fingers into one transistor with W = 4.0 µm.

Run the checker on the official cell too. It also passes, which shows the checker agrees with a real, foundry-clean layout:

```bash
python check_cell.py ref_cells/sky130_fd_sc_hd__inv_1.gds
```

## 5. Break it on purpose

```bash
python inverter_gen.py --demo-drc-error --out bad_drc.gds && python check_cell.py bad_drc.gds
python inverter_gen.py --demo-lvs-error --out bad_lvs.gds && python check_cell.py bad_lvs.gds
```

- The DRC demo moves the gate 0.03 µm towards the contacts: rules licon.11a and poly.7 fail.
- The LVS demo forgets to connect the NMOS drain to the output: the layout is DRC-clean but the circuit is wrong. That's why both checks are needed.

## 6. Compare with the official library (a mini "reproduction study")

| Cell | Your generator | sky130_fd_sc_hd | Gap |
|---|---|---|---|
| X1 (wn 0.65, wp 1.0) | 1.38 µm | 1.38 µm (inv_1) | 0 |
| X2 (wn 1.3, wp 2.0) | 1.84 µm | 1.38 µm (inv_2) | +1 site |
| X4 (wn 2.6, wp 4.0) | 2.76 µm | 2.30 µm (inv_4) | +1 site |

Exercise: open inv_2 next to your X2 and work out how the hand-drawn cell fits two fingers into 3 sites. Then change the generator to match. This is the kind of comparison the IMMS project does at scale.

## 7. Next steps

- Render pictures: `python render.py inv_wn0p65_wp1p0_f1.gds inv_x1.png`
- Write a NAND2 generator (two gates; NMOS in series, PMOS in parallel). The same code structure works.
- Run the official sign-off checks (Magic + Netgen, or KLayout's sky130 DRC deck). The easiest way is an all-in-one setup such as the IIC-OSIC-TOOLS Docker image, or installing the PDK with open_pdks/volare.
- Put this folder on GitHub with the pictures in the README.

## Honest limits (say these in the interview too)

- The DRC covers 19 rules, not the full deck. It's a learning tool, not sign-off.
- The LVS uses 3-terminal transistors (no bulk connection check) and no device types (hvt vs standard).
- The vertical floorplan (poly contact position, diffusion rows) is fixed to the hd template, not computed.
