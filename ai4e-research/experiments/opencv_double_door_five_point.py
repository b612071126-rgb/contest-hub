#!/usr/bin/env python3
"""Ordered OpenCV pipeline: detect door symbol -> extract five anchors -> fit -> evaluate.

Inference reads drawing.png only. reference.svg is opened only after detection,
for instance and geometry evaluation.
"""
from __future__ import annotations
import argparse, importlib.util, json, math, re
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
import numpy as np

HERE=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location("structural",HERE/"opencv_double_door_structural_exp005.py")
STRUCT=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(STRUCT)

def dist(a,b): return math.hypot(a[0]-b[0],a[1]-b[1])
def sub(a,b): return (a[0]-b[0],a[1]-b[1])
def dot(a,b): return a[0]*b[0]+a[1]*b[1]
def cross(a,b): return a[0]*b[1]-a[1]*b[0]

def extract_five(arcs, pair):
    a,b=(arcs[i] for i in pair["arc_indices"])
    # The closest endpoint pair is the shared meeting point P2.
    combos=[(dist(x,y),ix,iy,x,y) for ix,x in enumerate(a["endpoints"])
            for iy,y in enumerate(b["endpoints"])]
    _,ix,iy,ea,eb=min(combos,key=lambda z:z[0])
    p2=((ea[0]+eb[0])/2,(ea[1]+eb[1])/2)
    p1=tuple(a["center"]); p3=tuple(b["center"])
    p4=tuple(a["endpoints"][1-ix]); p5=tuple(b["endpoints"][1-iy])
    # Canonicalize hinge order by image coordinates; preserve endpoint pairing.
    if (p3[1],p3[0]) < (p1[1],p1[0]):
        p1,p3,p4,p5=p3,p1,p5,p4
    axis=sub(p3,p1); length=math.hypot(*axis)
    if length<1: raise ValueError("degenerate hinge axis")
    u=(axis[0]/length,axis[1]/length); n=(-u[1],u[0])
    mid=((p1[0]+p3[0])/2,(p1[1]+p3[1])/2)
    # P2 is the midpoint of the two hinge centers. P4/P5 share one
    # perpendicular offset from the hinge axis (orientation-independent).
    p2_raw=p2
    p2_err=dist(p2_raw,mid)
    h1=dot(sub(p4,p1),n); h2=dot(sub(p5,p3),n)
    h=(h1+h2)/2
    # Select normal direction so the fitted endpoints lie on the observed side.
    if h<0: n=(-n[0],-n[1]); h=-h
    p2_fit=mid
    p4_fit=(p1[0]+n[0]*h,p1[1]+n[1]*h)
    p5_fit=(p3[0]+n[0]*h,p3[1]+n[1]*h)
    radius=(float(a["radius"])+float(b["radius"]))/2
    residuals={
      "shared_endpoint_gap_px":dist(ea,eb),
      "p2_midpoint_error_px":p2_err,
      "endpoint_perpendicular_error_px":(abs(dot(sub(p4,p1),u))+abs(dot(sub(p5,p3),u)))/2,
      "endpoint_offset_difference_px":abs(h1-h2),
      "radius_difference_px":abs(float(a["radius"])-float(b["radius"])),
      "hinge_spacing_error_px":abs(length-2*radius)
    }
    anchors={"P1":list(p1),"P2":list(p2_fit),"P3":list(p3),
             "P4":list(p4_fit),"P5":list(p5_fit)}
    return {"raw_anchors":{"P1":list(p1),"P2":list(p2_raw),"P3":list(p3),
                           "P4":list(p4),"P5":list(p5)},
            "anchors":anchors,"radius_px":radius,"fit_residuals":residuals,
            "arc_indices":pair["arc_indices"]}

def validate_five(f, radius):
    p={k:tuple(v) for k,v in f["anchors"].items()}
    p1,p2,p3,p4,p5=(p[k] for k in ("P1","P2","P3","P4","P5"))
    axis=sub(p3,p1); length=math.hypot(*axis); u=(axis[0]/length,axis[1]/length)
    r1,r3=dist(p1,p2),dist(p3,p2)
    e1,e3=dist(p1,p4),dist(p3,p5)
    orth1=abs(dot(sub(p2,p1),sub(p4,p1)))
    orth3=abs(dot(sub(p2,p3),sub(p5,p3)))
    tol=max(2.5,0.12*radius)
    checks={
      "P2_is_hinge_midpoint":dist(p2,((p1[0]+p3[0])/2,(p1[1]+p3[1])/2))<=1e-5,
      "equal_arc_radii":abs(r1-r3)<=tol,
      "leaf_lengths_match_arc_radii":abs(e1-radius)<=tol and abs(e3-radius)<=tol,
      "leaf_perpendicular_to_hinge_axis":orth1<=tol*radius and orth3<=tol*radius,
      "hinge_spacing_matches_two_radii":abs(length-2*radius)<=max(4,0.2*radius)
    }
    return {"checks":checks,"passed":all(checks.values()),
            "measurements":{"radius_left":r1,"radius_right":r3,
              "leaf_left":e1,"leaf_right":e3,"hinge_spacing":length}}

def svg_for(anchors,r):
    p={k:anchors[k] for k in anchors}
    p1,p2,p3,p4,p5=(p[k] for k in ("P1","P2","P3","P4","P5"))
    s1=1 if cross(sub(p2,p1),sub(p4,p1))>0 else 0
    s3=1 if cross(sub(p5,p3),sub(p2,p3))>0 else 0
    xs=[p[k][0] for k in p]; ys=[p[k][1] for k in p]
    pad=r*1.1; x0=min(xs)-pad; y0=min(ys)-pad
    w=max(xs)-min(xs)+2*pad; h=max(ys)-min(ys)+2*pad
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{x0} {y0} {w} {h}" fill="none" stroke="black" stroke-width="1.5">'
      f'<line x1="{p1[0]}" y1="{p1[1]}" x2="{p4[0]}" y2="{p4[1]}"/>'
      f'<line x1="{p3[0]}" y1="{p3[1]}" x2="{p5[0]}" y2="{p5[1]}"/>'
      f'<path d="M {p2[0]} {p2[1]} A {r} {r} 0 0 {s1} {p4[0]} {p4[1]}"/>'
      f'<path d="M {p5[0]} {p5[1]} A {r} {r} 0 0 {s3} {p2[0]} {p2[1]}"/></svg>')

def bbox_from_pair(arcs,pair):
    pts=[p for i in pair["arc_indices"] for p in arcs[i]["endpoints"]]
    xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
    return [min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)]

def svg_arc_center(x1,y1,rx,ry,phi,large,sweep,x2,y2):
    # SVG 1.1 endpoint-to-center conversion (radii are equal for this dataset).
    phi=math.radians(phi); cp,sp=math.cos(phi),math.sin(phi)
    dx=(x1-x2)/2; dy=(y1-y2)/2
    xp=cp*dx+sp*dy; yp=-sp*dx+cp*dy
    lam=xp*xp/(rx*rx)+yp*yp/(ry*ry)
    if lam>1:
        q=math.sqrt(lam); rx*=q; ry*=q
    num=max(0,rx*rx*ry*ry-rx*rx*yp*yp-ry*ry*xp*xp)
    den=rx*rx*yp*yp+ry*ry*xp*xp
    coef=(1 if large!=sweep else -1)*math.sqrt(num/den) if den else 0
    cxp=coef*(rx*yp/ry); cyp=coef*(-ry*xp/rx)
    cx=cp*cxp-sp*cyp+(x1+x2)/2
    cy=sp*cxp+cp*cyp+(y1+y2)/2
    return (cx,cy)

def reference_instances(svg_path):
    root=ET.parse(svg_path).getroot()
    elems=[e for e in root.iter() if e.attrib.get("data-semantic-name")=="double_leaf_door"]
    groups=[]
    for i in range(0,len(elems),4):
        chunk=elems[i:i+4]
        if len(chunk)!=4: continue
        lines=[]; arcs=[]
        for e in chunk:
            tag=e.tag.split("}")[-1]
            if tag=="line":
                a=(float(e.attrib["x1"]),float(e.attrib["y1"]))
                b=(float(e.attrib["x2"]),float(e.attrib["y2"]))
                lines.append((a,b))
            elif tag=="path":
                m=re.search(r"M\s*([-+\d.eE]+)[,\s]+([-+\d.eE]+)\s+A\s*([-+\d.eE]+)[,\s]+([-+\d.eE]+)[,\s]+([-+\d.eE]+)[,\s]+([01])[,\s]+([01])[,\s]+([-+\d.eE]+)[,\s]+([-+\d.eE]+)",e.attrib.get("d",""))
                if not m: continue
                x1,y1,rx,ry,phi,large,sweep,x2,y2=m.groups()
                vals=list(map(float,[x1,y1,rx,ry,phi,x2,y2])); x1,y1,rx,ry,phi,x2,y2=vals
                center=svg_arc_center(x1,y1,rx,ry,phi,int(large),int(sweep),x2,y2)
                arcs.append({"center":center,"ends":[(x1,y1),(x2,y2)],"radius":rx})
        if len(lines)!=2 or len(arcs)!=2: continue
        # The two arcs share P2; the other endpoints are P4/P5.
        combos=[(dist(x,y),i,j,x,y) for i,a in enumerate(arcs) for j,x in enumerate(a["ends"]) for y in arcs[1-i]["ends"]]
        _,ai,aj,shared_a,shared_b=min(combos,key=lambda z:z[0])
        arc0,arc1=arcs
        p1,p3=arc0["center"],arc1["center"]
        # Reorder centers by y then x; retain each arc's non-shared endpoint.
        def other(arc,shared):
            return min(arc["ends"],key=lambda p:dist(p,shared))
        # identify shared endpoints on each arc from the global closest pair
        allpairs=[(dist(x,y),i,j,x,y) for i,a in enumerate(arcs) for j,b in enumerate(arcs) if j>i for x in a["ends"] for y in b["ends"]]
        _,i,j,sa,sb=min(allpairs,key=lambda z:z[0])
        p2=((sa[0]+sb[0])/2,(sa[1]+sb[1])/2)
        p4=next(p for p in arcs[i]["ends"] if p is not sa) if False else max(arcs[i]["ends"],key=lambda p:dist(p,sa))
        p5=max(arcs[j]["ends"],key=lambda p:dist(p,sb))
        if (p3[1],p3[0]) < (p1[1],p1[0]): p1,p3,p4,p5=p3,p1,p5,p4
        groups.append({"anchors":{"P1":list(p1),"P2":list(p2),"P3":list(p3),"P4":list(p4),"P5":list(p5)},
          "bbox":[min(p[0] for line in lines for p in line),min(p[1] for line in lines for p in line),
                  max(p[0] for line in lines for p in line)-min(p[0] for line in lines for p in line),
                  max(p[1] for line in lines for p in line)-min(p[1] for line in lines for p in line)]})
    return groups

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True); ap.add_argument("--reference",required=True); ap.add_argument("--outdir",required=True)
    args=ap.parse_args(); out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)
    gray=cv2.imread(args.input,cv2.IMREAD_GRAYSCALE)
    if gray is None: raise RuntimeError("Cannot read input PNG")
    # STAGE 1: OpenCV symbol detection. No reference data enters this stage.
    arcs,edges=STRUCT.arc_candidates(gray,20,45)
    lines=STRUCT.line_candidates(gray)
    pairs=STRUCT.pair_arcs(arcs,lines)
    # STAGE 2: extract and fit five anchors from each detected symbol.
    detections=[]
    for index,pair in enumerate(pairs):
        try:
            fit=extract_five(arcs,pair)
            validation=validate_five(fit,fit["radius_px"])
            detections.append({"detection_id":index,"bbox":bbox_from_pair(arcs,pair),
              "score":pair["score"],"fit":fit,"validation":validation,
              "svg":svg_for(fit["anchors"],fit["radius_px"])})
        except (ValueError,ZeroDivisionError) as e:
            detections.append({"detection_id":index,"bbox":bbox_from_pair(arcs,pair),
              "score":pair["score"],"error":str(e)})
    # STAGE 3: reference SVG is read only now, for evaluation.
    gt=reference_instances(args.reference)
    pred_boxes=[d["bbox"] for d in detections]
    pred_records=[{"bbox":b} for b in pred_boxes]
    metrics=STRUCT.evaluate(pred_records, [g["bbox"] for g in gt])
    # Match each detection to one GT instance, then compare the five named points.
    unmatched=set(range(len(gt))); geometry=[]
    for d in detections:
        x,y,w,h=d["bbox"]; c=(x+w/2,y+h/2); choices=[]
        for gi in unmatched:
            gx,gy,gw,gh=gt[gi]["bbox"]; gc=(gx+gw/2,gy+gh/2)
            err=dist(c,gc)
            if err<=max(8,0.30*max(gw,gh)): choices.append((err,gi))
        if not choices: continue
        _,gi=min(choices); unmatched.remove(gi)
        if "fit" not in d: continue
        errs={k:dist(d["fit"]["anchors"][k],gt[gi]["anchors"][k]) for k in ("P1","P2","P3","P4","P5")}
        geometry.append({"prediction":d["detection_id"],"ground_truth":gi,
                         "anchor_errors_px":errs,"mean_anchor_error_px":sum(errs.values())/5,
                         "max_anchor_error_px":max(errs.values())})
    valid=sum(1 for d in detections if d.get("validation",{}).get("passed"))
    report={"experiment":"EXP-007","order":["opencv_detection","five_anchor_extraction_and_fit","reference_svg_evaluation"],
      "inference_input":args.input,"reference_usage":"evaluation_only_after_detection",
      "image_size":[int(gray.shape[1]),int(gray.shape[0])],
      "opencv_detector":"EXP-005 contour circle fit + arc pairing + LSD line support",
      "candidate_counts":{"arc_candidates":len(arcs),"line_candidates":len(lines),"detected_doors":len(detections)},
      "detection_metrics":metrics,"five_anchor_valid_count":valid,
      "five_anchor_geometry_comparisons":geometry,
      "anchor_error_summary":{"matched":len(geometry),
        "mean_px":sum(g["mean_anchor_error_px"] for g in geometry)/len(geometry) if geometry else None,
        "max_px":max((g["max_anchor_error_px"] for g in geometry),default=None)},
      "detections":detections,
      "metric_note":"Detection metrics use custom instance-center matching, not official contest scoring. Anchor error compares extracted/fitted anchors against independently parsed reference SVG geometry."}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    canvas=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    for g in gt:
        x,y,w,h=g["bbox"]; cv2.rectangle(canvas,(round(x),round(y)),(round(x+w),round(y+h)),(0,180,0),2)
    for d in detections:
        x,y,w,h=d["bbox"]; cv2.rectangle(canvas,(round(x),round(y)),(round(x+w),round(y+h)),(0,0,255),2)
        if "fit" in d:
            for name,pt in d["fit"]["anchors"].items():
                cv2.circle(canvas,tuple(round(v) for v in pt),3,(255,0,0),-1)
                cv2.putText(canvas,name,tuple(round(v) for v in pt),cv2.FONT_HERSHEY_SIMPLEX,.28,(255,0,0),1)
    cv2.imwrite(str(out/"five_anchor_overlay.png"),canvas)
    # Save individual reconstructed SVGs for visual inspection.
    for d in detections:
        if "svg" in d: (out/f"door_{d['detection_id']:02d}.svg").write_text(d["svg"])
    print(json.dumps({"detection_metrics":metrics,"five_anchor_valid_count":valid,
      "anchor_error_summary":report["anchor_error_summary"]},indent=2))

if __name__=="__main__": main()
