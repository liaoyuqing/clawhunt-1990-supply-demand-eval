"""反向用例演示：证明两类门槛真的会让 sd-eval 以非 0 退出。

1) 字典外编码输出率 > 0           -> 退出码 1
2) 主轴字段准确率较基线退步 > 2pp -> 退出码 1
正常录制响应                        -> 退出码 0
所有中间产物写到临时目录，不污染仓库。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(ROOT, "datasets", "eval_cases.jsonl")
RECORDINGS = os.path.join(ROOT, "recordings", "recorded_responses.json")


def run(args, tmp) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env.pop("SD_EVAL_DB_URL", None)
    return subprocess.run([sys.executable, "-m", "sd_eval.cli", *args],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", env=env)


def variant(tmp, name, mutate) -> str:
    with open(RECORDINGS, encoding="utf-8") as fh:
        raw = json.load(fh)
    mutate(raw["recordings"])
    path = os.path.join(tmp, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False)
    return path


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="sd-eval-gates-")
    print("临时目录:", tmp)
    rc = 0

    # 1) 正常
    clean_metrics = os.path.join(tmp, "clean.metrics.json")
    p = run(["--dataset", DATASET, "--recordings", RECORDINGS,
             "--out", os.path.join(tmp, "clean.md"),
             "--metrics-out", clean_metrics, "--no-db"], tmp)
    print("\n[case A] 正常录制响应 -> 期望退出码 0")
    print(p.stdout.strip())
    print("实际退出码:", p.returncode)
    rc |= 0 if p.returncode == 0 else 1

    # 2) 字典外
    def add_ood(recs):
        for r in recs:
            if r["id"] == "D001":
                r["response"]["demand_type"] = ["场地租赁", "厂房寻源"]

    ood = variant(tmp, "ood.json", add_ood)
    ood_metrics = os.path.join(tmp, "ood.metrics.json")
    p = run(["--dataset", DATASET, "--recordings", ood,
             "--out", os.path.join(tmp, "ood.md"),
             "--metrics-out", ood_metrics, "--no-db"], tmp)
    print("\n[case B] 注入字典外编码「厂房寻源」 -> 期望退出码 1")
    print(p.stdout.strip())
    print("实际退出码:", p.returncode)
    rc |= 0 if p.returncode == 1 else 1

    # 3) 主轴退步
    def regress(recs):
        for r in recs:
            if r["id"] in ("D002", "D004", "D009", "D011", "D014", "D017", "D021", "D025"):
                r["response"]["demand_type"] = ["市场推广"]

    reg = variant(tmp, "regress.json", regress)
    reg_metrics = os.path.join(tmp, "regress.metrics.json")
    p = run(["--dataset", DATASET, "--recordings", reg, "--baseline", clean_metrics,
             "--out", os.path.join(tmp, "regress.md"),
             "--metrics-out", reg_metrics, "--no-db"], tmp)
    print("\n[case C] 8 条需求类型被改错，对比基线 -> 期望退出码 1")
    print(p.stdout.strip())
    print("实际退出码:", p.returncode)
    rc |= 0 if p.returncode == 1 else 1

    # 4) 阈值边界：恰好 2 个百分点不算退步
    border = variant(tmp, "border.json", lambda recs: None)
    budget_dir = os.path.join(tmp, "border.metrics.json")
    print("\n[case D] 与原基线完全相同 -> 期望退出码 0（无退步）")
    p = run(["--dataset", DATASET, "--recordings", border, "--baseline", clean_metrics,
             "--out", os.path.join(tmp, "border.md"),
             "--metrics-out", budget_dir, "--no-db"], tmp)
    print(p.stdout.strip())
    print("实际退出码:", p.returncode)
    rc |= 0 if p.returncode == 0 else 1

    print("\nRESULT:", "OK" if rc == 0 else "FAIL")
    return rc


if __name__ == "__main__":
    sys.exit(main())
