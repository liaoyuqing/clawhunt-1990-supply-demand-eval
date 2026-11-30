# sd-eval · 供需抽取评测集与字段准确率评测脚本

本仓库交付「会员空间平台」供需抽取能力的评测资产：

- `datasets/eval_cases.jsonl` —— 60 条虚构供需描述 + 人工标注 + 应为空字段（需求 30 / 供给 30，覆盖 12 个需求类型）；
- `recordings/recorded_responses.json` —— 由接口桩录制的抽取响应，用于离线复跑；
- `sd_eval/` —— 评测脚本：指标计算、门禁判定、Markdown 报告、PG16 落库；
- `docs/sample-report.md` —— 用录制响应生成的示例报告（含与基线的对比）；
- `tests/` —— 每个指标函数都有单元测试，另有端到端退出码用例。

全部数据为虚构测试数据，不含任何真实企业或个人信息。

## 1. 环境与依赖

```bash
python -m pip install -r requirements.txt
```

解释器：Python 3.11+（实测 3.12）。运行依赖 `sqlalchemy`、`psycopg[binary]`、`alembic`；
测试依赖 `pytest`。**纯离线复跑不需要数据库**：`--no-db` 或未设置 `SD_EVAL_DB_URL` 时只出报告。

## 2. 快速复跑（离线，不连库）

```bash
python -m sd_eval.cli --dataset datasets/eval_cases.jsonl \
  --recordings recordings/recorded_responses.json \
  --out docs/sample-report.md --metrics-out docs/sample-report.metrics.json --no-db
```

预期最后一行：`EXIT 0`；报告里 `需求类型覆盖数: 12`、`字典外编码输出率 0.00%`。

## 3. 测试

```bash
python -m pytest -q
```

未配置 `SD_EVAL_DB_URL` 时，`tests/test_db.py` 会被 skip（打印原因，不是静默通过）；
配置后应全绿。

## 4. 连接 PostgreSQL 16（可选）

连接串**只从环境变量读取**，仓库里不保存任何口令或地址：

```bash
# PowerShell
$env:SD_EVAL_DB_URL = "postgresql+psycopg://postgres:<password>@<host>:<port>/<database>"
python -m alembic upgrade head
python -m sd_eval.cli --dataset datasets/eval_cases.jsonl --recordings recordings/recorded_responses.json --out docs/sample-report.md
```

口令含 `#` 时，在 URL 里写成 `%23`。表结构：`sd_eval_run`、`sd_eval_case_result`，
统一带 `id`/`org_id`/`site_id`/`created_at`/`created_by`/`updated_at`/`deleted_at`。
评测结果只写入测试环境的 AI 复核队列，不对外发送。

## 5. 门槛与退出码

| 条件 | 退出码 |
| --- | --- |
| 字典外编码输出率 > 0 | 1 |
| 主轴字段（需求类型 + 能力）准确率较基线退步 > 2 个百分点 | 1 |
| 以上都不触发 | 0 |

阈值可用 `--threshold-pp` 调整。上线门槛：主轴字段准确率 ≥ 85%（以人工标注为准）。

## 6. 反向用例（证明门禁真的会失败）

```bash
# 字典外新说法 -> 退出码 1
python -m sd_eval.cli --dataset datasets/eval_cases.jsonl --recordings recordings/variants/ood_new_wording.json --out ood.md --no-db

# 主轴退步 -> 退出码 1（基线可用 docs/sample-baseline.metrics.json）
python -m sd_eval.cli --dataset datasets/eval_cases.jsonl --recordings recordings/variants/regressed.json --baseline docs/sample-baseline.metrics.json --out reg.md --no-db
```

两条都应打印 `EXIT 1` 并给出原因；`python tools/gate_demo.py` 一次跑完四组对照。

## 7. 模块路径

| 路径 | 职责 |
| --- | --- |
| `sd_eval/schema.py` | 字段模式 + 受控字典 |
| `sd_eval/text.py` | 文本归一化、evidence 子串校验 |
| `sd_eval/metrics.py` | 全部指标函数 |
| `sd_eval/gates.py` | 两次运行对比与退出码判定 |
| `sd_eval/report.py` | Markdown 报告渲染 |
| `sd_eval/extractor.py` | 抽取服务访问层（录制/可调用两种实现） |
| `sd_eval/dataset.py` | 评测集加载与覆盖统计 |
| `sd_eval/db.py` | SQLAlchemy 模型与落库 |
| `sd_eval/cli.py` | 命令行入口 |
| `tools/build_dataset.py` | 评测集与录制响应生成器（幂等） |
| `tools/make_variants.py` | 反向用例录制响应生成器 |
| `tools/gate_demo.py` | 四组门禁对照演示 |
| `tools/pg_check.py` | 连通性与表存在性自检 |

## 8. 对接点（接口桩先行）

本单依赖清单为「无」。真实抽取服务尚未提供，评测脚本只约定一个最小协议：

```python
class Extractor(Protocol):
    def extract(self, case_id: str, text: str) -> Mapping: ...
```

接入真实服务时实现该协议（把 HTTP 调用包一层），其余指标、报告、门禁逻辑不变。
`sd_eval/extractor.py` 的 `CallableExtractor` 是最小接入示例。
