from agent.evaluate import evaluate


def test_twenty_fixed_real_records():
    report = evaluate()
    assert report["total"] == 20
    assert report["passed"] == 20, [r for r in report["results"] if not r["passed"]]
