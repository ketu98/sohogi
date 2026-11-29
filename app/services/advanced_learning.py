from __future__ import annotations
import json
from pathlib import Path
from typing import Any

class AdvancedLearningService:
    def __init__(self, data_path: Path) -> None:
        self.data_path=data_path
        self._modules=json.loads(data_path.read_text(encoding="utf-8"))
    def modules(self, track: str|None=None, level: str|None=None, query: str|None=None)->list[dict[str,Any]]:
        q=(query or "").strip().lower(); out=[]
        for item in self._modules:
            if track and item["track"]!=track: continue
            if level and item["level"]!=level: continue
            hay=" ".join([item["title"],item["summary"],item["track"],item["level"],item["case_study"]]).lower()
            if q and q not in hay: continue
            out.append(dict(item))
        return out
    def module(self,module_id:str)->dict[str,Any]|None:
        return next((dict(x) for x in self._modules if x["id"]==module_id),None)
    def tracks(self)->list[str]: return sorted({x["track"] for x in self._modules})
    def levels(self)->list[str]: return [x for x in ["Foundation","Engineering","Advanced"] if any(m["level"]==x for m in self._modules)]
    def statistics(self)->dict[str,int]:
        return {"module_count":len(self._modules),"track_count":len(self.tracks()),"equation_count":sum(bool(x.get("equation")) for x in self._modules),"advanced_count":sum(x["level"]=="Advanced" for x in self._modules)}
