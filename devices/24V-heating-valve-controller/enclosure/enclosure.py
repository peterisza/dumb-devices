"""CadQuery 2.7 model for the two-screw heating valve enclosure, in millimetres.

Installed coordinates use +Y up and +Z out from the cabinet, with the PCB
underside at Z=0. The backplate registers the 76.50 × 28.95 mm routed PCB.
Run this script to regenerate both print STLs and the installed-frame STEP.
"""
from pathlib import Path

import cadquery as cq


WALL_Z = -6.0
PLATE_FRONT = -3.4
PCB_HOLES = ((-34.65, 1.0), (34.35, 1.0))
PCB_BOTTOM_Y = -15.25
PCB_GUIDE_GAP = 0.45
MOUNT_DIA = 3.45

CURB_X = 41.2
CURB_TOP = 16.75
CURB_FRONT = 1.65
HOOD_INNER_X = 41.65
HOOD_OUTER_X = 44.10
HOOD_INNER_TOP = 17.20
HOOD_FRONT = 20.40
HOOD_INSIDE_FRONT = 18.00
HOOD_REAR = -4.25
ROOF_BREAK_Z = 3.10
ROOF_BREAK_Y = 20.8705
REAR_ROOF_PITCH = 0.085
FRONT_ROOF_PITCH = 0.70
ROOF_WALL_Y = 3.05
CATCH_OUTLINE = [
    (41.05, -2.62), (CURB_X, -2.42), (41.99, -1.50),
    (41.99, -0.73), (CURB_X, 0.65), (41.05, 0.80),
]
CATCH_Y = (-21.20, -15.40)
RECESS_OUTLINE = [
    (41.50, -2.03), (HOOD_INNER_X, -2.03), (42.33, -1.18),
    (42.33, 0.25), (HOOD_INNER_X, 1.17), (41.50, 1.17),
]
RECESS_Y = (-21.66, -14.94)
HOOK_RAIL_SPAN = (21.00, 31.00)
HOOK_POCKET_SPAN = (20.45, 31.55)


def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, (x0, y0, z0))


def prism(points, vector):
    wire = cq.Wire.makePolygon([cq.Vector(*point) for point in points], close=True)
    return cq.Solid.extrudeLinear(wire, [], cq.Vector(*vector))


def yz(points, x0, x1):
    return prism([(x0, y, z) for y, z in points], (x1 - x0, 0, 0))


def xz(points, y0, y1):
    return prism([(x, y0, z) for x, z in points], (0, y1 - y0, 0))


def round_box(x0, x1, y0, y1, z0, z1, radius):
    return cq.Workplane(obj=box(x0, x1, y0, y1, z0, z1)).edges("|Z").fillet(radius).val()


def cylinder(x, y, z0, z1, diameter):
    return cq.Solid.makeCylinder(diameter / 2, z1 - z0, (x, y, z0))


def cone(x, y, z0, z1, d0, d1):
    return cq.Solid.makeCone(d0 / 2, d1 / 2, z1 - z0, (x, y, z0))


def detent():
    return xz(CATCH_OUTLINE, *CATCH_Y)


def roof_y(z):
    pitch = REAR_ROOF_PITCH if z < ROOF_BREAK_Z else FRONT_ROOF_PITCH
    return ROOF_BREAK_Y + pitch * (ROOF_BREAK_Z - z)


def make_backplate():
    plate = round_box(-CURB_X, CURB_X, -23.20, CURB_TOP, WALL_Z, PLATE_FRONT, 0.70)

    # Three-sided inner curb. Keep the entire bottom open for wire service.
    rim = round_box(-CURB_X, CURB_X, -22.85, CURB_TOP, PLATE_FRONT - 0.1, CURB_FRONT, 0.70)
    rim = rim.cut(box(-39.05, 39.05, -23.0, 14.55, PLATE_FRONT - 0.2, CURB_FRONT + 0.1))
    # Extend the 1:1 runoff slope to narrow the cable outlet. Bevel the
    # bottom of the sill nose where the wires pass it.
    sill = yz([(-23.20, -3.52), (-16.45, -3.52), (-22.22, 2.25),
               (-22.78, 2.25), (-23.20, 1.83)], -40.05, 40.05)

    # The flashing overhangs the sides and laps over the sloped hood roof.
    # Its open-ended drip groove has shallow flanks in the print pose.
    # A chamfer at the nose gives the hood room to swing. The inboard
    # underside limits how far the locked hood can lift.
    flashing = yz([
        (16.35, WALL_Z), (24.60, WALL_Z), (23.60, 2.40), (23.10, 2.90),
        (22.30, 2.90), (22.00, 2.60), (22.00, 2.35), (22.75, 1.30), (22.75, 1.05),
        (22.00, 0.00), (22.00, -4.88), (16.35, -4.88),
    ], -45.90, 45.90)
    # Two rigid rails rise under the roof pockets. The sloped faces print
    # from the cabinet-facing back, with solid roots above the PCB.
    rail = yz([
        (14.60, 0.20), (16.40, 0.20), (16.40, 1.30), (15.30, 3.28),
        (17.10, 5.60), (17.10, 5.80), (15.05, 5.93), (13.20, 6.00),
        (13.20, 3.05), (14.25, 1.65),
    ], *HOOK_RAIL_SPAN)
    plate = plate.fuse(rim, sill, flashing, rail, rail.mirror("YZ"))

    # The rear edges of the hood seat on the two cabinet-backed ledges.
    seat = round_box(40.10, 44.10, -22.00, 15.15, WALL_Z, HOOD_REAR, 1.10)
    catch = detent()
    plate = plate.fuse(seat, seat.mirror("YZ"), catch, catch.mirror("YZ"))

    # The two ledges locate the longer PCB while starting the screws. They
    # taper toward the front and stop behind the terminal wire openings.
    guide_y = PCB_BOTTOM_Y - PCB_GUIDE_GAP
    guide = yz([
        (guide_y - 3.8, PLATE_FRONT - 0.10), (guide_y, PLATE_FRONT - 0.10),
        (guide_y, 0.65), (guide_y - 0.70, 1.35),
        (guide_y - 1.65, 1.35), (guide_y - 3.8, -0.80),
    ], 28.0, 34.0)
    plate = plate.fuse(guide, guide.mirror("YZ"))

    for x, y in PCB_HOLES:
        pedestal = cone(x, y, PLATE_FRONT - 0.1, -2.20, 7.60, 6.80)
        pedestal = pedestal.fuse(cylinder(x, y, -2.26, 0, 6.80))
        plate = plate.fuse(pedestal)
        # Each screw passes through the PCB and pedestal into the cabinet.
        # The rear lead-in also gives a small recess for a sealant bead.
        hole = cylinder(x, y, WALL_Z - 0.1, 0.10, MOUNT_DIA)
        hole = hole.fuse(cone(x, y, WALL_Z - 0.04, WALL_Z + 0.80, 5.13, MOUNT_DIA))
        hole = hole.fuse(cone(x, y, -0.34, 0.06, MOUNT_DIA, 4.25))
        plate = plate.cut(hole)
    return plate.clean()


def make_hood():
    outer = yz([
        (-19.00, HOOD_FRONT), (roof_y(HOOD_FRONT), HOOD_FRONT),
        (ROOF_BREAK_Y, ROOF_BREAK_Z), (roof_y(HOOD_REAR), HOOD_REAR),
        (-22.85, HOOD_REAR), (-22.85, 9.00), (-24.95, 11.70), (-25.55, 12.70),
    ], -HOOD_OUTER_X, HOOD_OUTER_X)

    # Round the roof edges along both sides of the hood. The shallow rear
    # roof clears the flashing during installation and removal.
    roof_edges = [
        edge for edge in outer.Edges()
        if all(abs(v.Y - roof_y(v.Z)) < 1e-6 for v in edge.Vertices())
        and abs(edge.Vertices()[0].X - edge.Vertices()[-1].X) < 0.01
    ]
    outer = outer.fillet(1.55, roof_edges)

    # Ease the bed-face corners in about 29 degrees from the build direction.
    # The lower apron already has a sloped transition at the same face.
    side_bevel = xz([
        (43.48, HOOD_FRONT), (HOOD_OUTER_X + 0.1, HOOD_FRONT - 1.28),
        (45.0, HOOD_FRONT + 0.2), (43.28, HOOD_FRONT + 0.2),
    ], -26.0, 23.0)
    outer = outer.cut(side_bevel, side_bevel.mirror("YZ"))

    # Keep the inner ceiling level over the rear curb, then follow the
    # steeper roof with about 2.4 mm of wall measured normal to the slope.
    ceiling_break_z = ROOF_BREAK_Z + (ROOF_BREAK_Y - HOOD_INNER_TOP - ROOF_WALL_Y) / FRONT_ROOF_PITCH
    cavity = yz([
        (-29.0, HOOD_REAR - 0.2), (HOOD_INNER_TOP, HOOD_REAR - 0.2),
        (HOOD_INNER_TOP, ceiling_break_z), (roof_y(HOOD_INSIDE_FRONT) - ROOF_WALL_Y, HOOD_INSIDE_FRONT),
        (-17.81, HOOD_INSIDE_FRONT),
        (-22.40, 12.60), (-22.40, 12.05), (-29.0, 12.05),
    ], -HOOD_INNER_X, HOOD_INNER_X)
    # These broad grips give a purchase at the lower sides. A shallow
    # internal recess lets each sidewall relax after crossing its detent.
    grip_outline = round_box(43.15, 46.05, -22.45, -13.60, -1.85, 6.65, 1.42)
    grip_ramp = xz([
        (43.12, -1.85), (44.08, -1.85), (45.90, 0.50),
        (45.90, 3.75), (44.00, 6.65), (43.12, 6.65),
    ], -22.55, -13.50)
    grip = grip_outline.intersect(grip_ramp)
    recess = xz(RECESS_OUTLINE, *RECESS_Y)
    hood = outer.fuse(grip, grip.mirror("YZ"))
    hood = hood.cut(cavity, recess, recess.mirror("YZ"))

    # Continue the release ramp just behind each recess. The detents pass
    # a slightly narrower section and still settle into the full pocket.
    snap_land = xz([
        (41.75, -2.80), (HOOD_INNER_X, -2.80), (41.49, -2.50),
        (41.49, -2.23), (HOOD_INNER_X, -2.03), (41.75, -2.03),
    ], *RECESS_Y)

    # Extend the apron across the wire row, short of the flexible sidewalls.
    # Its section tapers as layers build up in the front-down print pose.
    outlet_lip = yz([
        (-22.40, 12.30), (-24.40, 12.30), (-23.90, 8.85),
        (-23.50, 8.45), (-22.55, 8.45), (-22.40, 8.60),
    ], -38.50, 38.50)
    hood = hood.fuse(outlet_lip, snap_land, snap_land.mirror("YZ"))

    # The hood tips under the flashing as the rails slide through these
    # rear entries. Closing the bottom captures each rail behind a shoulder.
    roof_lead_in = yz([
        (17.10, -4.45), (18.65, -4.45), (17.20, -0.60), (17.10, -0.60),
    ], -HOOD_INNER_X, HOOD_INNER_X)
    hook_shoulder = box(*HOOK_POCKET_SPAN, 15.65, 18.00, 2.40, 4.90)
    hook_entry = yz([
        (14.50, -4.45), (19.05, -4.45), (15.80, 3.28), (14.50, 3.28),
    ], *HOOK_POCKET_SPAN)
    hook_pocket = yz([
        (14.50, 3.28), (15.80, 3.28), (17.55, 5.60), (17.55, 5.80),
        (17.17, 6.25), (14.50, 6.25),
    ], *HOOK_POCKET_SPAN)
    hood = hood.fuse(hook_shoulder, hook_shoulder.mirror("YZ"))
    return hood.cut(roof_lead_in, hook_entry, hook_entry.mirror("YZ"),
                    hook_pocket, hook_pocket.mirror("YZ")).clean()


def print_pose(solid, front_down):
    if front_down:
        solid = solid.rotate((0, 0, 0), (0, 1, 0), 180)
    bounds = solid.BoundingBox()
    return solid.translate((
        -(bounds.xmin + bounds.xmax) / 2,
        -(bounds.ymin + bounds.ymax) / 2,
        HOOD_FRONT if front_down else -WALL_Z,
    ))


def export(directory):
    backplate = make_backplate()
    hood = make_hood()
    for name, solid, front_down in (
        ("backplate", backplate, False), ("hood", hood, True)
    ):
        if len(solid.Solids()) != 1 or not solid.isValid():
            raise RuntimeError(f"{name} must be one valid solid")
        print_pose(solid, front_down).exportStl(
            str(directory / f"{name}.stl"), tolerance=0.035, angularTolerance=0.075,
        )
    assembly = cq.Assembly(name="Heating valve controller enclosure - routed PCB")
    assembly.add(backplate, name="Wall backplate", color=cq.Color(0.23, 0.33, 0.40))
    assembly.add(hood, name="Removable splash hood", color=cq.Color(0.35, 0.56, 0.64))
    step = directory / "enclosure.step"
    assembly.export(str(step), exportType="STEP")
    step.write_text("\n".join(line.rstrip() for line in step.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    export(Path(__file__).resolve().parent)
