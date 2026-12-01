"""Stage 1: Paginated paper index crawler using Python standard library only."""

from __future__ import annotations

import csv
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE_URL = "https://www.lanqiao.cn/api/v2/paper/"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.lanqiao.cn/paper/",
}

SUBJECT_CODE_PYTHON = 2


def fetch_all_python_papers(page_size: int = 100) -> list[dict]:
    """Paginate through all Python contest papers exposed by the catalog API."""
    page = 1
    all_items: list[dict] = []

    while True:
        params = {
            "page": page,
            "page_size": page_size,
            "subject_code": SUBJECT_CODE_PYTHON,
        }
        url = BASE_URL + "?" + urlencode(params)

        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))

        results = data.get("results", [])
        if not results:
            break

        all_items.extend(results)
        print(f"Fetched page {page} (total records: {len(all_items)})")

        if not data.get("next"):
            break
        page += 1

    return all_items


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", "", name or "")


def detect_group(name: str) -> str:
    normalized = normalize_name(name)
    if ("大学B组" in normalized) or ("B组" in normalized):
        return "B"
    if ("大学C组" in normalized) or ("C组" in normalized):
        return "C"
    return ""


def extract_session(name: str) -> str:
    match = re.search(r"第[一二三四五六七八九十百零〇两\d]+届", name or "")
    return match.group(0) if match else ""


def filter_bc(items: list[dict]) -> list[dict]:
    """Filter catalog entries down to University Group B and Group C papers."""
    out: list[dict] = []
    for item in items:
        name = item.get("name", "")
        group = detect_group(name)
        if group not in ("B", "C"):
            continue

        out.append(
            {
                "id": item.get("id"),
                "name": name,
                "group": group,
                "session": extract_session(name),
                "exam_duration": item.get("exam_duration"),
                "status": item.get("status"),
                "submit_count": item.get("submit_count"),
                "paper_url": f"https://www.lanqiao.cn/paper/{item.get('id')}/",
            }
        )

    out.sort(key=lambda x: (x["session"], x["group"], x["id"] or 0))
    return out


def save_json(path: str, data: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_csv(path: str, rows: list[dict]) -> None:
    if not rows:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            f.write("")
        return

    fields = [
        "id",
        "name",
        "group",
        "session",
        "exam_duration",
        "status",
        "submit_count",
        "paper_url",
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    print("Stage 1: Fetching Python paper catalog...")
    all_python = fetch_all_python_papers(page_size=100)
    print(f"Total Python papers found: {len(all_python)}")

    bc = filter_bc(all_python)
    print(f"Filtered Group B/C papers: {len(bc)}")

    save_json("lanqiao_python_bc_raw.json", all_python)
    save_json("lanqiao_python_b_c.json", bc)
    save_csv("lanqiao_python_b_c.csv", bc)

    print("Exported:")
    print(" - lanqiao_python_bc_raw.json (raw catalog)")
    print(" - lanqiao_python_b_c.json    (filtered index)")
    print(" - lanqiao_python_b_c.csv     (Excel-ready CSV)")


if __name__ == "__main__":
    main()
