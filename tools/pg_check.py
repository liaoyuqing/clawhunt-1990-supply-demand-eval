"""连通性自检：打印 PostgreSQL 与 pgvector 版本、当前库内表。连接串来自环境变量。"""
import os
import sys

import psycopg


def main() -> int:
    url = os.environ.get("SD_EVAL_DSN")
    if not url:
        print("缺少环境变量 SD_EVAL_DSN")
        return 2
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("select version()")
            print(cur.fetchone()[0])
            cur.execute("select current_database()")
            print("database:", cur.fetchone()[0])
            cur.execute("select extname, extversion from pg_extension order by 1")
            for name, ver in cur.fetchall():
                print(f"extension: {name} {ver}")
            cur.execute(
                "select table_name from information_schema.tables "
                "where table_schema = current_schema() order by 1"
            )
            print("tables:", [r[0] for r in cur.fetchall()])
    return 0


if __name__ == "__main__":
    sys.exit(main())
