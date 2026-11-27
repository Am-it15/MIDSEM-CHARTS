"""
CO Chart Generator - charts-only Streamlit app.

Enter the subject, the number of course outcomes (COs), the marks per CO,
the marks per Bloom's taxonomy level and the number of questions per CO.
The app draws three charts and lets you download them as JPG images.

Run:  streamlit run app.py
"""

import io
import re
import zipfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

MAX_COS = 12
BLOOM_LEVELS = 6

# Example values (used as defaults so the charts can be seen immediately).
SAMPLE_CO_MARKS = [9, 11, 5, 17]
SAMPLE_CO_QUESTIONS = [5, 7, 1, 5]
SAMPLE_BLOOM_MARKS = [12, 18, 12, 0, 0, 0]

PALETTE = ["#1F4E79", "#2E75B6", "#9DC3E6", "#F4B183", "#A9D18E", "#FFD966",
           "#C5B3E6", "#F8CBAD", "#BDD7EE", "#E2EFDA", "#D9D9D9", "#FCE4D6"]

CHART_TITLES = {
    "co_marks": "COURSE OUTCOME-WISE MARK DISTRIBUTION",
    "bloom": "BLOOM'S TAXONOMY LEVEL-WISE MARK DISTRIBUTION",
    "mapping": "COURSE OUTCOME MAPPING (QUESTIONS PER CO)",
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def co_labels(n_co):
    return [f"CO{i}" for i in range(1, n_co + 1)]


def bloom_labels():
    return [f"L{i}" for i in range(1, BLOOM_LEVELS + 1)]


def _padded(values, size):
    """Use the sample values for the first rows and zeros for the rest."""
    return [values[i] if i < len(values) else 0 for i in range(size)]


def default_co_table(n_co):
    return pd.DataFrame({
        "CO": co_labels(n_co),
        "Marks": [float(v) for v in _padded(SAMPLE_CO_MARKS, n_co)],
        "No. of Questions": _padded(SAMPLE_CO_QUESTIONS, n_co),
    })


def default_bloom_table():
    return pd.DataFrame({
        "Bloom Level": bloom_labels(),
        "Marks": [float(v) for v in SAMPLE_BLOOM_MARKS],
    })


def _numbers(series):
    return pd.to_numeric(series, errors="coerce").fillna(0).clip(lower=0)


def safe_name(text):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text.strip()).strip("_") or "subject"


# --------------------------------------------------------------------------
# Charts (matplotlib -> JPG bytes)
# --------------------------------------------------------------------------
def _fig_to_jpg(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="jpg", dpi=200, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def bar_jpg(subject, labels, values, title, ylabel):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar(labels, values, color=PALETTE[1], edgecolor=PALETTE[0])
    ax.bar_label(bars, padding=3, fontsize=10)
    ax.set_title(f"{subject}\n{title}", fontsize=13, fontweight="bold")
    ax.set_xlabel("Course Outcome")
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, max([*values, 1]) * 1.15)
    ax.grid(axis="y", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    return _fig_to_jpg(fig)


def pie_jpg(subject, labels, values, title):
    pairs = [(lab, val) for lab, val in zip(labels, values) if val > 0]
    fig, ax = plt.subplots(figsize=(8, 7))
    if pairs:
        names, vals = zip(*pairs)
        total = sum(vals)
        ax.pie(
            vals,
            labels=names,
            colors=[PALETTE[i % len(PALETTE)] for i in range(len(vals))],
            autopct=lambda p: f"{p:.1f}%\n({round(p * total / 100):g} marks)",
            startangle=90,
            wedgeprops={"edgecolor": "white"},
            textprops={"fontsize": 10},
        )
        ax.axis("equal")
    else:
        ax.text(0.5, 0.5, "No marks entered", ha="center", va="center")
        ax.axis("off")
    ax.set_title(f"{subject}\n{title}", fontsize=13, fontweight="bold")
    return _fig_to_jpg(fig)


def build_jpgs(subject, cos, co_marks, co_qs, bloom_names, bl_marks):
    return {
        "co_marks": bar_jpg(subject, cos, co_marks, CHART_TITLES["co_marks"], "Marks"),
        "bloom": pie_jpg(subject, bloom_names, bl_marks, CHART_TITLES["bloom"]),
        "mapping": bar_jpg(subject, cos, co_qs, CHART_TITLES["mapping"], "No. of questions"),
    }


def zip_files(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


# --------------------------------------------------------------------------
# Streamlit UI
# --------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="CO Chart Generator", layout="wide")
    st.title("CO Chart Generator")
    st.caption("Enter the totals for each course outcome and Bloom level. "
               "The charts update as you type and can be downloaded as JPG.")

    with st.sidebar:
        st.header("Subject")
        subject = st.text_input("Subject name", value="Programming in C")
        n_co = int(st.number_input("Number of course outcomes (COs)",
                                   min_value=1, max_value=MAX_COS, value=4, step=1))
        st.markdown("Changing the number of COs resets the CO table.")

    cos = co_labels(n_co)

    st.subheader("1. Course outcome data")
    st.caption("Marks: total marks for the CO. No. of Questions: questions mapped to the CO.")
    co_df = st.data_editor(
        default_co_table(n_co),
        key=f"co_table_{n_co}",
        hide_index=True,
        num_rows="fixed",
        disabled=["CO"],
        column_config={
            "Marks": st.column_config.NumberColumn("Marks", min_value=0, step=0.5),
            "No. of Questions": st.column_config.NumberColumn("No. of Questions",
                                                              min_value=0, step=1, format="%d"),
        },
    )

    st.subheader("2. Bloom's taxonomy data")
    bl_df = st.data_editor(
        default_bloom_table(),
        key="bloom_table",
        hide_index=True,
        num_rows="fixed",
        disabled=["Bloom Level"],
        column_config={
            "Marks": st.column_config.NumberColumn("Marks", min_value=0, step=0.5),
        },
    )

    co_marks = _numbers(co_df["Marks"]).astype(float).tolist()
    co_qs = _numbers(co_df["No. of Questions"]).astype(int).tolist()
    bl_marks = _numbers(bl_df["Marks"]).astype(float).tolist()
    bloom_names = bloom_labels()
    subject_clean = subject.strip() or "Subject"

    co_total = sum(co_marks)
    bl_total = sum(bl_marks)
    m1, m2, m3 = st.columns(3)
    m1.metric("Total marks (CO)", f"{co_total:g}")
    m2.metric("Total marks (Bloom)", f"{bl_total:g}")
    m3.metric("Questions mapped", sum(co_qs))

    if co_total == 0 and bl_total == 0:
        st.info("Enter marks in the tables to generate the charts.")
        return
    if abs(co_total - bl_total) > 1e-9:
        st.warning(f"CO marks total ({co_total:g}) does not equal Bloom marks total "
                   f"({bl_total:g}). Check the two tables.")

    jpgs = build_jpgs(subject_clean, cos, co_marks, co_qs, bloom_names, bl_marks)
    base = safe_name(subject_clean)
    jpg_names = {
        "co_marks": f"{base}_CO_marks.jpg",
        "bloom": f"{base}_Bloom_marks.jpg",
        "mapping": f"{base}_CO_mapping.jpg",
    }

    st.subheader("Charts")
    c1, c2 = st.columns(2)
    with c1:
        st.image(jpgs["co_marks"], caption=CHART_TITLES["co_marks"])
    with c2:
        st.image(jpgs["bloom"], caption=CHART_TITLES["bloom"])
    st.image(jpgs["mapping"], caption=CHART_TITLES["mapping"])

    st.subheader("Downloads")
    d1, d2, d3, d4 = st.columns(4)
    for col, key, label in zip((d1, d2, d3),
                               ("co_marks", "bloom", "mapping"),
                               ("CO marks (.jpg)", "Bloom marks (.jpg)", "CO mapping (.jpg)")):
        col.download_button(label, jpgs[key], file_name=jpg_names[key], mime="image/jpeg")
    d4.download_button("All charts (.zip)",
                       zip_files({jpg_names[k]: v for k, v in jpgs.items()}),
                       file_name=f"{base}_charts.zip", mime="application/zip")


if __name__ == "__main__":
    main()
