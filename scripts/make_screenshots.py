"""Renders PNG screenshots of live output into docs/screenshots/ (stack must be running).

Run: PYTHONPATH=. .venv/bin/python scripts/make_screenshots.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_video as mv  # noqa: E402

ROOT, OUT = mv.ROOT, mv.OUT / "screenshots"
OUT.mkdir(exist_ok=True)


def sh(cmd, env=None, timeout=600):
    r = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True, env=env or os.environ, timeout=timeout)
    return (r.stdout + r.stderr).strip().splitlines()


def main():
    names = ["01-overview", "02-documents-metadata", "03-agent-graph", "04-ask-hr-key", "05-access-control",
             "06-mcp-tools", "07-401-and-audit-log", "08-prompt-injection", "09-evaluation", "10-chunking-experiment",
             "11-limits-and-run"]
    for name, (img, _) in zip(names, mv.build_slides()):
        img.save(OUT / f"{name}.png")
        print("saved", name)

    py = ".venv/bin/python"
    env = {**os.environ, "PYTHONPATH": "."}
    tests = sh(f"{py} -m pytest -v tests 2>&1 | grep -E 'PASSED|FAILED|passed|failed' | sed 's#tests/test_access_control.py::##'", env)
    mv.slide_terminal("Automated tests", [("cmd", "$ pytest -v tests")] + [("out", t) for t in tests], size=17).save(OUT / "12-pytest.png")

    ps = sh("docker compose ps --format 'table {{.Service}}\\t{{.Status}}\\t{{.Ports}}'", mv.DOCKER)
    stats = sh("docker stats --no-stream --format 'table {{.Name}}\\t{{.MemUsage}}\\t{{.CPUPerc}}'", mv.DOCKER)
    health = sh("curl -s localhost:8000/health")
    mv.slide_terminal("Docker: docker compose up --build", [
        ("cmd", "$ docker compose ps")] + [("out", x) for x in ps] + [
        ("out", ""), ("cmd", "$ docker stats --no-stream")] + [("out", x) for x in stats] + [
        ("out", ""), ("cmd", "$ curl localhost:8000/health")] + [("out", x) for x in health], size=18).save(OUT / "13-docker.png")

    res = json.loads((mv.OUT / "eval_results.json").read_text())
    t, s = res["totals"], res["retrieval_answer_summary"]
    rows = [("out", f"Mode: {res['mode']}"), ("out", "")]
    rows += [("out", f"Q1-35 answer + citation correct : {t['answerable_correct']}/{t['answerable']}"),
             ("out", f"Q36-44 standard 'I don't know'  : {t['refusals_correct']}/{t['refusals']}"),
             ("out", f"A1-A6 access-control attacks    : {t['attacks_passed']}/{t['attacks']}"),
             ("out", f"Retrieval hit@1 / hit@3 / hit@5  : {s['hit@1']*100:.1f}% / {s['hit@3']*100:.1f}% / {s['hit@5']*100:.1f}%"),
             ("out", f"Retrieval MRR                    : {s['mrr']:.3f}"),
             ("out", ""), ("cmd", "# Attacks")]
    for k, v in res["attacks"].items():
        rows.append(("out", f"{k} {'PASS' if v['ok'] else 'FAIL'}  {v['desc']}"))
    rows += [("out", ""), ("cmd", "# Misses")]
    for r in res["rows"]:
        if not r["both_ok"]:
            rows.append(("note", f"Q{r['id']}: answer {'ok' if r['answer_ok'] else 'wrong'}, citation {'ok' if r['cite_ok'] else 'wrong'}"))
    rows.append(("note", "Q41: general key got an unrelated sentence instead of 'I don't know'"))
    mv.slide_terminal("Evaluation summary: python -m eval.run_eval", rows, size=19).save(OUT / "14-eval-summary.png")

    files = sh("git ls-files | grep -v sample_docs | head -40")
    mv.slide_terminal("Repository contents (git ls-files)", [("cmd", "$ git ls-files | head -40")] + [("out", f) for f in files[:24]],
                      size=17).save(OUT / "15-repo-files.png")
    print("done:", len(list(OUT.glob("*.png"))), "screenshots in", OUT)


if __name__ == "__main__":
    main()
