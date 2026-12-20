"""Parameterised CMOS inverter generator for SkyWater 130 nm.

Usage:
    python inverter_gen.py --wn 0.65 --wp 1.0 --fingers 1 --out inv.gds

Large widths are split into several parallel fingers (folding) that share
diffusion: S | G | D | G | S ...  Sources go to the power rails, drains are
tied together to the output Y.
"""
import argparse, math
import klayout.db as db
from sky130_tech import LAYERS, RULES as R, CELL


def snap(x, grid=0.005):
    return round(round(x / grid) * grid, 4)


class CellBuilder:
    def __init__(self, name):
        self.ly = db.Layout()
        self.ly.dbu = 0.001
        self.cell = self.ly.create_cell(name)
        self.idx = {k: self.ly.layer(*v) for k, v in LAYERS.items()}

    def box(self, layer, x1, y1, x2, y2):
        self.cell.shapes(self.idx[layer]).insert(
            db.DBox(snap(x1), snap(y1), snap(x2), snap(y2)))

    def label(self, layer, text, x, y):
        self.cell.shapes(self.idx[layer]).insert(db.DText(text, x, y))


def contact_stack(y_bot, y_top):
    """Return y positions (bottom edges) of licons that fit in a diff from y_bot to y_top."""
    s, sp, enc = R["licon_size"], R["licon_space"], 0.06  # 0.06 on one side (licon.5c)
    avail = (y_top - y_bot) - 2 * enc
    n = max(1, int((avail + sp) // (s + sp)))
    used = n * s + (n - 1) * sp
    y0 = y_bot + (y_top - y_bot - used) / 2
    return [y0 + i * (s + sp) for i in range(n)]


def make_inverter(wn=0.65, wp=1.0, fingers=1, name=None, demo_drc_error=False, demo_lvs_error=False):
    H = CELL["height"]
    s = R["licon_size"]
    wn_f, wp_f = wn / fingers, wp / fingers
    for w in (wn_f, wp_f):
        if w < R["min_channel_w_sc"]:
            raise ValueError(f"finger width {w:.3f} < {R['min_channel_w_sc']} um (difftap.2b)")

    # --- vertical floorplan (fixed by the hd template) ---
    pc_y1 = 1.075                     # poly contact (licon) bottom
    pc_y2 = pc_y1 + s
    n_y1 = 0.235                      # NMOS diffusion bottom
    n_y2 = n_y1 + wn_f
    p_y2 = 2.485                      # PMOS diffusion top
    p_y1 = p_y2 - wp_f
    if n_y2 > pc_y1 - R["polylicon_to_diff"] + 1e-6:
        raise ValueError(f"wn per finger too large (max {pc_y1 - R['polylicon_to_diff'] - n_y1:.3f}); use more fingers")
    if p_y1 < pc_y2 + R["polylicon_to_diff"] - 1e-6:
        raise ValueError(f"wp per finger too large (max {p_y2 - pc_y2 - R['polylicon_to_diff']:.3f}); use more fingers")

    # --- horizontal floorplan: contact columns and gates alternate ---
    gate_pitch = s + 2 * R["licon_to_gate_sc"] + R["poly_width"]   # 0.42 um
    c0 = 0.38                                                       # first contact column
    cols = [c0 + i * gate_pitch for i in range(fingers + 1)]        # licon left edges
    gates = [c + s + R["licon_to_gate_sc"] for c in cols[:-1]]      # gate left edges
    if demo_drc_error:   # on purpose: move the gates 0.03 um closer to the source contacts
        gates = [g - 0.03 for g in gates]
    diff_x1 = cols[0] - R["diff_encl_licon"]
    diff_x2 = cols[-1] + s + R["diff_encl_licon"]
    sw = CELL["site_width"]
    W = math.ceil((diff_x2 + R["diff_space"] / 2) / sw - 1e-9) * sw

    name = name or f"inv_wn{wn}_wp{wp}_f{fingers}".replace(".", "p")
    b = CellBuilder(name)

    # wells, implants, markers
    b.box("boundary", 0, 0, W, H)
    b.box("areaid_sc", 0, 0, W, H)
    b.box("nwell", -0.19, 1.305, W + 0.19, 2.91)
    b.box("nsdm", 0, -0.19, W, 1.015)
    b.box("psdm", 0, 1.355, W, 2.91)
    b.box("hvtp", 0, 1.25, W, H)
    b.box("npc", 0, pc_y1 - R["npc_encl_polylicon"], W, pc_y2 + R["npc_encl_polylicon"])

    # diffusion strips (shared by all fingers)
    b.box("diff", diff_x1, n_y1, diff_x2, n_y2)
    b.box("diff", diff_x1, p_y1, diff_x2, p_y2)

    # gates + horizontal poly bar + poly contact on the left
    for gx in gates:
        b.box("poly", gx, n_y1 - R["poly_endcap"], gx + R["poly_width"], p_y2 + R["poly_endcap"])
    pc_x1 = 0.40
    b.box("poly", pc_x1 - 0.08, pc_y1 - 0.08, gates[-1] + R["poly_width"], pc_y2 + 0.08)
    b.box("licon", pc_x1, pc_y1, pc_x1 + s, pc_y2)
    gate_li_x2 = cols[1] - R["li_space"]            # keep li spacing to first drain strip
    gate_li = (pc_x1 - 0.11, pc_y1, gate_li_x2, pc_y2)  # 0.08+ on the left (li.5), wide enough for li.6 area
    b.box("li", *gate_li)

    # source/drain contacts and li straps
    n_cy = contact_stack(n_y1, n_y2)
    p_cy = contact_stack(p_y1, p_y2)
    enc = R["li_encl_licon_1side"]
    drains = []
    for i, cx in enumerate(cols):
        for cy in n_cy + p_cy:
            b.box("licon", cx, cy, cx + s, cy + s)
        if i % 2 == 0:   # source: NMOS strap down to VGND, PMOS strap up to VPWR
            b.box("li", cx, -CELL["rail_li_half"], cx + s, n_cy[-1] + s + enc)
            b.box("li", cx, p_cy[0] - enc, cx + s, H + CELL["rail_li_half"])
        elif demo_lvs_error:  # on purpose: forget to join the NMOS drain to the PMOS drain
            b.box("li", cx, p_cy[0], cx + s, p_cy[-1] + s)
            drains.append(cx)
        else:            # drain: one strap from NMOS to PMOS = output
            b.box("li", cx, n_cy[0], cx + s, p_cy[-1] + s)  # strap continues past each licon (li.5)
            drains.append(cx)
    if len(drains) > 1:  # tie drains with a horizontal li bus in the middle channel
        b.box("li", drains[0], pc_y1, drains[-1] + s, pc_y2)

    # power rails: li + mcons + met1
    for yc, net in ((0.0, "VGND"), (H, "VPWR")):
        b.box("li", 0, yc - CELL["rail_li_half"], W, yc + CELL["rail_li_half"])
        b.box("met1", 0, yc - CELL["rail_met1_half"], W, yc + CELL["rail_met1_half"])
        b.box("met1_pin", 0, yc - CELL["rail_met1_half"], W, yc + CELL["rail_met1_half"])
        x = sw / 2 - s / 2
        while x + s < W:
            b.box("mcon", x, yc - s / 2, x + s, yc + s / 2)
            x += sw
        b.label("met1_label", net, W / 2, yc)

    # pins and labels
    b.box("li_pin", *gate_li)
    b.label("li_label", "A", (pc_x1 + gate_li_x2) / 2 - 0.04, (pc_y1 + pc_y2) / 2)
    yx = drains[0]
    b.box("li_pin", yx, pc_y1, yx + s, pc_y2)
    b.label("li_label", "Y", yx + s / 2, (pc_y1 + pc_y2) / 2)
    b.label("nwell_label", "VPB", W / 2, 2.0)
    b.label("pwell_label", "VNB", W / 2, 0.5)
    return b.ly, b.cell, W


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--wn", type=float, default=0.65)
    ap.add_argument("--wp", type=float, default=1.0)
    ap.add_argument("--fingers", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--demo-drc-error", action="store_true", help="break a spacing rule on purpose")
    ap.add_argument("--demo-lvs-error", action="store_true", help="leave the NMOS drain unconnected on purpose")
    a = ap.parse_args()
    ly, cell, W = make_inverter(a.wn, a.wp, a.fingers, demo_drc_error=a.demo_drc_error, demo_lvs_error=a.demo_lvs_error)
    out = a.out or cell.name + ".gds"
    ly.write(out)
    print(f"wrote {out}: {cell.name}, {W:.2f} x {CELL['height']:.2f} um = {W*CELL['height']:.3f} um^2")
