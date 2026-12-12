"""Check the lab openings and draw probe maps using KiCad 10's Python."""
import argparse
import csv
from math import hypot, sin, cos, pi
from pathlib import Path
from xml.sax.saxutils import escape

import pcbnew as k

MM = 1_000_000
SIDES = {"B": (k.B_Cu, k.B_Mask, "back"), "F": (k.F_Cu, k.F_Mask, "front")}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def copper(board, layer, net):
    """Union tracks, vias and filled zones. A probe cannot depend on pad solder."""
    shape = k.SHAPE_POLY_SET()
    for zone in board.Zones():
        if zone.GetNetname() == net and zone.IsOnLayer(layer):
            shape.BooleanAdd(zone.GetFilledPolysList(layer))
    for track in board.GetTracks():
        if track.GetNetname() == net and track.IsOnLayer(layer):
            part = k.SHAPE_POLY_SET()
            track.TransformShapeToPolygon(part, layer, 0, 500, k.ERROR_INSIDE)
            shape.BooleanAdd(part)
    shape.Simplify()
    return shape


def points(board, lab, side, outline, holes):
    layer, mask, _ = SIDES[side]
    circles = {(g.GetCenter().x, g.GetCenter().y): g.GetRadius()
               for g in board.GetDrawings()
               if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == mask
               and g.GetShape() == k.SHAPE_T_CIRCLE and g.IsSolidFill() and not g.GetWidth()}
    nets = {}
    out = []
    with (lab / 'points.csv').open() as stream:
        for row in csv.DictReader(stream):
            check(row["side"] in SIDES, row)
            if row["side"] != side:
                continue
            x, y, d = [round(float(row[key])*MM) for key in ("x_mm", "y_mm", "diameter_mm")]
            check(d == MM // 2, f"Expected a 0.50 mm opening at {row}")
            p = k.VECTOR2I(x, y)
            net = row["net"]
            check(circles.pop((x, y), 0)*2 == d, f"Mask mismatch at {row}")
            if net not in nets:
                nets[net] = copper(board, layer, net)
            poly = nets[net]
            lo, hi = 0, 10*MM
            while hi-lo>1:
                mid = (lo+hi)//2
                if poly.PointOnEdge(p,mid):
                    hi = mid
                else:
                    lo = mid
            margin = hi - d/2
            # KiCad integer polygon edges can round inward by one nanometre.
            check(poly.Contains(p) and margin + 1 >= 0.075*MM, f"Copper margin {margin/MM} at {row}")
            check(outline.Contains(p) and not outline.PointOnEdge(p, int(d/2)), f"Edge at {row}")
            for hx, hy, drill in holes:
                check(hypot(hx-x, hy-y) > (d+drill)/2, f"Drill at {row}")
            out.append((row["id"], net, x, y, d, margin))
    check(not circles, f"Unlisted round mask openings {circles}")
    return out


def draw(path, outline, holes, side, rows):
    """Flip about the vertical axis for the back. Keep the top edge at the top."""
    bb = outline.BBox()
    w, h = bb.GetWidth(), bb.GetHeight()
    scale = min(660/w, 620/h)
    def xy(x, y):
        dx = x - bb.GetCenter().x
        return (500 + (-dx if side == 'B' else dx)*scale, 375 + (y-bb.GetCenter().y)*scale)
    def ring(chain):
        ps = [chain.CPoint(i) for i in range(chain.PointCount())]
        return 'M' + ' '.join('%.2f,%.2f' % xy(pt.x, pt.y) for pt in ps) + 'Z'
    edges = [ring(outline.Outline(i)) + ''.join(ring(outline.Hole(i, j))
             for j in range(outline.HoleCount(i))) for i in range(outline.OutlineCount())]
    _, _, name = SIDES[side]
    title = escape(path.parent.parent.name + '  /  ' + name + ' view')
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="750" viewBox="0 0 1000 750">',
           f'<title>{title}</title>', '<rect width="1000" height="750" fill="#faf9f5"/>',
           '<g font-family="Helvetica,Arial,sans-serif" fill="#202c31">',
           f'<text x="26" y="35" font-size="24" font-weight="bold">{title}</text>',
           f'<path d="{" ".join(edges)}" fill="#104841" fill-rule="evenodd"/>']
    for hx, hy, d in holes:
        x, y = xy(hx, hy)
        color = '#eef1e8' if d > .6*MM else '#549182'
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{d*scale/2:.2f}" fill="{color}"/>')
    dots = [(xy(x,y), tag, net, d) for tag,net,x,y,d,_ in rows]
    labels = []
    obstacles = [(xy(x, y), d*scale/2) for x,y,d in holes if d>.6*MM]
    obstacles += [(pos, max(4, d*scale/2)) for pos,_,_,d in dots]
    for i, ((x,y), tag,net,d) in enumerate(dots):
        # Put a number close to each window without covering other windows or pins.
        tx = 22 if i < (len(dots)+1)//2 else 848
        ty = 375 + ((i % ((len(dots)+1)//2))-((len(dots)+1)//2-1)/2)*min(74,1080/len(dots))
        svg.extend([f'<text x="{tx}" y="{ty-2:.2f}" font-size="18" font-weight="bold">{tag}</text>',
                    f'<text x="{tx}" y="{ty+16:.2f}" font-size="15">{escape(net)}</text>'])
        def free(a,b):
            return min([w*scale/2-abs(a-500),h*scale/2-abs(b-375)] +
                       [hypot(a-hx,b-hy)-r for (hx,hy),r in obstacles+labels])
        options = [(x+dist*cos(i*pi/8),y+dist*sin(i*pi/8)) for dist in (26,34,45,58)
                   for i in range(16)]
        a,b = max(options, key=lambda pt: min(free(*pt),19)-.18*hypot(pt[0]-x,pt[1]-y))
        check(free(a,b)>12, f"Label collision at {path}, {tag}")
        labels.append(((a,b),13))
        length = hypot(a-x,b-y)
        u,v = 1.25*(b-y)/length, 1.25*(x-a)/length
        tip = ' '.join('%.2f,%.2f' % pt for pt in ((x+u,y+v),(a+u,b+v),(a-u,b-v),(x-u,y-v)))
        svg.extend([f'<polygon points="{tip}" fill="#ffca42"/>',
                    f'<circle cx="{a:.2f}" cy="{b:.2f}" r="12" fill="#ffca42"/>',
                    f'<text x="{a:.2f}" y="{b+5:.2f}" font-size="15" font-weight="bold" text-anchor="middle" fill="#10252e">{tag[2:]}</text>'])
    for (x,y), tag,net,d in dots:
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{max(3,d*scale/2):.2f}" fill="#ffca42" stroke="#ffffff" stroke-width="1"/>')
    direction = 'Back viewed directly, KiCad X increases to the left' if side=='B' else 'Component side, KiCad X increases to the right'
    svg += [f'<text x="26" y="730" font-size="17">{direction}. Use points.csv for dimensions.</text>', '</g></svg>']
    path.write_text('\n'.join(svg)+'\n')


def audit(path, render):
    lab = path.parent / 'lab'
    b = k.LoadBoard(str(path.resolve()))
    k.ZONE_FILLER(b).Fill(b.Zones(), False)
    outline = k.SHAPE_POLY_SET()
    check(b.GetBoardPolygonOutlines(outline, False), path)
    holes = [(v.GetPosition().x,v.GetPosition().y,v.GetDrillValue())
             for v in b.GetTracks() if v.GetClass() == 'PCB_VIA']
    holes.extend((p.GetPosition().x,p.GetPosition().y,max(p.GetDrillSize().x,p.GetDrillSize().y))
                 for p in b.GetPads() if p.GetDrillSize().x)
    ids = set()
    for side, (_, _, name) in SIDES.items():
        rows = points(b,lab,side,outline,holes)
        for row in rows:
            check(row[0] and row[0] not in ids, row)
            ids.add(row[0])
        if rows:
            print(path.stem, name, len(rows), 'minimum copper margin %.4f mm' % (min(r[-1] for r in rows)/MM),flush=True)
            if render:
                draw(lab/(name+'.svg'),outline,holes,side,rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draw',action='store_true',help='write SVG maps beside points.csv')
    parser.add_argument('boards',nargs='*',type=Path)
    args = parser.parse_args()
    paths = args.boards or sorted(m.parent.parent/(m.parent.parent.name+'.kicad_pcb')
                                  for m in Path('devices').glob('**/lab/points.csv'))
    check(paths, "No lab maps found")
    for path in paths:
        audit(path,args.draw)
