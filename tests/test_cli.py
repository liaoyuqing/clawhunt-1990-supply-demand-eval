"""端到端：真实进程调用 sd-eval，断言退出码与产物。"""
import json
import os
import subprocess
import sys

import pytest


def _run(root, args):
    env = dict(os.environ)
    env.pop("SD_EVAL_DB_URL", None)   # 这些用例不写库
    env["PYTHONIOENCODING"] = "utf-8"  # Windows 控制台默认 GBK，统一子进程输出编码
    return subprocess.run(
        [sys.executable, "-m", "sd_eval.cli", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8", env=env,
    )


def _make_recordings(root, tmp_path, mutate, name="rec.json"):
    """复制录制响应并按 mutate 改一条，返回新文件路径。"""
    with open(os.path.join(root, "recordings", "recorded_responses.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    mutate(raw["recordings"])
    path = tmp_path / name
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_cli_exit_zero_on_clean_run(root_dir, tmp_path, dataset_path):
    out = tmp_path / "r.md"
    met = tmp_path / "r.json"
    proc = _run(root_dir, ["--dataset", dataset_path,
                          "--recordings", os.path.join(root_dir, "recordings", "recorded_responses.json"),
                          "--out", str(out), "--metrics-out", str(met), "--no-db"])
    assert proc.returncode == 0, proc.stderr
    assert out.exists() and "sd-eval" in out.read_text(encoding="utf-8")
    payload = json.loads(met.read_text(encoding="utf-8"))
    assert payload["exit_code"] == 0 and payload["exit_reasons"] == []
    assert payload["coverage"]["demand_type_coverage_count"] >= 8
    assert payload["out_of_dictionary"]["bad"] == 0


def test_cli_exit_nonzero_when_out_of_dictionary_rate_positive(root_dir, tmp_path, dataset_path):
    def mutate(recs):
        for r in recs:
            if r["id"] == "D001":
                r["response"]["demand_type"] = ["场地租赁", "厂房寻源"]   # 字典外新说法
    rec = _make_recordings(root_dir, tmp_path, mutate)
    met = tmp_path / "m.json"
    proc = _run(root_dir, ["--dataset", dataset_path, "--recordings", rec,
                          "--out", str(tmp_path / "r.md"), "--metrics-out", str(met), "--no-db"])
    assert proc.returncode != 0, "字典外输出率 > 0 必须非 0 退出"
    payload = json.loads(met.read_text(encoding="utf-8"))
    assert payload["out_of_dictionary"]["bad"] == 1
    assert payload["metrics"]["out_of_dictionary_rate"] > 0
    assert payload["out_of_dictionary"]["rate"] > 0
    assert "out_of_dictionary_rate>0" in payload["exit_reasons"]
    assert "EXIT 1" in proc.stdout


def test_cli_exit_nonzero_when_primary_accuracy_regresses_over_threshold(
        root_dir, tmp_path, dataset_path):
    clean = tmp_path / "clean.json"
    base_proc = _run(root_dir, ["--dataset", dataset_path,
                                "--recordings", os.path.join(root_dir, "recordings", "recorded_responses.json"),
                                "--out", str(tmp_path / "base.md"), "--metrics-out", str(clean), "--no-db"])
    assert base_proc.returncode == 0

    def mutate(recs):
        for r in recs:
            if r["id"] in ("D002", "D004", "D009"):
                r["response"]["demand_type"] = ["市场推广"]
    rec = _make_recordings(root_dir, tmp_path, mutate, "reg.json")
    proc = _run(root_dir, ["--dataset", dataset_path, "--recordings", rec,
                          "--baseline", str(clean),
                          "--out", str(tmp_path / "reg.md"),
                          "--metrics-out", str(tmp_path / "reg-metrics.json"), "--no-db"])
    assert proc.returncode != 0
    payload = json.loads((tmp_path / "reg-metrics.json").read_text(encoding="utf-8"))
    assert any(r.startswith("regression:") for r in payload["exit_reasons"])


def test_cli_no_regression_exit_zero_when_baseline_matches(root_dir, tmp_path, dataset_path):
    met = tmp_path / "m.json"
    rec = os.path.join(root_dir, "recordings", "recorded_responses.json")
    first = _run(root_dir, ["--dataset", dataset_path, "--recordings", rec,
                            "--out", str(tmp_path / "a.md"), "--metrics-out", str(met), "--no-db"])
    assert first.returncode == 0
    second = _run(root_dir, ["--dataset", dataset_path, "--recordings", rec,
                             "--baseline", str(met),
                             "--out", str(tmp_path / "b.md"), "--no-db"])
    assert second.returncode == 0


def test_cli_report_marks_failure_heading(root_dir, tmp_path, dataset_path):
    def mutate(recs):
        for r in recs:
            if r["id"] == "S001":
                r["response"]["capability"] = ["空间运营"]
    rec = _make_recordings(root_dir, tmp_path, mutate, "bad.json")
    report = tmp_path / "bad.md"
    proc = _run(root_dir, ["--dataset", dataset_path, "--recordings", rec,
                          "--out", str(report), "--no-db"])
    assert proc.returncode == 1
    assert "**不通过**" in report.read_text(encoding="utf-8")

