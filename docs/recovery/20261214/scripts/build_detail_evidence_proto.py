#!/usr/bin/env python3
"""提案原型（未放入 repo）：由 exam-en/detail/<年>.json、exam-en/evidence/<年>.json 產生 detail.js、evidence.js。
- 各年 JSON 以「建置結構」保存（detail: q/g/tr/mx/m9/kv；evidence: 題號→出處）。
- 以底線開頭的鍵（_note、_note_reading…）視為教師／維護註記，建置時移除，不進入學生頁。
用法: python3 build_detail_evidence_proto.py <exam-en 目錄> <輸出目錄>
"""
import json, pathlib, sys
src = pathlib.Path(sys.argv[1]); dst = pathlib.Path(sys.argv[2]); dst.mkdir(parents=True, exist_ok=True)
HDR = {"detail": ("DETAIL", "// 由 tools/build_exam_en.py 合併 exam-en/detail/*.json 產生。分步驟詳解(試作),草稿,待老師審核。"),
       "evidence": ("EVIDENCE", "// 由 tools/build_exam_en.py 合併 exam-en/evidence/*.json 產生。閱讀測驗答案出處(段落序, 原文片段),草稿,待老師審核。")}
def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list): return [strip(v) for v in o]
    return o
for kind, (var, hdr) in HDR.items():
    allY = {f.stem: strip(json.loads(f.read_text(encoding="utf-8"))) for f in sorted((src / kind).glob("*.json"))}
    (dst / f"{kind}.js").write_text(hdr + "\nwindow." + var + " = " + json.dumps(allY, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(kind, len(allY), "年")
