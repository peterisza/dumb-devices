// Pinch tool for the four ROCKS rear-loading enclosures. Dimensions in mm.
// X spans the enclosure. The jaws open toward negative Y in the print plane.
jaw_x = 20.25;
tool_depth = 12.80;
pad_reach = 2.60;
spring_thickness = 2.30;
bridge_thickness = 4.10;
curve_steps = 24;

// Start tangent to the jaws and end tangent to the middle of the bridge.
leg = [[22.45,0],[22.45,12],[29.00,18],[29.00,29]];
shoulder = [[29.00,29],[29.00,40],[19.00,46],[0,46]];

function bezier(p,t) =
    (1-t)*(1-t)*(1-t)*p[0] + 3*(1-t)*(1-t)*t*p[1] +
    3*(1-t)*t*t*p[2] + t*t*t*p[3];

function spring_edge(p,t,thickness,side) =
    let(tangent = bezier(p,t+0.001)-bezier(p,t-0.001),
        normal = [tangent.y,-tangent.x]/norm(tangent))
    bezier(p,t) + side*thickness/2*normal;

function right_edge(side) = concat(
    [for (i=[0:curve_steps])
        spring_edge(leg,i/curve_steps,spring_thickness,side)],
    [for (i=[1:curve_steps])
        let(t = i/curve_steps)
        spring_edge(shoulder,t,(1-t)*spring_thickness+t*bridge_thickness,side)]
);

function full_edge(side) =
    let(right = right_edge(side))
    concat(right,[for (i=[len(right)-2:-1:0]) [-right[i].x,right[i].y]]);

module frame() {
    inside = full_edge(-1);
    linear_extrude(tool_depth)
        polygon(concat(full_edge(1),[for (i=[len(inside)-1:-1:0]) inside[i]]));
}

module jaw() {
    // The shallow ridge stops against the shell.
    linear_extrude(tool_depth)
        polygon([[22.90,-3.00],[23.75,-1.85],[23.75,4.50],
                 [21.35,4.50],[20.80,2.65],[jaw_x,0.40],
                 [jaw_x,-0.40],[20.80,-2.65],[21.30,-3.00]]);
}

module blunt_diamond(x,half,clip) {
    multmatrix([[0,0,1,x],[1,0,0,0],[0,1,0,tool_depth/2],[0,0,0,1]])
        linear_extrude(0.02)
            scale([1,1.04])
                polygon([[half-clip,clip],[clip,half-clip],[-clip,half-clip],
                         [clip-half,clip],[clip-half,-clip],[-clip,clip-half],
                         [clip,clip-half],[half-clip,-clip]]);
}

module press_pad() {
    intersection() {
        // Keep the contact face vertical and square to the squeeze direction.
        hull() {
            blunt_diamond(jaw_x-pad_reach,2.35,0.25);
            blunt_diamond(jaw_x+0.80,2.85,0.25);
        }
        // Build the underside at just under 45 degrees. The wall of the
        // jaw supports the first layer of the ramp across the whole pad.
        edge_z = tool_depth/2-2.40;
        translate([jaw_x,3.10,edge_z]) rotate([90,0,0])
            linear_extrude(6.20)
                polygon([[-4.0,4.08],[1.0,-1.02],[1.0,6.0],[-4.0,6.0]]);
    }
}

union() {
    frame();
    for (side=[-1,1]) scale([side,1,1]) {
        jaw();
        press_pad();
    }
}
