"""Mini DRC + LVS for a sky130 inverter cell, using only the KLayout Python API.

Usage:
    python check_cell.py inv.gds [--fingers N]

DRC: a subset of the real SkyWater rules (width, spacing, enclosure, extension).
     It is a learning tool, not a sign-off deck. Use the official KLayout or
     Magic decks for real checks.
LVS: extracts transistors and nets from the layout and compares the netlist
     with the expected inverter schematic.
"""
import sys, argparse, tempfile, os
import klayout.db as db
from sky130_tech import LAYERS, RULES as R

UM = 1000  # database units per micrometre (dbu = 0.001 um)


def load(path):
    ly = db.Layout(); ly.read(path)
    top = ly.top_cell()
    def reg(name):
        li = ly.find_layer(*LAYERS[name])
        if li is None:
            return db.Region()
        return db.Region(top.begin_shapes_rec(li)).merged()
    return ly, top, reg


def drc(path):
    ly, top, reg = load(path)
    nwell, diff, poly = reg("nwell"), reg("diff"), reg("poly")
    licon, li, mcon, met1 = reg("licon"), reg("li"), reg("mcon"), reg("met1")
    pdiff = diff & nwell
    ndiff = diff - nwell
    gate = poly & diff
    diff_licon = licon & diff
    poly_licon = licon - diff
    u = lambda v: int(round(v * UM))

    checks = [
        ("difftap.1  diff width >= 0.15",      diff.width_check(u(R["diff_width"]))),
        ("difftap.3  diff spacing >= 0.27",    diff.space_check(u(R["diff_space"]))),
        ("difftap.8  nwell encloses pdiff by 0.18", pdiff.inside_check(nwell, u(R["nwell_encl_pdiff"]))),
        ("difftap.9  ndiff to nwell >= 0.34",  ndiff.separation_check(nwell, u(R["ndiff_to_nwell"]))),
        ("poly.1a    poly width >= 0.15",      poly.width_check(u(R["poly_width"]))),
        ("poly.2     poly spacing >= 0.21",    poly.space_check(u(R["poly_space"]))),
        ("poly.7     diff extends past gate by 0.25", diff.edges().enclosing_check(gate.edges() - diff.edges(), u(R["diff_ext_poly"]))),
        ("poly.8     poly endcap past diff 0.13", poly.edges().enclosing_check(gate.edges() & diff.edges(), u(R["poly_endcap"]))),
        ("licon.1    licon width >= 0.17",     licon.width_check(u(R["licon_size"]))),
        ("licon.2    licon spacing >= 0.17",   licon.space_check(u(R["licon_space"]))),
        ("licon.5a   diff encloses licon by 0.04", diff_licon.inside_check(diff, u(R["diff_encl_licon"]))),
        ("licon.8    poly encloses poly-licon by 0.05", poly_licon.inside_check(poly, u(R["poly_encl_licon"]))),
        ("licon.11a  licon to gate >= 0.05",   diff_licon.separation_check(gate, u(R["licon_to_gate_sc"]))),
        ("licon.14   poly-licon to diff >= 0.19", poly_licon.separation_check(diff, u(R["polylicon_to_diff"]))),
        ("li.1       li width >= 0.17",        li.width_check(u(R["li_width"]))),
        ("li.3       li spacing >= 0.17",      li.space_check(u(R["li_space"]))),
        ("ct.1       mcon width >= 0.17",      mcon.width_check(u(R["mcon_size"]))),
        ("m1.1       met1 width >= 0.14",      met1.width_check(u(R["met1_width"]))),
        ("m1.2       met1 spacing >= 0.14",    met1.space_check(u(R["met1_space"]))),
    ]
    # licon outside of li / mcon outside of met1 = not connected
    checks.append(("connectivity: every licon is covered by li", None))
    total = 0
    print(f"DRC on {os.path.basename(path)}")
    for name, ep in checks:
        if ep is None:
            uncovered = (licon - li).count()
            n = uncovered
        else:
            n = ep.count()
        total += n
        print(f"  {'OK ' if n == 0 else 'ERR'}  {name}" + ("" if n == 0 else f"   ({n} violation(s))"))
    print(f"  -> {total} violation(s)\n")
    return total


EXPECTED = """
.SUBCKT inv A Y VPWR VGND
M1 Y A VPWR VPWR PMOS L=0.15u W={wp}u
M2 Y A VGND VGND NMOS L=0.15u W={wn}u
.ENDS inv
"""


def lvs(path, wn, wp):
    ly = db.Layout(); ly.read(path)
    top = ly.top_cell()
    l2n = db.LayoutToNetlist(db.RecursiveShapeIterator(ly, top, []))
    def L(name):
        return l2n.make_layer(ly.layer(*LAYERS[name]), name)
    def T(name):
        return l2n.make_text_layer(ly.layer(*LAYERS[name]), name)
    nwell, diff, poly = L("nwell"), L("diff"), L("poly")
    licon, li, mcon, met1 = L("licon"), L("li"), L("mcon"), L("met1")
    li_lbl, m1_lbl = T("li_label"), T("met1_label")

    pdiff = diff & nwell
    ndiff = diff - nwell
    pgate, ngate = pdiff & poly, ndiff & poly
    psd, nsd = pdiff - pgate, ndiff - ngate
    for r, n in ((pgate, "pgate"), (ngate, "ngate"), (psd, "psd"), (nsd, "nsd")):
        l2n.register(r, n)

    l2n.extract_devices(db.DeviceExtractorMOS3Transistor("PMOS"), {"SD": psd, "G": pgate, "P": poly})
    l2n.extract_devices(db.DeviceExtractorMOS3Transistor("NMOS"), {"SD": nsd, "G": ngate, "P": poly})

    for a, b in ((psd, licon), (nsd, licon), (poly, licon), (licon, li), (li, mcon), (mcon, met1), (li, li_lbl), (met1, m1_lbl)):
        l2n.connect(a, b)
    for r in (psd, nsd, poly, licon, li, mcon, met1):
        l2n.connect(r)
    l2n.extract_netlist()
    extracted = l2n.netlist()
    extracted.make_top_level_pins()
    extracted.purge()
    extracted.combine_devices()   # merges parallel fingers into one device
    extracted.simplify()
    for c in extracted.each_circuit():
        c.name = "INV"   # the comparer pairs circuits by name

    print(f"LVS on {os.path.basename(path)}  (extracted netlist)")
    for c in extracted.each_circuit():
        for d in c.each_device():
            nets = {t.name: d.net_for_terminal(t.id()) for t in d.device_class().terminal_definitions()}
            print(f"  {d.device_class().name}: " + ", ".join(f"{k}={v.name or v.expanded_name()}" for k, v in nets.items())
                  + f", W={d.parameter('W'):.3f} L={d.parameter('L'):.3f}")

    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f:
        f.write(EXPECTED.format(wn=wn, wp=wp))
    ref = db.Netlist(); ref.read(f.name, db.NetlistSpiceReader())
    os.unlink(f.name)
    logger = db.NetlistCrossReference()
    ref3 = _mos3(ref)
    ok = db.NetlistComparer().compare(extracted, ref3, logger)
    if not ok:
        for cp in logger.each_circuit_pair():
            for np_ in logger.each_net_pair(cp):
                if np_.status() != db.NetlistCrossReference.Match:
                    a_, b_ = np_.first(), np_.second()
                    print(f"   net mismatch: layout '{a_.expanded_name() if a_ else '-'}' vs schematic '{b_.expanded_name() if b_ else '-'}'")
            for dp in logger.each_device_pair(cp):
                if dp.status() != db.NetlistCrossReference.Match:
                    a_, b_ = dp.first(), dp.second()
                    print(f"   device mismatch: layout {a_.device_class().name if a_ else '-'} vs schematic {b_.device_class().name if b_ else '-'}")
    print(f"  -> {'MATCH: layout and schematic are equivalent' if ok else 'MISMATCH'}\n")
    return ok


def _mos3(ref):
    """Rebuild the reference with 3-terminal MOS devices (S, G, D) to match the extractor."""
    out = db.Netlist()
    for name in ("PMOS", "NMOS"):
        dc = db.DeviceClassMOS3Transistor(); dc.name = name; out.add(dc)
    for c in ref.each_circuit():
        nc = db.Circuit(); nc.name = c.name; out.add(nc)
        nets = {}
        for p in c.each_pin():
            n = nc.create_net(p.name()); nets[p.name()] = n
            nc.connect_pin(nc.create_pin(p.name()), n)
        for d in c.each_device():
            nd = nc.create_device(out.device_class_by_name(d.device_class().name.upper()))
            for t in ("S", "G", "D"):
                nd.connect_terminal(t, nets[d.net_for_terminal(t).name])
            nd.set_parameter("W", d.parameter("W")); nd.set_parameter("L", d.parameter("L"))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("gds")
    ap.add_argument("--wn", type=float, default=0.65)
    ap.add_argument("--wp", type=float, default=1.0)
    a = ap.parse_args()
    n = drc(a.gds)
    ok = lvs(a.gds, a.wn, a.wp)
    sys.exit(0 if (n == 0 and ok) else 1)
