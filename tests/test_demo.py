import json
import re

from conftest import MONTH

from ekpi.demo import build_data, render_demo


def test_every_backed_value_in_the_demo_points_to_its_quote():
    data = build_data(MONTH)
    backed = [k for k in data["kpis"] if k["backed"]]
    assert len(backed) == 7
    for k in backed:
        assert k["value"] in data["docs"][k["doc"]][k["start"] : k["end"]]


def test_the_guard_rejects_every_wrong_answer_and_accepts_the_right_one():
    assert [c["accepted"] for c in build_data(MONTH)["challenges"]] == [False, False, False, True]


def test_the_page_carries_the_engine_output():
    data = build_data(MONTH)
    page = render_demo(data)
    assert "{{" not in page
    embedded = re.search(r'id="data">(.*?)</script>', page, re.S).group(1)
    assert json.loads(embedded) == data
