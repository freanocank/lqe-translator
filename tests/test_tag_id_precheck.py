import csv
import json
from pathlib import Path
import subprocess
import sys


IO = Path(__file__).resolve().parents[1] / "scripts" / "lqe_io.py"


def test_precheck_separates_tag_ids_from_prose_numbers(tmp_path):
    source_file = tmp_path / "cases.csv"
    with source_file.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows([
            ("Source", "Target"),
            ('Use <ph id="1"/> and <ph id="1"/>', '使用<ph id="1"/>'),
            ('Use <ph id="1"/>', '使用<ph id="2"/>'),
            ("12-Oct-2026: award 25 coins", "12-Oct-2026：奖励52金币"),
            ("Award 25 coins", "奖励52金币"),
            ('Open <fmt data-id="100" id="001">this</fmt>', "打开<fmt id='002' data-id='100'>这项</fmt>"),
            ('Send <ph id="1"/> then <ph id="2"/>', '先发送<ph id="2"/>，再发送<ph id="1"/>'),
            ('Keep <ph title=\'literal id="4"\' id="9"/>', '保留<ph title=\'literal id="4"\' id="9"/>'),
            ('Award 25 coins: <ph id="52"/>', '奖励52金币：<ph id="25"/>'),
            ('Use <fmt><ph id="1"/></fmt>', '使用<ph id="2"/>'),
            ('Use <ph id="1"/>', '使用<ph/>'),
        ])

    state = tmp_path / "job" / "state.json"
    out = state.with_name("errors_precheck.json")
    for args in (
        ["read", "--input", str(source_file), "--source-col", "Source", "--target-col", "Target",
         "--source-lang", "en", "--target-lang", "zh", "--no-terminology", "--review-mode", "full",
         "--out", str(state)],
        ["pre-check", "--state", str(state), "--out", str(out)],
    ):
        process = subprocess.run([sys.executable, str(IO), *args], capture_output=True, text=True)
        assert process.returncode == 0, process.stdout + process.stderr

    results = json.loads(out.read_text(encoding="utf-8"))
    actual = [
        [(issue["category"], issue["severity"], issue["comment"]) for issue in entry["issues"]
         if issue["category"] in {"Markup", "Mistranslation"}]
        for entry in results
    ]
    count = ("Markup", "Major", "angle-bracket tag count: source=2, target=1")
    changed = ("Markup", "Major", "Angle-bracket tag IDs differ: missing <ph id='1'>; extra <ph id='2'>")
    number = ("Mistranslation", "Major", "Source number(s) missing/changed in target: 25")
    assert actual == [
        [count],
        [changed],
        [number],
        [number],
        [("Markup", "Major", "Angle-bracket tag IDs differ: missing <fmt id='001'>; extra <fmt id='002'>")],
        [],
        [],
        [number, ("Markup", "Major", "Angle-bracket tag IDs differ: missing <ph id='52'>; extra <ph id='25'>")],
        [("Markup", "Major", "angle-bracket tag count: source=3, target=1"), changed],
        [("Markup", "Major", "Angle-bracket tag IDs differ: missing <ph id='1'>; extra none")],
    ]
