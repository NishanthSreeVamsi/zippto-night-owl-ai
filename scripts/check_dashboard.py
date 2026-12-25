"""Check the dashboard numbers against the 12 answers, then render the app once.

    python scripts/check_dashboard.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))

import metrics as m  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

orders, users, constants = m.load()
since = m.apply_filters(orders, weeks=(9, 16))
night, day = since[since.is_night], since[~since.is_night]
n, d = m.kpis(night), m.kpis(day)
table = m.effects(m.experiment_users(orders, users, (9, 16), ())).set_index("metric")

checks = [
    ("Q1 delivered orders", len(orders), 316_981),
    ("Q3 night share %", round(len(night) / len(since) * 100, 2), 16.89),
    ("Q4 night AOV", round(n["aov"], 2), 475.08),
    ("Q4 day AOV", round(d["aov"], 2), 575.30),
    ("Q5 night on time %", round(n["on_time"], 2), 80.31),
    ("Q5 day on time %", round(d["on_time"], 2), 66.58),
    ("Q6 night margin", round(n["cm"], 2), -21.52),
    ("Q6 day margin", round(d["cm"], 2), 97.17),
    ("Q7 worst night city", m.by(night, "city").sort_values("cm").city.iloc[0], "Hyderabad"),
    ("Q7 worst night margin", round(m.by(night, "city").cm.min(), 2), -52.14),
    ("Q8 night repeat %", round(n["repeat"], 2), 85.72),
    ("Q12 free delivery", round(table.loc["Night orders", "free_delivery"], 4), 0.7467),
    ("Q12 control", round(table.loc["Night orders", "control"], 4), 0.6501),
    ("Q12 lift %", round(table.loc["Night orders", "lift"], 2), 14.85),
    ("M4 contribution diff", round(table.loc["Total contribution before store cost (night + day)", "diff"], 2), -7.47),
    ("M4 night contribution diff",
     round(table.loc["Night contribution before store cost", "diff"], 2), -12.48),
    ("M4 Holm p, total contribution",
     round(table.loc["Total contribution before store cost (night + day)", "p_holm"], 2), 0.10),
    ("store cost pool", round(night.store_cost.sum()), 2_060_800),
]

failed = 0
for label, actual, expected in checks:
    ok = actual == expected
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label}: {actual}" + ("" if ok else f" (expected {expected})"))


def render(label, change=None):
    global failed
    app = AppTest.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=180)
    app.run()
    if change:
        change(app)
        app.run()
    errors = [str(e.value) for e in app.exception]
    failed += bool(errors)
    print(f"[{'FAIL' if errors else 'PASS'}] app renders: {label} {errors[:2]}")


render("default view")
render("one city, night band, one group", lambda a: (
    a.multiselect[0].set_value(["Mumbai"]), a.multiselect[1].set_value([m.BANDS[0]]),
    a.multiselect[2].set_value(["control"])))
render("pre-launch weeks only", lambda a: a.slider[0].set_value((1, 8)))
render("night hours before launch (no orders)", lambda a: (
    a.slider[0].set_value((1, 2)), a.multiselect[1].set_value([m.BANDS[0]])))

print(f"\n{failed} failed")
sys.exit(1 if failed else 0)
