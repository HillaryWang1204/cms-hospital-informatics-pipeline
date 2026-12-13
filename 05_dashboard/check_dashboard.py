"""Exercise dashboard pages against the running API, without retraining models."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = Path(__file__).with_name("app.py")


def check(app, label):
    assert not app.exception, (label, [item.message for item in app.exception])
    assert not app.error, (label, [item.value for item in app.error])
    print("Passed:", label)


def main():
    app = AppTest.from_file(str(APP), default_timeout=180).run()
    check(app, "overview and API-backed hospital table")
    assert app.metric[0].value == "5,435"
    app.text_input(key="state_filter").set_value("XX").run()
    check(app, "invalid state handled within hospital table")
    assert app.warning
    assert app.metric[0].value == "5,435"
    app.text_input(key="state_filter").set_value("CT").run()
    app.selectbox(key="availability").set_value("Unrated").run()
    check(app, "hospital filters")

    app.sidebar.radio(key="navigation").set_value("1. Who gets rated?").run()
    check(app, "rating coverage")
    app.selectbox(key="coverage_cohort").set_value("Acute only").run()
    check(app, "single-type selection with no global test")
    app.selectbox(key="coverage_group").set_value("Ownership").run()
    check(app, "ownership coverage within Acute")

    app.sidebar.radio(key="navigation").set_value("2. Rating distributions").run()
    check(app, "rating distributions")
    app.selectbox(key="distribution_cohort").set_value("Acute only").run()
    check(app, "Acute rating distributions")
    app.selectbox(key="distribution_cohort").set_value("All rated, common groups").run()
    check(app, "common ownership groups")

    app.sidebar.radio(key="navigation").set_value("3. High-rating classification").run()
    check(app, "classification and paginated ROC")
    for threshold in [3, 5, 4]:
        app.selectbox(key="model_threshold").set_value(threshold).run()
        check(app, f"classification threshold {threshold}")
    app.checkbox(key="model_diagnostics").set_value(True).run()
    check(app, "feature diagnostics")
    app.selectbox(key="model_cohort").set_value("Acute only").run()
    check(app, "Acute classification")
    print("Dashboard checks passed. Inspect chart layout and labels in the browser separately.")


if __name__ == "__main__":
    main()
