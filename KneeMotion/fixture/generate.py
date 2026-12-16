"""Write full-scale A4 SVG drill and scale templates from dimensions.json."""
import argparse
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

PAGE = (210, 297)
HERE = Path(__file__).resolve().parent


class Sheet:
    def __init__(self, title):
        self.parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">']
        self.text(12, 17, title, 6)
        self.text(12, 25, "KneeMotion | mm | Print at 100% / Actual size | Bench fixture only")

    def add(self, markup):
        self.parts.append(markup)

    def text(self, x, y, words, size=3.5):
        self.add(f'<text x="{x}" y="{y}" font-family="sans-serif" font-size="{size}">{escape(words)}</text>')

    def line(self, a, b, color="#152d42", width=0.25):
        self.add(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{color}" stroke-width="{width}"/>')

    def rect(self, x, y, w, h, dash=""):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#152d42" '
                 f'stroke-width="0.25" stroke-dasharray="{dash}"/>')

    def drill(self, x, y, diameter):
        self.add(f'<circle cx="{x}" cy="{y}" r="{diameter/2}" fill="none" stroke="#152d42" stroke-width="0.25"/>')
        self.line((x - 3.5, y), (x + 3.5, y))
        self.line((x, y - 3.5), (x, y + 3.5))

    def finish(self, path):
        self.rect(12, 241, 100, 30)
        self.text(12, 280, "Check box against a ruler: 100 mm wide × 30 mm high.")
        self.text(12, 286, "If either dimension differs, correct print scaling and reprint.")
        path.write_text("\n".join(self.parts + ["</svg>"]) + "\n", encoding="utf-8")


def validate(cfg):
    if cfg["units"] != "mm" or cfg["scale"]["angles_deg"] != [0, 30, 60, 90]:
        raise ValueError("Use millimetres and the four reference angles.")
    def between(x, low, high):
        return isinstance(x, (int, float)) and math.isfinite(x) and low <= x <= high

    p, a, c = cfg["pivot"], cfg["arms"], cfg["carrier"]
    if not (between(p["drill_diameter"], p["bolt_diameter"], 12)
            and between(p["bolt_diameter"], 3, 12)
            and between(a["length"], 85, 183) and between(a["height"], 20, 47)
            and between(a["depth"], 12, c["width"])
            and between(a["pivot_from_end"], p["drill_diameter"], 30)
            and between(a["saddle_screw_spacing"], 10, c["length"] - 8)
            and between(a["saddle_pilot_diameter"], 1, 5)
            and between(cfg["scale"]["radius"], 65, 135)
            and between(c["length"], 45, 81) and between(c["width"], 35, 64)):
        raise ValueError("Dimensions exceed the printable area or the supported fit limits.")
    center = a["saddle_center_from_pivot"]
    if center - c["length"]/2 < 15 or a["pivot_from_end"] + center + c["length"]/2 > a["length"] - 4:
        raise ValueError("Saddle must clear pivot and fit on the arm.")
    if len(c["pin_diameters"]) != 2 or c["pin_diameters"][0] == c["pin_diameters"][1]:
        raise ValueError("Use two different locating pin sizes.")
    keys = [cfg[name]["key_holes_xy"] for name in ("A", "B")]
    if len(keys[0]) != 2 or len(keys[1]) != 2 or all(math.dist(x, y) < 3 for x, y in zip(*keys)):
        raise ValueError("A and B need distinct locating patterns.")
    for name in ("A", "B"):
        item = cfg[name]
        x, y, w, h = item["outline_xywh"]
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x+w > c["length"] or y+h > c["width"]:
            raise ValueError(f"{name} board outline exceeds the carrier.")
        board = [(xy, item["board_hole_diameter"]) for xy in item["board_holes_xy"]]
        if len(board) < 2 or not all(x <= bx <= x+w and y <= by <= y+h for (bx, by), _ in board):
            raise ValueError(f"{name} needs at least two board holes inside its outline.")
        holes = locating(cfg, name) + board + [(xy, c["cable_hole_diameter"]) for xy in c["cable_holes_xy"]]
        for i, ((hx, hy), d) in enumerate(holes):
            r = d/2 + 1
            if not between(d, 1, 10) or not (r <= hx <= c["length"]-r and r <= hy <= c["width"]-r):
                raise ValueError(f"{name} hole too close to the carrier edge.")
            for (other, other_d) in holes[:i]:
                if math.dist((hx, hy), other) < (d + other_d)/2 + 1:
                    raise ValueError(f"{name} holes overlap or lack clearance.")
        for (hx, hy), d in locating(cfg, name):
            if x-d/2 <= hx <= x+w+d/2 and y-d/2 <= hy <= y+h+d/2:
                raise ValueError(f"{name} locating or clamp hardware hits the board outline.")
        for (hx, hy), d in saddle_screws(cfg):
            for other, other_d in locating(cfg, name):
                if math.dist((hx, hy), other) < (d + other_d)/2 + 1:
                    raise ValueError(f"{name} saddle screw interferes with locating hardware.")


def locating(cfg, name):
    c = cfg["carrier"]
    return list(zip(cfg[name]["key_holes_xy"], c["pin_diameters"])) + [(c["clamp_xy"], c["clamp_diameter"])]


def saddle_screws(cfg):
    a, c = cfg["arms"], cfg["carrier"]
    return [((c["length"]/2 + sign*a["saddle_screw_spacing"]/2, c["width"]/2),
             a["saddle_pilot_diameter"]) for sign in (-1, 1)]


def generate(cfg, out):
    validate(cfg)
    out.mkdir(parents=True, exist_ok=True)
    a, p, c = cfg["arms"], cfg["pivot"], cfg["carrier"]
    sheet = Sheet("Hinge arms")
    for index, name in enumerate(("A", "B")):
        x, y = 24 + index*91, 46
        sheet.text(x, 39, f"{name} | {'fixed thigh' if name == 'A' else 'moving shin'}")
        sheet.rect(x, y, a["height"], a["length"])
        sheet.drill(x+a["height"]/2, y+a["pivot_from_end"], p["drill_diameter"])
        sy = y+a["pivot_from_end"]+a["saddle_center_from_pivot"]
        sheet.line((x, sy), (x+a["height"], sy), "#207580")
        sheet.text(x+a["height"]+2, sy, "Saddle centre")
    sheet.text(12, 234, f"Cut two blanks {a['length']} × {a['height']} × {a['depth']} mm. Pivot drill Ø{p['drill_diameter']} mm.")
    sheet.finish(out/"arms.svg")

    sheet = Sheet("Reference angle marks")
    ox, oy = 33, 196
    radius = cfg["scale"]["radius"]
    sheet.drill(ox, oy, p["drill_diameter"])
    sheet.text(33, 207, "Pivot centre")
    for degrees in range(0, 91, 5):
        t = math.radians(degrees)
        big = degrees in cfg["scale"]["angles_deg"]
        inner = 8 if big else radius-4
        sheet.line((ox+inner*math.cos(t), oy-inner*math.sin(t)),
                   (ox+radius*math.cos(t), oy-radius*math.sin(t)),
                   "#142c40", .45 if big else .2)
        if big:
            sheet.text(ox+(radius+5)*math.cos(t), oy-(radius+5)*math.sin(t), f"{degrees}°", 4.5)
    sheet.add(f'<path d="M {ox+radius} {oy} A {radius} {radius} 0 0 0 {ox} {oy-radius}" fill="none" stroke="#152d42" stroke-width=".25"/>')
    sheet.text(12, 220, "Align the centre to the pivot and the zero ray to the fixed arm datum.")
    sheet.text(12, 227, "Approach each mark from below and hold. Record an independent angle reading.")
    sheet.finish(out/"scale.svg")

    for name in ("A", "B"):
        item = cfg[name]
        sheet = Sheet(f"{name} sensor mount | {'fixed thigh (0x68)' if name == 'A' else 'moving shin (0x69)'}")
        for index, part in enumerate(("Removable carrier", "Fixed saddle")):
            x, y = 18 + 96*index, 54
            sheet.text(x, 44, part)
            sheet.rect(x, y, c["length"], c["width"])
            for (hx, hy), d in locating(cfg, name):
                sheet.drill(x+hx, y+hy, d)
            if index == 0:
                bx, by, w, h = item["outline_xywh"]
                sheet.rect(x+bx, y+by, w, h, "1 1")
                sheet.text(x+bx+2, y+by+h/2, f"{name}  +X →")
                for xy in item["board_holes_xy"]:
                    sheet.drill(x+xy[0], y+xy[1], item["board_hole_diameter"])
                for hx, hy in c["cable_holes_xy"]:
                    sheet.drill(x+hx, y+hy, c["cable_hole_diameter"])
            else:
                for (hx, hy), d in saddle_screws(cfg):
                    sheet.drill(x+hx, y+hy, d)
        sheet.text(12, 135, "Top view at 0°. Mark +X towards the right and +Y away from the observer.")
        sheet.text(12, 143, "Match carrier and saddle orientation before drilling. Confirm PCB sensor axes.")
        pin_a, pin_b = c["pin_diameters"]
        sheet.text(12, 155, f"Pins Ø{pin_a} and Ø{pin_b}. Match actual dowels and tune carrier clearance on scrap.")
        sheet.text(12, 163, f"Saddle screw pilots Ø{a['saddle_pilot_diameter']}. Clamp pilot/clearance per actual fastener.")
        sheet.text(12, 171, "Countersink saddle screws flush. Keep metal clear of PCB traces.")
        sheet.text(12, 179, "Two holes near the lead edge take a cable tie over the insulated cable.")
        sheet.text(12, 191, "Example PCB pattern. Regenerate after measuring both boards.")
        sheet.finish(out/f"mount-{name}.svg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dimensions", type=Path, default=HERE/"dimensions.json")
    parser.add_argument("--out", type=Path, default=HERE/"printable")
    args = parser.parse_args()
    generate(json.loads(args.dimensions.read_text(encoding="utf-8")), args.out)
