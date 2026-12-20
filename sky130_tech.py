"""Technology abstraction for SkyWater 130 nm (sky130_fd_sc_hd style cells).

All numbers in micrometres. Layer numbers are GDS (layer, datatype).
Rule values are from the official SkyWater periphery rules:
https://github.com/google/skywater-pdk/blob/main/docs/rules/periphery-rules.rst
"""

LAYERS = {
    "nwell":    (64, 20),
    "diff":     (65, 20),
    "poly":     (66, 20),
    "licon":    (66, 44),   # contact: diff/poly -> local interconnect
    "li":       (67, 20),   # local interconnect (li1)
    "li_pin":   (67, 16),
    "li_label": (67, 5),
    "mcon":     (67, 44),   # contact: li1 -> metal 1
    "met1":     (68, 20),
    "met1_pin": (68, 16),
    "met1_label": (68, 5),
    "npc":      (95, 20),   # nitride poly cut, needed around poly contacts
    "nsdm":     (93, 44),   # n+ implant (NMOS)
    "psdm":     (94, 20),   # p+ implant (PMOS)
    "hvtp":     (78, 44),   # high-Vt PMOS marker used in the hd library
    "areaid_sc": (81, 4),   # marks a standard cell area
    "nwell_label": (64, 5),
    "pwell_label": (64, 59),
    "boundary": (236, 0),   # placement boundary
}

RULES = {
    "diff_width":        0.15,   # difftap.1
    "diff_space":        0.27,   # difftap.3
    "min_channel_w_sc":  0.36,   # difftap.2b (inside areaid.sc)
    "nwell_encl_pdiff":  0.18,   # difftap.8
    "ndiff_to_nwell":    0.34,   # difftap.9
    "poly_width":        0.15,   # poly.1a
    "poly_space":        0.21,   # poly.2
    "diff_ext_poly":     0.25,   # poly.7  (diff beyond gate)
    "poly_endcap":       0.13,   # poly.8  (poly beyond diff)
    "licon_size":        0.17,   # licon.1
    "licon_space":       0.17,   # licon.2
    "diff_encl_licon":   0.04,   # licon.5a
    "poly_encl_licon":   0.05,   # licon.8
    "licon_to_gate_sc":  0.05,   # licon.11a (inside areaid.sc)
    "polylicon_to_diff": 0.19,   # licon.14
    "npc_encl_polylicon": 0.10,  # licon.15
    "li_width":          0.17,   # li.1
    "li_space":          0.17,   # li.3
    "li_encl_licon_1side": 0.08, # li.5
    "mcon_size":         0.17,   # ct.1
    "met1_width":        0.14,   # m1.1
    "met1_space":        0.14,   # m1.2
}

# Standard cell template of sky130_fd_sc_hd
CELL = {
    "height": 2.72,     # = 8 x 0.34 um (met1 track pitch)
    "site_width": 0.46, # placement site "unithd"
    "rail_li_half": 0.085,
    "rail_met1_half": 0.24,
}
