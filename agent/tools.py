"""Public lookup helpers use the same normalized repository as all workflows."""

from agent.data import repository, ref


def batch_record(batch_no: str) -> dict:
    db = repository()
    row = db.batches.get(batch_no.strip().upper())
    if row is None:
        return {"found": False, "batch_no": batch_no, "reason": "No such batch in the supplied master"}
    sku = db.skus[row["sku_code"]]
    return {"found": True, **sku, **row, "evidence": [ref(row), ref(sku)]}


def lookup_batch(batch_no: str) -> dict:
    return batch_record(batch_no)
