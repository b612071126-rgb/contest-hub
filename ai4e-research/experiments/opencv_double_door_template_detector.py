#!/usr/bin/env python3
"""OpenCV template-based detector for double-leaf door symbols in sample 001.

The detector reads PNG only. The reference SVG is consumed only by the
separate evaluation stage to produce instance-level metrics.
"""
from __future__ import annotations
import argparse, json, math, re
from pathlib import Path
import cv2
import numpy as np
import xml.etree.ElementTree as ET


def make_template() -> np.ndarray:
    # CAD convention prior: two opposing quarter-circle swing arcs and two
    # short leaf segments. Canonical footprint 32 x 64 px.
    t = np.full((66, 34), 255, np.uint8)
    cv2.line(t, (1, 1), (32, 1), 0, 2, cv2.LINE_AA)
    cv2.line(t, (32, 64), (1, 64), 0, 2, cv2.LINE_AA)
    cv2.ellipse(t, (1, 1), (31, 31), 0, 0, 90, 0, 2, cv2.LINE_AA)
    cv2.ellipse(t, (32, 64), (31, 31), 180, 0, 90, 0, 2, cv2.LINE_AA)
    return t


def rotated_templates(t: np.ndarray):
    for k in range(4):
        r = np.rot90(t, k).copy()
        yield k * 90, r
        yield f"mirror{k*90}", cv2.flip(r, 1)


def nms(boxes, scores, threshold=0.35):
    if not boxes:
        return []
    order = np.argsort(scores)[::-1]
    keep = []
    while len(order):
        i = int(order[0]); keep.append(i)
        rest = []
        ax, ay, aw, ah = boxes[i]
        for j in order[1:]:
            bx, by, bw, bh = boxes[int(j)]
            xx1, yy1 = max(ax,bx), max(ay,by)
            xx2, yy2 = min(ax+aw,bx+bw), min(ay+ah,by+bh)
            inter = max(0,xx2-xx1)*max(0,yy2-yy1)
            union = aw*ah+bw*bh-inter
            if union <= 0 or inter/union < threshold:
                rest.append(int(j))
        order = np.array(rest, dtype=int)
    return keep


def gt_instances(svg_path: Path):
    root = ET.parse(svg_path).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    elems = [e for e in root if e.attrib.get("data-semantic-name") == "double_leaf_door"]
    groups = []
    # In the provided reference each symbol is represented by 4 consecutive
    # primitives: two leaf lines and two quarter-circle arcs.
    for i in range(0, len(elems), 4):
        chunk = elems[i:i+4]
        if len(chunk) != 4:
            continue
        line_pts = []
        for e in chunk:
            if e.tag.endswith("line"):
                line_pts.extend([(float(e.attrib["x1"]), float(e.attrib["y1"])),
                                 (float(e.attrib["x2"]), float(e.attrib["y2"]))])
        if len(line_pts) != 4:
            continue
        xs=[p[0] for p in line_pts]; ys=[p[1] for p in line_pts]
        # The two leaf-line segments delimit the full symbol footprint.
        # The quarter-circle arcs remain inside this rectangular envelope.
        w=max(xs)-min(xs); h=max(ys)-min(ys)
        if w < 1 or h < 1: continue
        groups.append([min(xs),min(ys),w,h])
    return groups


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True)
    ap.add_argument("--reference",required=True)
    ap.add_argument("--outdir",required=True)
    ap.add_argument("--threshold",type=float,default=0.25)
    args=ap.parse_args()
    out=Path(args.outdir); out.mkdir(parents=True,exist_ok=True)
    gray=cv2.imread(args.input,cv2.IMREAD_GRAYSCALE)
    if gray is None: raise RuntimeError("Cannot read input PNG")
    template=make_template()
    all_boxes=[]; all_scores=[]; all_meta=[]
    # Restrict to a narrow set of scales around the CAD symbol's nominal size.
    for scale in (0.90,0.95,1.00,1.05,1.10):
        scaled=cv2.resize(template,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_CUBIC)
        for orient,t in rotated_templates(scaled):
            if t.shape[0]>gray.shape[0] or t.shape[1]>gray.shape[1]: continue
            response=cv2.matchTemplate(gray,t,cv2.TM_CCOEFF_NORMED)
            # Keep spatial local maxima rather than every above-threshold pixel.
            dilated=cv2.dilate(response,np.ones((5,5),np.uint8))
            ys,xs=np.where((response>=args.threshold) & (response>=dilated-1e-6))
            ranked=sorted(((float(response[y,x]),int(x),int(y)) for x,y in zip(xs,ys)),reverse=True)[:500]
            for score,x,y in ranked:
                all_boxes.append([x,y,t.shape[1],t.shape[0]])
                all_scores.append(score)
                all_meta.append({"orientation":orient,"scale":scale})
    # Bound NMS cost while retaining the strongest candidates across transforms.
    if len(all_scores)>2500:
        top=np.argsort(all_scores)[-2500:]
        all_boxes=[all_boxes[int(i)] for i in top]
        all_scores=[all_scores[int(i)] for i in top]
        all_meta=[all_meta[int(i)] for i in top]
    keep=nms(all_boxes,all_scores,0.25)
    preds=[]
    for i in keep:
        x,y,w,h=all_boxes[i]
        preds.append({"bbox":[x,y,w,h],"score":all_scores[i],**all_meta[i]})
    preds.sort(key=lambda p:p["score"],reverse=True)
    gt=gt_instances(Path(args.reference))
    # Greedy one-to-one matching by center distance, with a size-normalized
    # tolerance. This is a local proxy metric, not the contest's official score.
    unmatched=set(range(len(gt))); matches=[]
    for pi,p in enumerate(preds):
        x,y,w,h=p["bbox"]; pc=(x+w/2,y+h/2)
        candidates=[]
        for gi in unmatched:
            gx,gy,gw,gh=gt[gi]; gc=(gx+gw/2,gy+gh/2)
            d=math.hypot(pc[0]-gc[0],pc[1]-gc[1])
            lim=max(8.0,0.30*max(gw,gh))
            if d<=lim: candidates.append((d,gi))
        if candidates:
            d,gi=min(candidates)
            unmatched.remove(gi); matches.append({"prediction":pi,"ground_truth":gi,"center_error_px":d})
    tp=len(matches); fp=len(preds)-tp; fn=len(gt)-tp
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    report={
      "task":"opencv_double_leaf_door_detection_sample001",
      "input":str(args.input),"reference":str(args.reference),
      "image_size":[int(gray.shape[1]),int(gray.shape[0])],
      "detector":"multi_orientation_multiscale_cv2_matchTemplate",
      "threshold":args.threshold,"scales":[0.90,0.95,1.0,1.05,1.10],
      "template_size":[int(template.shape[1]),int(template.shape[0])],
      "ground_truth_instances":len(gt),"predicted_instances":len(preds),
      "matched_instances":tp,"false_positives":fp,"false_negatives":fn,
      "precision":precision,"recall":recall,"f1":f1,
      "matches":matches,"predictions":preds,"ground_truth_bboxes":gt,
      "metric_note":"Custom instance-center matching proxy; not official competition scoring."
    }
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    canvas=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
    for x,y,w,h in gt:
        cv2.rectangle(canvas,(round(x),round(y)),(round(x+w),round(y+h)),(0,180,0),2)
    for p in preds:
        x,y,w,h=p["bbox"]
        cv2.rectangle(canvas,(x,y),(x+w,y+h),(0,0,255),2)
        cv2.putText(canvas,f'{p["score"]:.2f}',(x,y-3),cv2.FONT_HERSHEY_SIMPLEX,.35,(0,0,255),1)
    cv2.imwrite(str(out/"detections_overlay.png"),canvas)
    cv2.imwrite(str(out/"template.png"),template)
    print(json.dumps({k:report[k] for k in ("ground_truth_instances","predicted_instances","matched_instances","false_positives","false_negatives","precision","recall","f1")},indent=2))


if __name__=="__main__": main()
