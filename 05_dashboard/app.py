"""CMS dashboard. All data and analysis results come from the HTTP API."""

import os
from urllib.parse import urlencode

import altair as alt
import pandas as pd
import requests
import streamlit as st


API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
PAGES = ["Overview & cleaning", "1. Who gets rated?", "2. Rating distributions", "3. High-rating classification"]
MODEL_LABELS = {
    "majority_baseline": "Majority baseline",
    "structural": "Structural model",
    "rating_derived_comparison": "Rating-derived comparison",
}


@st.cache_data(ttl=60, max_entries=100, show_spinner="Contacting API; a sleeping service may take up to two minutes...")
def request_json(url):
    response = requests.get(url, timeout=120)
    if not response.ok:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        raise RuntimeError(f"API returned {response.status_code}: {str(detail)[:500]}")
    return response.json()


def fetch(route, **params):
    params = {key: str(value).lower() if isinstance(value, bool) else value for key, value in params.items() if value is not None}
    url = API_URL + route
    if params:
        url += "?" + urlencode(params)
    return url, request_json(url)


def source(url, payload, label="API request and response"):
    with st.expander(label):
        st.code(url, language="text")
        st.json(payload)


def table(rows):
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def warnings(result):
    if result.get("warnings"):
        with st.expander("Interpretation and limitations"):
            for message in result["warnings"]:
                st.write("• " + message)


def overview():
    st.header("Overview & cleaning")
    url, payload = fetch("/pipeline")
    data, snapshot = payload["result"], payload["snapshot"]
    st.write("Explore which hospitals receive CMS ratings, how ratings differ by ownership, and how much structural characteristics help classify high ratings.")
    st.caption(f"Fixed CMS release: {snapshot['release_date']} · Dataset: {snapshot['dataset_id']}")
    st.markdown(f"[CMS source]({snapshot['source_page']})")
    columns = st.columns(4)
    for column, label, value in zip(columns, ["Hospitals", "Rated", "Unrated", "Cleaned columns"], [data["cleaned_rows"], data["rated_n"], data["unrated_n"], data["cleaned_columns"]]):
        column.metric(label, f"{value:,}")
    st.subheader("From source to result")
    st.write(" → ".join(data["stages"]))
    st.write(f"Raw: {snapshot['raw_rows']:,} rows × {snapshot['raw_columns']} columns. Cleaned: {data['cleaned_rows']:,} rows × {data['cleaned_columns']} columns.")
    st.caption("No hospital rows were removed. Seven derived columns were added. This is a fixed snapshot, not a live hospital feed.")
    source(url, payload, "Overview API request and response")

    st.subheader("Cleaning decisions")
    log_url, log = fetch("/pipeline/cleaning-log")
    table(log["result"]["steps"])
    st.caption("Affected counts may refer to cells or rows; read each note. A zero count means the check found nothing to change.")
    source(log_url, log, "Cleaning-log API request and response")
    with st.expander("Missingness and hospital-type counts"):
        table(data["missingness"])
        table(data["coverage_by_type"])

    st.subheader("Browse cleaned hospitals")
    state = st.text_input("State or territory code (blank for all)", max_chars=2, key="state_filter").strip()
    availability = st.selectbox("Rating availability", ["All", "Rated", "Unrated"], key="availability")
    page = st.number_input("Data page (50 rows per page)", min_value=1, value=1, step=1, key="data_page")
    try:
        data_url, hospitals = fetch("/data/hospitals", state=state or None, rating_available={"All": None, "Rated": True, "Unrated": False}[availability], limit=50, offset=(page - 1) * 50)
        table(hospitals["result"]["rows"])
        st.caption(f"{hospitals['result']['total']:,} hospitals match; {hospitals['result']['returned']} shown. If a filtered page is empty, return to page 1.")
        source(data_url, hospitals, "Hospital-data API request and response")
    except (requests.RequestException, RuntimeError, ValueError) as error:
        st.warning(f"Hospital table could not load: {error}")
        st.caption("Enter a valid two-letter state/territory code, or leave it blank for all hospitals. The overview above is still available.")



def coverage():
    st.header("1. Who gets rated?")
    st.write("Is having a rating associated with hospital structure? No rating does not mean poor care.")
    groups = {"Hospital type": "hospital_type", "Ownership": "ownership", "Emergency services": "emergency"}
    cohorts = {"Acute + CAH": "main", "Acute + CAH + VA": "with_va", "Acute only": "acute", "CAH only": "cah"}
    group = st.selectbox("Compare by", list(groups), key="coverage_group")
    cohort = st.selectbox("Hospital sample", list(cohorts), key="coverage_cohort")
    minimum = st.slider("Minimum total hospitals per tested group", 5, 100, 30, 5, key="coverage_minimum")
    url, payload = fetch("/analysis/rating-coverage", group_by=groups[group], cohort=cohorts[cohort], min_group_n=minimum)
    result = payload["result"]
    st.caption("CAH = Critical Access Hospital; VA = Veterans Health Administration hospital. Group size includes rated and unrated hospitals.")
    columns = st.columns(3)
    columns[0].metric("Selected hospitals", result["cohort_n"])
    columns[1].metric("Tested hospitals", result["tested_n"])
    columns[2].metric("Small-group exclusions", result["small_group_excluded_n"])
    excluded = {row["group"] for row in result["excluded_groups"]}
    bars = []
    short_types = {
        "Acute Care Hospitals": "Acute Care",
        "Critical Access Hospitals": "CAH",
        "Acute Care - Veterans Administration": "VA",
    }
    for row in result["coverage"]:
        label = short_types.get(row["group"], row["group"]) + (" (excluded)" if row["group"] in excluded else "")
        for status, count in [("Rated", row["rated_n"]), ("Not rated", row["unrated_n"])]:
            bars.append({"group": row["group"], "display_group": label, "status": status, "count": count, "group_n": row["total_n"]})
    if bars:
        chart = alt.Chart(pd.DataFrame(bars)).mark_bar().encode(
            x=alt.X("count:Q", stack="normalize", title="Share of hospitals", axis=alt.Axis(format="%")),
            y=alt.Y("display_group:N", title=None, axis=alt.Axis(labelLimit=240)),
            color=alt.Color("status:N", scale=alt.Scale(domain=["Rated", "Not rated"], range=["#0072B2", "#E69F00"]), title="Rating availability"),
            tooltip=["group:N", "status:N", "count:Q", "group_n:Q"],
        )
        st.altair_chart(chart)
    source(url, payload)
    st.caption("Percentages compare coverage despite different group sizes. Counts and exact percentages remain in the table; excluded groups stay visible.")
    table(result["coverage"])
    stats = result["statistics"]
    if stats:
        st.write(f"χ² = {stats['chi2']:.2f}; df = {stats['dof']}; p {stats['p_value_display']}; Cramér's V = {stats['cramers_v']:.3f}.")
        st.write(f"Minimum expected count: {stats['min_expected']:.2f}; cells below 5: {stats['n_expected_lt_5']}.")
    else:
        st.info("No test is available for this selection; see the interpretation notes.")
    st.caption("Ownership comparisons can reflect hospital-type mix. Compare Acute and CAH separately; adding VA also changes Federal group membership.")
    with st.expander("Unrated footnotes, group composition, and external reference"):
        table(result["unrated_footnotes_by_type"])
        table(result["group_type_composition"])
        table(result["external_reference"]["comparison"])
        st.write(result["external_reference"]["note"])
    warnings(result)


def distribution():
    st.header("2. Rating distributions")
    st.write("Among rated hospitals, do star-rating ranks differ by ownership?")
    cohorts = {"All rated": "all_rated", "Acute only": "acute", "All rated, common groups": "all_rated_common_groups"}
    cohort = st.selectbox("Hospital sample", list(cohorts), key="distribution_cohort")
    minimum = st.slider("Minimum rated hospitals per tested group", 5, 100, 30, 5, key="distribution_minimum")
    url, payload = fetch("/analysis/rating-by-group", cohort=cohorts[cohort], min_group_n=minimum)
    result = payload["result"]
    st.caption(f"Rated in sample: {result['cohort_rated_n']:,}; tested: {result['tested_n']:,}; excluded from test: {result['group_excluded_n']}.")
    bars = pd.DataFrame(result["distribution"])
    if not bars.empty:
        bars["display_group"] = bars["group"] + bars["included_in_test"].map({True: "", False: " (excluded)"})
        chart = alt.Chart(bars).mark_bar(stroke="white", strokeWidth=0.5).encode(
            x=alt.X("percent:Q", stack="zero", title="Share within ownership group (%)", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("display_group:N", title=None),
            color=alt.Color("stars:O", title="CMS stars", scale=alt.Scale(domain=[1, 2, 3, 4, 5], range=["#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"])),
            order=alt.Order("stars:Q"),
            tooltip=["group:N", "stars:O", "hospital_n:Q", "group_rated_n:Q", alt.Tooltip("percent:Q", format=".1f")],
        )
        st.altair_chart(chart)
    source(url, payload)
    st.caption("The full 1–5 star distribution shows differences that a shared median can hide. Small groups remain visible but are excluded from the test.")
    table(result["group_summary"])
    stats = result["statistics"]
    if stats:
        st.write(f"Kruskal–Wallis H = {stats['h_statistic']:.2f}; df = {stats['dof']}; p {stats['p_value_display']}; ε² = {stats['epsilon_squared']:.4f}.")
    else:
        st.info("No global test is available for this selection.")
    st.subheader("Pairwise comparisons")
    st.write(result["pairwise_status"])
    if result["pairwise"]:
        st.dataframe(
            pd.DataFrame(result["pairwise"]), width="stretch", hide_index=True,
            column_config={
                "raw_p_value": st.column_config.NumberColumn("Raw p", format="%.2e"),
                "holm_p_value": st.column_config.NumberColumn("Holm p", format="%.2e"),
            },
        )
    st.caption("Holm adjusts all pairs within this sample. Probability is P(A>B) + half the tie probability; above 0.5 favors A. Nonsignificance does not establish equality.")
    st.caption("Rated hospitals are a selected subset. Federal is heavily composed of VA hospitals; neither ownership nor its coefficients establish causation.")
    warnings(result)


def classification():
    st.header("3. High-rating classification")
    st.write("Can structural features distinguish high-rated hospitals? This is same-snapshot classification, not a future forecast.")
    cohort = st.selectbox("Hospital sample", ["All rated", "Acute only"], key="model_cohort")
    options = [3, 4, 5] if cohort == "All rated" else [4]
    threshold = st.selectbox("High rating means stars at least", options, index=options.index(4), key="model_threshold")
    diagnostics = False
    if cohort == "All rated" and threshold == 4:
        diagnostics = st.checkbox("Show feature diagnostics and descriptive coefficients", key="model_diagnostics")
    else:
        st.caption("Diagnostics are available for all-rated threshold 4 only. Acute results are available at threshold 4.")
    params = {"threshold": threshold, "cohort": "all_rated" if cohort == "All rated" else "acute"}
    url, payload = fetch("/analysis/high-rating-model", **params, diagnostics=diagnostics)
    result = payload["result"]
    st.caption(f"{result['rated_n']:,} hospitals; {result['high_n']:,} high-rated ({result['high_percent']:.1f}%). Classification cutoff stays 0.5.")
    scores = pd.DataFrame(result["summary"])
    scores["display_model"] = scores["model"].map(MODEL_LABELS)
    chart = alt.Chart(scores).mark_bar(color="#0072B2").encode(
        x=alt.X("mean_fold_auc:Q", title="Mean five-fold AUC", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("display_model:N", title=None, sort=list(MODEL_LABELS.values()), axis=alt.Axis(labelLimit=240)),
        tooltip=["display_model:N", alt.Tooltip("mean_fold_auc:Q", format=".3f"), alt.Tooltip("sd_fold_auc:Q", format=".3f")],
    )
    st.altair_chart(chart)
    source(url, payload, "Model API request and response")
    st.caption("AUC measures ranking, not percent correctly classified. Rating-derived comparison uses outcome-related information and is not structural-only performance.")
    table(scores[["display_model", "mean_fold_auc", "sd_fold_auc", "mean_fold_balanced_accuracy", "mean_fold_average_precision", "mean_fold_accuracy"]].to_dict(orient="records"))
    st.caption("AP depends on prevalence. Ordinary accuracy can favor guessing the majority class. Fold SD is not a confidence interval; thresholds define different outcomes.")

    st.subheader("Out-of-fold ROC curves")
    offset, total = 0, 1
    roc_rows, requests_used = [], []
    while offset < total:
        detail_url, detail = fetch("/analysis/high-rating-model/details", **params, kind="roc", limit=500, offset=offset)
        page = detail["result"]
        roc_rows.extend(page["rows"])
        requests_used.append((detail_url, detail))
        total = page["total"]
        if not page["returned"]:
            break
        offset += page["returned"]
    roc = pd.DataFrame(roc_rows)
    if not roc.empty:
        roc["display_model"] = roc["model"].map(MODEL_LABELS)
        curve = alt.Chart(roc).mark_line().encode(
            x=alt.X("fpr:Q", title="False-positive rate", scale=alt.Scale(domain=[0, 1])),
            y=alt.Y("tpr:Q", title="True-positive rate", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("display_model:N", title="Model"),
            strokeDash=alt.StrokeDash("display_model:N", title="Model"),
            order="fpr:Q",
            tooltip=["display_model:N", "fpr:Q", "tpr:Q"],
        )
        st.altair_chart(curve)
    with st.expander("ROC API requests and responses (all pages)"):
        for detail_url, detail in requests_used:
            st.code(detail_url, language="text")
            st.json(detail)
    st.caption("ROC points pool out-of-fold scores; the table reports mean fold AUC. The pooled baseline curve can differ from a diagonal because its score changes by fold.")
    with st.expander("Fold scores and confusion matrices"):
        table(result["fold_metrics"])
        for row in result["summary"]:
            st.write(MODEL_LABELS[row["model"]])
            matrix = pd.DataFrame(row["confusion_matrix"], index=["Actual other", "Actual high"], columns=["Predicted other", "Predicted high"])
            st.dataframe(matrix)
    if result.get("diagnostics"):
        st.subheader("Feature diagnostics")
        table(result["diagnostics"]["ablation_summary"])
        table(result["diagnostics"]["coefficients"])
        st.caption("Same-fold exploratory comparisons, not additive feature contributions. Coefficients come from a separate full-data fit; inspect sparse-category flags and sample sizes.")
    warnings(result)


st.set_page_config(page_title="CMS Hospital Pipeline", layout="wide")
st.title("CMS Hospital Informatics Pipeline")
st.sidebar.caption("November 12, 2026 snapshot")
page = st.sidebar.radio("Explore", PAGES, key="navigation")
st.sidebar.caption(f"API: {API_URL}")
if st.sidebar.button("Refresh API responses"):
    request_json.clear()
st.sidebar.caption("Responses are cached for 60 seconds. Data changes also require an API restart.")
try:
    {PAGES[0]: overview, PAGES[1]: coverage, PAGES[2]: distribution, PAGES[3]: classification}[page]()
except (requests.RequestException, RuntimeError, ValueError) as error:
    st.error(f"Could not load this page: {error}")
    st.info("Check the API terminal and API_URL, then refresh. No local-file fallback is used.")
