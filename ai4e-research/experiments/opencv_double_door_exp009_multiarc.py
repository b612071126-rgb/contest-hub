#!/usr/bin/env python3
"""EXP-009: multi-arc recovery from compound connected contours.

The EXP-005 detector remains untouched as the baseline. This experiment adds
an independent multi-model RANSAC route for contours that may contain more
than one arc, including contours rejected by the old perimeter gate.
Reference SVG is used only by the evaluator, never by image detection.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import cv2
import numpy as np
import opencv_double_door_structural as B


def circle3(p1, p2, p3):
    (x1,y1),(x2,y2),(x3,y3)=p1,p2,p3
    d=2*(x1*(y2-y3)+x2*(y3-y1)+x3*(y1-y2))
    if abs(d)<1e-6: return None
    ux=((x1*x1+y1*y1)*(y2-y3)+(x2*x2+y2*y2)*(y3-y1)+(x3*x3+y3*y3)*(y1-y2))/d
    uy=((x1*x1+y1*y1)*(x3-x2)+(x2*x2+y2*y2)*(x1-x3)+(x3*x3+y3*y3)*(x2-x1))/d
    return float(ux),float(uy),float(math.hypot(x1-ux,y1-uy))


def fit_one_arc(points, rng, min_radius, max_radius, iterations=1200):
    pts=np.asarray(points,dtype=np.float64).reshape(-1,2)
    if len(pts)<18: return None
    best=None
    for _ in range(iterations):
        ids=rng.choice(len(pts),3,replace=False)
        model=circle3(*pts[ids])
        if model is None: continue
        cx,cy,r=model
        if not min_radius<=r<=max_radius: continue
        residual=np.abs(np.hypot(pts[:,0]-cx,pts[:,1]-cy)-r)
        ids_in=np.flatnonzero(residual<1.6)
        if best is None or len(ids_in)>len(best[0]):
            best=(ids_in,cx,cy,r)
    if best is None or len(best[0])<20: return None
    q=pts[best[0]]
    x,y=q[:,0],q[:,1]
    A=np.column_stack((2*x,2*y,np.ones_like(x))); b=x*x+y*y
    try: cx,cy,c=np.linalg.lstsq(A,b,rcond=None)[0]
    except np.linalg.LinAlgError: return None
    r2=c+cx*cx+cy*cy
    if r2<=0: return None
    radius=math.sqrt(r2)
    residual=np.abs(np.hypot(q[:,0]-cx,q[:,1]-cy)-radius)
    q=q[residual<2.0]
    if len(q)<18 or not min_radius<=radius<=max_radius: return None
    angles=np.mod(np.arctan2(q[:,1]-cy,q[:,0]-cx),2*np.pi)
    order=np.argsort(angles)
    gaps=np.diff(np.r_[angles[order],angles[order[0]]+2*np.pi])
    k=int(np.argmax(gaps))
    span=float(np.degrees(2*np.pi-gaps[k]))
    ia=order[(k+1)%len(order)]; ib=order[k]
    return {"center":[float(cx),float(cy)],"radius":float(radius),
            "fit_error":float(np.median(residual)),"span_deg":span,
            "endpoints":[q[ia].tolist(),q[ib].tolist()],
            "inlier_points":int(len(q))}


def multi_arc_candidates(gray, min_radius=20, max_radius=45):
    blurred=cv2.GaussianBlur(gray,(3,3),0.7)
    edges=cv2.Canny(blurred,35,110)
    binary=(edges>0).astype(np.uint8)*255
    hmask=cv2.morphologyEx(binary,cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT,(45,1)))
    vmask=cv2.morphologyEx(binary,cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT,(1,45)))
    curved=cv2.subtract(binary,cv2.bitwise_or(hmask,vmask))
    contours,_=cv2.findContours(curved,cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)
    arcs=[]; trace=[]
    for ci,cnt in enumerate(contours):
        x,y,w,h=cv2.boundingRect(cnt)
        perimeter=float(cv2.arcLength(cnt,False))
        if not (18<=w<=85 and 18<=h<=85 and 20<=perimeter<=650):
            continue
        remaining=np.asarray(cnt,dtype=np.float64).reshape(-1,2)
        rng=np.random.default_rng(9000+ci)
        component_arcs=[]
        for model_i in range(3):
            fit=fit_one_arc(remaining,rng,min_radius,max_radius)
            if fit is None: break
            # A circular fit is only an arc candidate if its angular support
            # is within the same range used by the baseline detector.
            if not 35<=fit["span_deg"]<=140: break
            fit["contour_bbox"]=[x,y,w,h]
            fit["contour_index"]=ci
            fit["model_index"]=model_i
            # Avoid emitting the same circle twice from overlapping edge traces.
            if any(math.dist(fit["center"],a["center"])<4 and
                   abs(fit["radius"]-a["radius"])<3 for a in component_arcs):
                break
            component_arcs.append(fit)
            # Remove the fitted circle's inliers before searching for another arc.
            dist=np.abs(np.hypot(remaining[:,0]-fit["center"][0],
                                 remaining[:,1]-fit["center"][1])-fit["radius"])
            keep=dist>=2.0
            if int(np.count_nonzero(keep))<18: break
            remaining=remaining[keep]
        arcs.extend(component_arcs)
        if component_arcs:
            trace.append({"contour_index":ci,"bbox":[x,y,w,h],
                          "perimeter":perimeter,"arc_models":len(component_arcs),
                          "fits":component_arcs})
    return arcs,curved,{"raw_contours":len(contours),
                        "multi_arc_contours":len(trace),
                        "multi_arc_trace":trace}


def deduplicate_arcs(arcs, tolerance=4.0):
    kept=[]
    for a in arcs:
        duplicate=False
        for b in kept:
            if math.dist(a["center"],b["center"])<=tolerance and abs(a["radius"]-b["radius"])<=3.0:
                duplicate=True; break
        if not duplicate: kept.append(a)
    return kept


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True)
    ap.add_argument("--reference",required=True)
    ap.add_argument("--outdir",required=True)
    ap.add_argument("--min-radius",type=float,default=20)
    ap.add_argument("--max-radius",type=float,default=45)
    args=ap.parse_args()
    out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)
    gray=cv2.imread(args.input,cv2.IMREAD_GRAYSCALE)
    if gray is None: raise RuntimeError("Cannot read PNG input")
    gt=B.gt_instances(Path(args.reference))
    lines=B.line_candidates(gray)

    base_arcs,_=B.arc_candidates(gray,args.min_radius,args.max_radius)
    base_preds=B.pair_arcs(base_arcs,lines)
    rescue_arcs,curved,trace=multi_arc_candidates(gray,args.min_radius,args.max_radius)
    rescue_arcs=deduplicate_arcs(rescue_arcs)
    hybrid_arcs=deduplicate_arcs(base_arcs+rescue_arcs)
    rescue_preds=B.pair_arcs(rescue_arcs,lines)
    hybrid_preds=B.pair_arcs(hybrid_arcs,lines)

    metrics={"baseline_EXP005":B.evaluate(base_preds,gt),
             "multi_arc_only":B.evaluate(rescue_preds,gt),
             "baseline_plus_multi_arc":B.evaluate(hybrid_preds,gt)}
    target_rows=[]
    for gi,g in enumerate(gt):
        gx,gy,gw,gh=g; cx,cy=gx+gw/2,gy+gh/2
        target_rows.append({"gt_index":gi+1,"gt_center":[cx,cy],
          "baseline_nearest_distance":min([math.dist((p["center"][0],p["center"][1]),(cx,cy)) for p in base_preds],default=None),
          "hybrid_nearest_distance":min([math.dist((p["center"][0],p["center"][1]),(cx,cy)) for p in hybrid_preds],default=None),
          "is_baseline_fn":not any(m["ground_truth"]==gi for m in metrics["baseline_EXP005"]["matches"]),
          "is_hybrid_fn":not any(m["ground_truth"]==gi for m in metrics["baseline_plus_multi_arc"]["matches"])})
    report={"experiment":"EXP-009","method":"multi_model_ransac_on_compound_contours",
      "input":args.input,"reference_evaluation_only":args.reference,
      "image_size":[int(gray.shape[1]),int(gray.shape[0])],
      "parameters":{"radii":[args.min_radius,args.max_radius],
        "max_component_perimeter":650,"ransac_iterations_per_model":1200,
        "max_arc_models_per_contour":3,"inlier_threshold_px":1.6,
        "refine_threshold_px":2.0,"accepted_arc_span_deg":[35,140],
        "baseline_detector_unchanged":True},
      "candidate_counts":{"baseline_arcs":len(base_arcs),"rescue_arcs":len(rescue_arcs),
        "hybrid_arcs":len(hybrid_arcs),"line_candidates":len(lines),
        "raw_contours":trace["raw_contours"],"multi_arc_contours":trace["multi_arc_contours"]},
      "metrics":metrics,"per_ground_truth":target_rows,
      "trace":trace["multi_arc_trace"],
      "metric_note":"Custom instance-center proxy; reference SVG is evaluator-only; not official competition scoring."}
    (out/"exp009_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    overlay=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    for x,y,w,h in gt:
        cv2.rectangle(overlay,(round(x),round(y)),(round(x+w),round(y+h)),(0,180,0),2)
    for p in base_preds:
        x,y,w,h=p["bbox"]; cv2.rectangle(overlay,(round(x),round(y)),(round(x+w),round(y+h)),(0,0,255),2)
    for p in hybrid_preds:
        x,y,w,h=p["bbox"]; cv2.rectangle(overlay,(round(x),round(y)),(round(x+w),round(y+h)),(255,0,0),1)
    for a in rescue_arcs:
        x,y=a["center"]; cv2.circle(overlay,(round(x),round(y)),round(a["radius"]),(255,120,0),1)
    cv2.imwrite(str(out/"exp009_overlay.png"),overlay)
    cv2.imwrite(str(out/"exp009_curved_edges.png"),curved)
    print(json.dumps({"candidate_counts":report["candidate_counts"],"metrics":metrics,
                      "per_ground_truth":target_rows},indent=2))


if __name__=="__main__": main()
