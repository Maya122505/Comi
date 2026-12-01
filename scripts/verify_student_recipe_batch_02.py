"""Final read-only development verification; preserve receipts of older batches."""

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from backend.app.development_db import development_engine  # noqa: E402
from backend.app.models import metadata  # noqa: E402
from scripts.seed_student_recipe_batch import capture, digest, schema_hash  # noqa: E402


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--batch",choices=["02","03"],default="02")
    args=parser.parse_args()
    out=ROOT/f"docs/04-testing/student-recipes-batch-{args.batch}"
    destination=out/"final-readonly.json"
    assert not destination.exists()
    receipt=out/"tofu-correction-apply.json"
    if not receipt.exists():
        receipt=out/"apply.json"
    applied=json.loads(receipt.read_text(encoding="utf8"))
    previous_number=f"{int(args.batch)-1:02d}"
    previous=json.loads((ROOT/f"docs/04-testing/student-recipes-batch-{previous_number}/final-readonly.json").read_text(encoding="utf8"))
    engine=development_engine()
    try:
        with engine.connect() as cn:
            data=capture(cn)
            hashes={n:digest(rows) for n,rows in data.items()}
            assert hashes==applied["after_hashes"], "Regression fixtures or unexpected writes changed data"
            checks=cn.exec_driver_sql("SELECT name FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1").scalars().all()
            fks=cn.exec_driver_sql("SELECT name FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1").scalars().all()
            assert not checks and not fks
            assert len(data)==26 and sum(len(x.columns) for x in metadata.sorted_tables)==112
            history_names=previous.get("old_history_matches_pre_seed_audit",previous.get("old_history_matches_previous_batch"))
            assert history_names
            history={n:hashes[n]==previous["table_hashes"][n] for n in history_names}
            assert all(history.values())
            report=dict(database="Comi_Development",revision="20261106_0013",business_tables=26,business_columns=112,current_dishes=len(data["MonAn"]),counts={n:len(rows) for n,rows in data.items()},table_hashes=hashes,all_26_tables_match_after_apply=True,old_history_matches_previous_batch=history,disabled_or_untrusted_checks=checks,disabled_or_untrusted_fks=fks,schema_hash=schema_hash(cn))
            assert report["schema_hash"]==previous["schema_hash"]
    finally:
        engine.dispose()
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"dishes":report["current_dishes"],"tables":26,"columns":112,"history_preserved":True,"all_26_hashes_match":True}))


if __name__=="__main__":
    main()
