"""Write data/api_keys.json (SHA-256 hashes only) for the DEMO keys listed in the README."""
import hashlib, json, pathlib

DEMO = [
    ("hr-demo", "hr", "sk-demo-hr-3f9a1c7e5b2d", False),
    ("finance-demo", "finance", "sk-demo-finance-8d2e6a4b1c90", False),
    ("general-demo", "general", "sk-demo-general-5c7b0e9a3d14", False),
    ("revoked-demo", "hr", "sk-demo-revoked-0a1b2c3d4e5f", True),
]
out = {"keys": [{"key_id": k, "team": t, "sha256": hashlib.sha256(r.encode()).hexdigest(),
                 "revoked": rev} for k, t, r, rev in DEMO]}
p = pathlib.Path(__file__).resolve().parent.parent / "data" / "api_keys.json"
p.write_text(json.dumps(out, indent=2) + "\n")
print("wrote", p)
