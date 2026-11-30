"""生成反向用例录制响应（提交进仓库，便于任何人复跑失败路径）。

- recordings/variants/ood_new_wording.json : D001 需求类型多给一个字典外说法
- recordings/variants/regressed.json        : 8 条需求类型被改错，用作退步对比
"""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "recordings", "recorded_responses.json")
OUT = os.path.join(ROOT, "recordings", "variants")


def load():
    with open(SRC, encoding="utf-8") as fh:
        return json.load(fh)


def dump(obj, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
    print("wrote", path)


def main() -> None:
    ood = load()
    for rec in ood["recordings"]:
        if rec["id"] == "D001":
            rec["response"]["demand_type"] = ["场地租赁", "厂房寻源"]
    ood["note"] = "反向用例：D001 注入字典外说法「厂房寻源」，用于证明字典外输出率>0 时退出码非 0"
    dump(ood, "ood_new_wording.json")

    reg = load()
    bad = {"D002", "D004", "D009", "D011", "D014", "D017", "D021", "D025"}
    for rec in reg["recordings"]:
        if rec["id"] in bad:
            rec["response"]["demand_type"] = ["市场推广"]
    reg["note"] = "反向用例：8 条需求类型被改错，用于证明主轴准确率退步超过 2 个百分点时退出码非 0"
    dump(reg, "regressed.json")


if __name__ == "__main__":
    main()
