"""Higher-level API test runner (collections / suites)."""
from typing import List, Dict, Any
from .http_fuzzer import smart_request


async def run_collection(steps: List[Dict]) -> Dict[str, Any]:
    """Each step: {name, method, url, headers?, json?, expect_status?}"""
    results = []
    passed = 0
    for s in steps:
        r = await smart_request(s["method"], s["url"], s.get("headers"),
                                s.get("json"), s.get("data"))
        ok = r.get("status") == s.get("expect_status", 200) if "expect_status" in s else "error" not in r
        if ok: passed += 1
        results.append({"name": s.get("name", s["url"]), "ok": ok, "result": r})
    return {"total": len(steps), "passed": passed, "results": results}