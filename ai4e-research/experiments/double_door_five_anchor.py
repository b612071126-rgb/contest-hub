#!/usr/bin/env python3
"""Deterministic five-anchor reconstruction for a symmetric double-swing door.

P1/P3: hinge centers on the common hinge axis.
P2: shared meeting point, exactly midway between P1 and P3.
P4/P5: terminal points on a line parallel to the hinge axis, mirrored
       around the perpendicular through P2.
The door may be horizontal, vertical, or rotated in the drawing.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
Point = tuple[float, float]

def dist(a: Point, b: Point) -> float:
    return math.hypot(a[0]-b[0], a[1]-b[1])

def sub(a: Point, b: Point) -> Point:
    return (a[0]-b[0], a[1]-b[1])

def dot(a: Point, b: Point) -> float:
    return a[0]*b[0]+a[1]*b[1]

def cross(a: Point, b: Point) -> float:
    return a[0]*b[1]-a[1]*b[0]

def validate(anchors: dict, tol: float = 1e-6) -> dict:
    pts={k:(float(anchors[k][0]),float(anchors[k][1])) for k in ("P1","P2","P3","P4","P5")}
    p1,p2,p3,p4,p5=(pts[k] for k in ("P1","P2","P3","P4","P5"))
    axis=sub(p3,p1); axis_len=dist(p1,p3)
    if axis_len<=tol: raise ValueError("Hinge axis has zero length.")
    axis_u=(axis[0]/axis_len,axis[1]/axis_len)
    normal=(-axis_u[1],axis_u[0])
    midpoint=((p1[0]+p3[0])/2,(p1[1]+p3[1])/2)
    scale=max(axis_len/2,1.0)
    midpoint_error=dist(midpoint,p2)
    if midpoint_error>tol*scale: raise ValueError(f"P2 is not the midpoint of P1/P3: {midpoint_error}")
    v_left=sub(p2,p1); v_right=sub(p2,p3)
    w_left=sub(p4,p1); w_right=sub(p5,p3)
    r_left,r_right=dist(v_left,(0.0,0.0)),dist(v_right,(0.0,0.0))
    if min(r_left,r_right)<=tol: raise ValueError("A door leaf has zero length.")
    # P4/P5 must be symmetric around P2 along the normal direction.
    e4=sub(p4,p2); e5=sub(p5,p2)
    endpoint_mid=((p4[0]+p5[0])/2,(p4[1]+p5[1])/2)
    endpoint_center_error=dist(endpoint_mid, (p2[0]+normal[0]*dot(((e4[0]+e5[0])/2,(e4[1]+e5[1])/2),normal),
                                               p2[1]+normal[1]*dot(((e4[0]+e5[0])/2,(e4[1]+e5[1])/2),normal)))
    endpoint_axis_offsets=[dot(e4,axis_u),dot(e5,axis_u)]
    symmetry_error=max(abs(endpoint_axis_offsets[0]+endpoint_axis_offsets[1]), abs(dot(e4,normal)-dot(e5,normal)))
    arc_left,arc_right=dist(p1,p4),dist(p3,p5)
    radius_errors=[abs(r_left-r_right),abs(r_left-arc_left),abs(r_right-arc_right)]
    angle_errors=[abs(dot(v_left,w_left)),abs(dot(v_right,w_right))]
    if symmetry_error>tol*scale: raise ValueError(f"P4/P5 violate mirror symmetry: {symmetry_error}")
    if max(radius_errors)>tol*scale: raise ValueError(f"Leaf/arc radii are inconsistent: {radius_errors}")
    if max(angle_errors)>tol*max(r_left*r_left,1.0): raise ValueError(f"Arc endpoints are not quarter-turns from leaf directions: {angle_errors}")
    return {
      "anchors":{k:list(v) for k,v in pts.items()},
      "checks":{"hinge_axis_midpoint":True,"endpoint_mirror_symmetry":True,
                "equal_leaf_lengths":True,"arc_radii_match_leaf_lengths":True,
                "quarter_turn_geometry":True},
      "measurements":{"leaf_length_px":r_left,"left_arc_radius_px":arc_left,
        "right_arc_radius_px":arc_right,"hinge_midpoint_error_px":midpoint_error,
        "endpoint_symmetry_error_px":symmetry_error,
        "radius_max_error_px":max(radius_errors)},
      "sweep_flags":[1 if cross(v_left,w_left)>0 else 0,
                     1 if cross(v_right,w_right)>0 else 0],
      "model_scope":"symmetric_double_swing_door_any_orientation"
    }

def svg_for(report: dict) -> str:
    p=report["anchors"]; p1,p2,p3,p4,p5=(p[k] for k in ("P1","P2","P3","P4","P5"))
    r=report["measurements"]["leaf_length_px"]; s1,s2=report["sweep_flags"]
    xs=[p1[0],p2[0],p3[0],p4[0],p5[0]]; ys=[p1[1],p2[1],p3[1],p4[1],p5[1]]
    margin=max(r*.05,1.0); min_x,max_x=min(xs)-margin,max(xs)+margin
    min_y,max_y=min(ys)-margin,max(ys)+margin; width,height=max_x-min_x,max_y-min_y
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{min_x} {min_y} {width} {height}">\\n'
      f'  <line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="black"/>\\n'
      f'  <line x1="{p3[0]}" y1="{p3[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="black"/>\\n'
      f'  <path d="M {p2[0]} {p2[1]} A {r} {r} 0 0 {s1} {p4[0]} {p4[1]}" fill="none" stroke="black"/>\\n'
      f'  <path d="M {p2[0]} {p2[1]} A {r} {r} 0 0 {s2} {p5[0]} {p5[1]}" fill="none" stroke="black"/>\\n</svg>\\n')

def main() -> None:
    ap=argparse.ArgumentParser()
    ap.add_argument("--anchors",required=True); ap.add_argument("--svg-out",required=True); ap.add_argument("--report-out",required=True)
    args=ap.parse_args(); anchors=json.loads(Path(args.anchors).read_text(encoding="utf-8"))
    report=validate(anchors); Path(args.svg_out).parent.mkdir(parents=True,exist_ok=True); Path(args.report_out).parent.mkdir(parents=True,exist_ok=True)
    Path(args.svg_out).write_text(svg_for(report),encoding="utf-8")
    Path(args.report_out).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\\n",encoding="utf-8")
if __name__=="__main__": main()
