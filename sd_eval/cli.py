"""sd-eval 命令行入口。

用法示例：
  python -m sd_eval.cli --dataset datasets/eval_cases.jsonl \
      --recordings recordings/recorded_responses.json \
      --out docs/sample-report.md --metrics-out docs/sample-report.metrics.json
退出码：字典外编码输出率>0 或主轴字段准确率较基线退步超过 2 个百分点时为 1。
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .dataset import coverage_summary, load_cases
from .extractor import RecordingExtractor, predict_all
from .gates import DEFAULT_REGRESSION_PP, decide_exit_code
from .metrics import compute_metrics, out_of_dictionary_details
from .report import render_report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sd-eval", description="供需抽取字段准确率评测")
    p.add_argument("--dataset", required=True, help="评测集 JSONL 路径")
    p.add_argument("--recordings", required=True, help="录制响应 JSON 路径")
    p.add_argument("--baseline", default=None, help="基线 metrics JSON 路径（用于对比）")
    p.add_argument("--out", default="sd-eval-report.md", help="Markdown 报告输出路径")
    p.add_argument("--metrics-out", default=None, help="机读 metrics JSON 输出路径")
    p.add_argument("--threshold-pp", type=float, default=DEFAULT_REGRESSION_PP,
                   help="主轴字段退步阈值（百分点），默认 2")
    p.add_argument("--no-db", action="store_true", help="不写测试库，只出报告")
    return p


def run(args) -> int:
    cases = load_cases(args.dataset)
    coverage = coverage_summary(cases)
    extractor = RecordingExtractor(args.recordings)
    preds = predict_all(extractor, cases)
    labels = [c.expected for c in cases]
    texts = [c.text for c in cases]

    metrics = compute_metrics(labels, preds, cases, texts)
    details = out_of_dictionary_details(labels, preds)

    baseline = None
    if args.baseline:
        with open(args.baseline, "r", encoding="utf-8") as fh:
            baseline = json.load(fh)
        # 既接受 --metrics-out 生成的整包（含 metrics 键），也接受裸指标对象
        if isinstance(baseline, dict) and "metrics" in baseline:
            baseline = baseline["metrics"]

    exit_code, reasons = decide_exit_code(metrics, baseline, args.threshold_pp)

    report = render_report(
        metrics,
        coverage,
        baseline=baseline,
        sources={"dataset": args.dataset, "recordings": args.recordings,
                 "baseline": args.baseline or "(none)"},
        exit_reasons=reasons,
    )
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(report)

    payload = {
        "metrics": metrics,
        "coverage": coverage,
        "out_of_dictionary": {k: details[k] for k in ("rate", "total", "bad")},
        "exit_code": exit_code,
        "exit_reasons": reasons,
    }
    if args.metrics_out:
        with open(args.metrics_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    # 写测试库（可选）。任何失败都只警告，不改变评测退出码语义。
    if not args.no_db:
        try:
            from .db import db_url_from_env, make_engine, save_run
            url = db_url_from_env()
            if url:
                engine = make_engine(url)
                run_id = save_run(
                    engine,
                    {"dataset_path": args.dataset, "recordings_path": args.recordings,
                     "baseline_path": args.baseline, "exit_code": exit_code},
                    metrics, cases, preds, details["offenders"],
                )
                print(f"[db] 写入测试库 run_id={run_id}")
            else:
                print("[db] 未设置 SD_EVAL_DB_URL，跳过写库")
        except Exception as exc:  # noqa: BLE001
            print(f"[db] 写库失败（不影响报告）：{exc}")

    print(f"样本 {coverage['total']} 条，需求类型覆盖 {coverage['demand_type_coverage_count']} 类")
    print(f"kind={metrics['kind_accuracy']:.4f} demand_type={metrics['field_accuracy']['demand_type']:.4f} "
          f"capability={metrics['field_accuracy']['capability']:.4f}")
    print(f"primary={metrics['primary_accuracy']:.4f} ood_rate={metrics['out_of_dictionary_rate']:.4f} "
          f"evidence={metrics['evidence_compliance']:.4f} empty={metrics['empty_field_accuracy']:.4f}")
    print(f"report -> {args.out}")
    print(f"EXIT {exit_code}" + ((" " + ";".join(reasons)) if reasons else ""))
    return exit_code


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())

