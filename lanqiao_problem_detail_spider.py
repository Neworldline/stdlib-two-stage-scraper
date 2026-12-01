"""Stage 2: Problem detail fetcher and HTML-to-Markdown archiver (stdlib only)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cookie_provider import load_cookie

BASE_API = "https://www.lanqiao.cn/api/v2"
PAPERS_FILE = "lanqiao_python_b_c.json"
OUTPUT_DIR = "lanqiao_python_b_c_problems"

COOKIE = load_cookie()

HEADERS_BASE = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.lanqiao.cn/paper/",
}


def build_headers(referer: str) -> dict[str, str]:
    headers = dict(HEADERS_BASE)
    headers["Referer"] = referer
    if COOKIE:
        headers["Cookie"] = COOKIE
    return headers


def http_get_json(url: str, referer: str) -> dict:
    req = Request(url, headers=build_headers(referer))
    with urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8", errors="ignore")
    return json.loads(body)


def http_post_json(url: str, referer: str, payload: dict | None = None) -> dict:
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = build_headers(referer)
    headers["Content-Type"] = "application/json;charset=UTF-8"
    req = Request(url, data=data, headers=headers, method="POST")
    with urlopen(req, timeout=30) as resp:
        body = resp.read().decode("utf-8", errors="ignore")
    return json.loads(body)


def ensure_join_paper(paper_id: int, referer: str) -> dict:
    join_url = f"{BASE_API}/paper/{paper_id}/user-join/"
    try:
        return http_post_json(join_url, referer, {})
    except HTTPError as exc:
        # HTTP 400 commonly indicates the session has already joined this paper.
        if exc.code == 400:
            return {"ok": False}
        raise


def safe_name(name: str, max_len: int = 80) -> str:
    cleaned = (name or "").strip()
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:max_len] if len(cleaned) > max_len else cleaned


def strip_html(text: str) -> str:
    if not isinstance(text, str):
        return ""
    cleaned = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    cleaned = re.sub(r"</p\s*>", "\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = (
        cleaned.replace("&nbsp;", " ")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
    )
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def pick_value(mapping: dict, key_aliases: list[str]):
    for key in key_aliases:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return ""


def extract_problem_list(exam_data: dict) -> list[dict]:
    if not isinstance(exam_data, dict):
        return []

    candidates = []
    for key in ["problems_info", "problems_detail", "results", "problems"]:
        val = exam_data.get(key)
        if isinstance(val, list):
            candidates.append(val)

    nested = exam_data.get("data")
    if isinstance(nested, dict):
        for key in ["problems_info", "problems_detail", "results", "problems"]:
            val = nested.get(key)
            if isinstance(val, list):
                candidates.append(val)

    for lst in candidates:
        if lst and isinstance(lst[0], dict):
            sample = lst[0]
            if any(k in sample for k in ["id", "problem_id", "name", "title", "index", "submitted"]):
                return lst

    return []


def parse_problem_item(item: dict, default_index: int) -> dict:
    pid = item.get("problem_id") or item.get("id")
    title = (
        item.get("title")
        or item.get("name")
        or item.get("problem_name")
        or f"problem_{pid or default_index}"
    )
    idx = item.get("index") or item.get("order") or default_index
    return {
        "problem_id": pid,
        "index": idx,
        "title": title,
        "raw": item,
    }


def parse_problem_detail(detail: dict) -> dict:
    if not isinstance(detail, dict):
        return {
            "title": "",
            "description": "",
            "input_desc": "",
            "output_desc": "",
            "samples": [],
        }

    root = detail.get("data") if isinstance(detail.get("data"), dict) else detail

    title = pick_value(root, ["title", "name", "problem_name"])
    description = pick_value(
        root,
        ["question_stem", "description", "desc", "content", "problem_description", "question", "body"],
    )
    input_desc = pick_value(
        root, ["input_description", "input_desc", "input_format", "inputFormat", "input"]
    )
    output_desc = pick_value(
        root, ["output_description", "output_desc", "output_format", "outputFormat", "output"]
    )

    samples = []
    for key in ["sample_list", "samples", "examples", "sample_cases", "test_cases"]:
        val = root.get(key)
        if isinstance(val, list):
            for sample in val:
                if isinstance(sample, dict):
                    samples.append(
                        {
                            "input": pick_value(sample, ["input", "sample_input", "stdin", "in"]),
                            "output": pick_value(sample, ["output", "sample_output", "stdout", "out"]),
                            "explanation": pick_value(sample, ["explain", "explanation", "note", "desc"]),
                        }
                    )
            if samples:
                break

    if not samples:
        si = pick_value(root, ["sample_input", "input_sample", "example_input"])
        so = pick_value(root, ["sample_output", "output_sample", "example_output"])
        se = pick_value(root, ["sample_explain", "sample_explanation", "example_explanation"])
        if si or so or se:
            samples.append({"input": si, "output": so, "explanation": se})

    return {
        "title": title,
        "description": strip_html(description),
        "input_desc": strip_html(input_desc),
        "output_desc": strip_html(output_desc),
        "samples": [
            {
                "input": strip_html(s.get("input", "")),
                "output": strip_html(s.get("output", "")),
                "explanation": strip_html(s.get("explanation", "")),
            }
            for s in samples
        ],
    }


def write_problem_markdown(path: Path, parsed: dict) -> None:
    lines = [
        f"# {parsed.get('title') or 'Untitled Problem'}",
        "",
        "## Description",
        parsed.get("description") or "(none)",
        "",
        "## Input",
        parsed.get("input_desc") or "(none)",
        "",
        "## Output",
        parsed.get("output_desc") or "(none)",
        "",
    ]

    samples = parsed.get("samples", [])
    if samples:
        lines += ["## Samples", ""]
        for i, sample in enumerate(samples, 1):
            lines += [
                f"### Sample {i}",
                "",
                "Input:",
                "```text",
                (sample.get("input") or "").rstrip(),
                "```",
                "",
                "Output:",
                "```text",
                (sample.get("output") or "").rstrip(),
                "```",
            ]
            exp = sample.get("explanation") or ""
            if exp:
                lines += ["", "Explanation:", exp]
            lines += [""]
    else:
        lines += ["## Samples", "(none)"]

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not COOKIE:
        print("No cookie detected. Set LQ_COOKIE env var or create a local cookie.txt file.")
        return

    papers_path = Path(PAPERS_FILE)
    if not papers_path.exists():
        print(f"Paper index file not found: {PAPERS_FILE}. Run lanqiao_paper_spider.py first.")
        return

    papers = json.loads(papers_path.read_text(encoding="utf-8"))
    out_root = Path(OUTPUT_DIR)
    out_root.mkdir(parents=True, exist_ok=True)

    ok_paper = 0
    fail_paper = 0

    for paper in papers:
        paper_id = paper.get("id")
        paper_name = paper.get("name") or f"paper_{paper_id}"
        paper_slug = f"{safe_name(paper_name, 60)}_{paper_id}"
        paper_dir = out_root / paper_slug
        paper_dir.mkdir(parents=True, exist_ok=True)

        print(f"\n=== Processing paper {paper_id}: {paper_name}")
        referer = f"https://www.lanqiao.cn/paper/{paper_id}/"

        try:
            ensure_join_paper(paper_id, referer)
            exam_data = http_get_json(f"{BASE_API}/paper/{paper_id}/user-exam-detail/", referer)
        except HTTPError as exc:
            fail_paper += 1
            err = exc.read().decode("utf-8", errors="ignore")
            (paper_dir / "error.txt").write_text(f"HTTP {exc.code}\n{err}", encoding="utf-8")
            print(f"  Failed to fetch problem list: HTTP {exc.code}")
            continue
        except Exception as exc:
            fail_paper += 1
            (paper_dir / "error.txt").write_text(str(exc), encoding="utf-8")
            print(f"  Failed to fetch problem list: {exc}")
            continue

        (paper_dir / "paper_user_exam_raw.json").write_text(
            json.dumps(exam_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        raw_list = extract_problem_list(exam_data)
        if not raw_list:
            fail_paper += 1
            (paper_dir / "error.txt").write_text(
                "No problem list extracted from user-exam-detail payload", encoding="utf-8"
            )
            print("  No problem list found in response")
            continue

        problem_list = [parse_problem_item(x, i + 1) for i, x in enumerate(raw_list)]
        (paper_dir / "problems_index.json").write_text(
            json.dumps(problem_list, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        success_cnt = 0
        for i, pb in enumerate(problem_list, 1):
            pid = pb.get("problem_id")
            if not pid:
                continue

            detail_url = f"{BASE_API}/paper/{paper_id}/problem/{pid}/"
            try:
                detail = http_get_json(detail_url, referer)
            except Exception as exc:
                print(f"  Problem {pid} failed: {exc}")
                continue

            parsed = parse_problem_detail(detail)
            title = parsed.get("title") or pb.get("title") or f"problem_{pid}"
            folder_name = f"P{int(pb.get('index') or i):02d}_{pid}_{safe_name(title, 40)}"
            pb_dir = paper_dir / folder_name
            pb_dir.mkdir(parents=True, exist_ok=True)

            (pb_dir / "problem_raw.json").write_text(
                json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            write_problem_markdown(pb_dir / "statement.md", parsed)
            success_cnt += 1
            time.sleep(0.15)

        (paper_dir / "summary.json").write_text(
            json.dumps(
                {
                    "paper_id": paper_id,
                    "paper_name": paper_name,
                    "problem_total_detected": len(problem_list),
                    "problem_detail_saved": success_cnt,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        ok_paper += 1
        print(f"  Done: detected={len(problem_list)}, saved={success_cnt}")

    print("\n====== Summary ======")
    print(f"Succeeded papers: {ok_paper}")
    print(f"Failed papers:    {fail_paper}")
    print(f"Output directory: {out_root.resolve()}")


if __name__ == "__main__":
    main()
