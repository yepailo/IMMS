"""Save a PNG picture of a GDS cell (needs the klayout pip package >= 0.28)."""
import sys
import klayout.lay as lay
from sky130_tech import LAYERS

COLORS = {"nwell": 0x9f9f9f, "diff": 0x2ca02c, "poly": 0xd62728, "licon": 0x111111,
          "li": 0x9467bd, "mcon": 0x111111, "met1": 0x1f77b4}

def render(gds, png, w=700, h=900):
    v = lay.LayoutView()
    v.load_layout(gds, True)
    v.clear_layers()
    for name in ["nwell", "diff", "poly", "li", "licon", "met1", "mcon"]:
        l, d = LAYERS[name]
        p = lay.LayerProperties()
        p.source = f"{l}/{d}"
        p.fill_color = p.frame_color = COLORS[name]
        p.dither_pattern = {"nwell": 2, "diff": 5, "poly": 9, "li": 3, "met1": 6}.get(name, 0)
        p.name = name
        v.insert_layer(v.end_layers(), p)
    v.max_hier(); v.zoom_fit()
    v.set_config("background-color", "#ffffff")
    v.set_config("grid-visible", "false")
    v.save_image(png, w, h)

if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
    print("wrote", sys.argv[2])
