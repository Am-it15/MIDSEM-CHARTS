"""
CO Chart Generator - charts-only Streamlit app.

Enter the subject, the number of course outcomes (COs) and the marks for
each CO and each Bloom's taxonomy level (L1 to L6). Press Tab to move to
the next field and press "Generate charts" when finished.

Rules
  * The CO marks total and the Bloom marks total must both equal 42.
    Charts are drawn only when both totals are 42.
  * COs or Bloom levels with 0 marks are left out of their chart.
  * COURSE OUTCOME MAPPING shows a level per CO, from the CO's marks:
        1 to 5 marks    -> level 1
        6 to 10 marks   -> level 2
        11 or more      -> level 3

Run:  streamlit run app.py
"""

import io
import re
import zipfile

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

TOTAL_MARKS = 42
MAX_COS = 12
BLOOM_LEVELS = 6

# Example values, used as defaults so the charts can be seen immediately.
SAMPLE_SUBJECT = "Programming in C"
SAMPLE_CO_COUNT = 4
SAMPLE_CO_MARKS = [9, 11, 5, 17]
SAMPLE_BLOOM_MARKS = [12, 18, 12, 0, 0, 0]

BAR_COLOR = "#2E75B6"
BAR_EDGE = "#1F4E79"

# One distinct colour per Bloom level, so the pie slices are easy to tell apart.
BLOOM_COLORS = {
    "L1": "#E63946",
    "L2": "#2A9D8F",
    "L3": "#F4A261",
    "L4": "#457B9D",
    "L5": "#8E44AD",
    "L6": "#F1C40F",
}

# Colour per mapping level (1 = light, 3 = dark).
LEVEL_COLORS = {1: "#9DC3E6", 2: "#2E75B6", 3: "#1F4E79"}

CHART_TITLES = {
    "co_marks": "COURSE OUTCOME-WISE MARK DISTRIBUTION",
    "bloom": "BLOOM'S TAXONOMY LEVEL-WISE MARK DISTRIBUTION",
    "mapping": "COURSE OUTCOME MAPPING",
}


# --------------------------------------------------------------------------
# Data helpers
# --------------------------------------------------------------------------
def co_labels(n_co):
    return [f"CO{i}" for i in range(1, n_co + 1)]


def bloom_labels():
    return [f"L{i}" for i in range(1, BLOOM_LEVELS + 1)]


def level_for_marks(marks):
    """Mapping level from a CO's marks. 0 means no marks (left out of the chart)."""
    if marks <= 0:
        return 0
    if marks <= 5:
        return 1
    if marks <= 10:
        return 2
    return 3


def sample_value(values, index):
    """Sample default for position `index`, or 0 when there is no sample."""
    return float(values[index]) if index < len(values) else 0.0


def validate_totals(co_marks, bl_marks):
    """Return a list of problems. An empty list means both totals equal TOTAL_MARKS."""
    problems = []
    co_total = sum(co_marks)
    bl_total = sum(bl_marks)
    if abs(co_total - TOTAL_MARKS) > 1e-9:
        problems.append(f"CO marks total is {co_total:g}; it must be {TOTAL_MARKS}.")
    if abs(bl_total - TOTAL_MARKS) > 1e-9:
        problems.append(f"Bloom marks total is {bl_total:g}; it must be {TOTAL_MARKS}.")
    return problems


def _keep_nonzero(labels, values):
    pairs = [(lab, val) for lab, val in zip(labels, values) if val > 0]
    return [p[0] for p in pairs], [p[1] for p in pairs]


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


def _empty_jpg(title):
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.text(0.5, 0.5, "No marks entered", ha="center", va="center", fontsize=12)
    ax.axis("off")
    ax.set_title(title, fontsize=14, fontweight="bold")
    return _fig_to_jpg(fig)


def co_marks_jpg(cos, marks):
    labels, values = _keep_nonzero(cos, marks)
    if not values:
        return _empty_jpg(CHART_TITLES["co_marks"])
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar(labels, values, color=BAR_COLOR, edgecolor=BAR_EDGE)
    ax.bar_label(bars, padding=3, fontsize=10)
    ax.set_title(CHART_TITLES["co_marks"], fontsize=14, fontweight="bold")
    ax.set_ylabel("Marks")
    ax.set_ylim(0, max(values) * 1.15)
    ax.grid(axis="y", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    return _fig_to_jpg(fig)


def bloom_jpg(levels, marks):
    labels, values = _keep_nonzero(levels, marks)
    if not values:
        return _empty_jpg(CHART_TITLES["bloom"])
    total = sum(values)
    fig, ax = plt.subplots(figsize=(9, 7))
    wedges, _ = ax.pie(
        values,
        colors=[BLOOM_COLORS[lab] for lab in labels],
        startangle=90,
        counterclock=False,
        wedgeprops={"edgecolor": "white"},
    )
    # Each label sits outside the pie and is joined to its slice by a leader line
    # made of two straight segments: radial out from the slice, then horizontal to the text.
    for lab, val, wedge in zip(labels, values, wedges):
        angle = np.deg2rad((wedge.theta2 - wedge.theta1) / 2.0 + wedge.theta1)
        x, y = np.cos(angle), np.sin(angle)
        elbow_x, elbow_y = 1.12 * x, 1.12 * y
        side = 1.0 if x >= 0 else -1.0
        end_x = 1.2 * side
        ax.plot([x, elbow_x, end_x], [y, elbow_y, elbow_y],
                color="#444444", linewidth=0.9, zorder=1)
        ax.text(end_x + 0.03 * side, elbow_y,
                f"{lab}: {val / total * 100:.1f}%",
                ha="left" if side > 0 else "right", va="center", fontsize=11)
    ax.set_xlim(-1.6, 1.6)
    ax.set_ylim(-1.45, 1.6)
    ax.axis("equal")
    ax.set_title(CHART_TITLES["bloom"], fontsize=14, fontweight="bold", pad=28)
    return _fig_to_jpg(fig)


def mapping_jpg(cos, marks):
    levels = [level_for_marks(m) for m in marks]
    labels, values = _keep_nonzero(cos, levels)
    if not values:
        return _empty_jpg(CHART_TITLES["mapping"])
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar(labels, values, color=[LEVEL_COLORS[v] for v in values],
                  edgecolor="#1F4E79")
    ax.bar_label(bars, labels=[f"Level {v}" for v in values], padding=3, fontsize=10)
    ax.set_title(CHART_TITLES["mapping"], fontsize=14, fontweight="bold")
    ax.set_ylabel("Mapping level")
    ax.set_yticks([1, 2, 3])
    ax.set_ylim(0, 3.6)
    ax.grid(axis="y", alpha=0.3)
    ax.spines[["top", "right"]].set_visible(False)
    return _fig_to_jpg(fig)


def build_jpgs(cos, co_marks, bloom_names, bl_marks):
    return {
        "co_marks": co_marks_jpg(cos, co_marks),
        "bloom": bloom_jpg(bloom_names, bl_marks),
        "mapping": mapping_jpg(cos, co_marks),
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
def marks_rows(form_title, labels, samples, key_prefix):
    """Table-style section: one row per item, label on the left, input on the right.

    Each row is a real input inside the form, so Tab moves to the next row.
    """
    st.subheader(form_title)
    head_left, head_right = st.columns([1, 2])
    head_left.markdown("**Item**")
    head_right.markdown("**Marks**")
    values = []
    for i, label in enumerate(labels):
        left, right = st.columns([1, 2])
        left.markdown(f"**{label}**")
        values.append(float(right.number_input(
            f"{label} marks", min_value=0.0, step=0.5,
            value=sample_value(samples, i), key=f"{key_prefix}_{i}",
            label_visibility="collapsed")))
    return values


def main():
    st.set_page_config(page_title="CO Chart Generator", layout="wide")
    st.title("CO Chart Generator")
    st.caption("Type each mark and press Tab to move to the next row. "
               f"Press Generate charts when finished. Both totals must equal {TOTAL_MARKS}.")

    with st.sidebar:
        st.header("Subject")
        subject = st.text_input("Subject name (used in file names)", value=SAMPLE_SUBJECT)
        n_co = int(st.number_input("Number of course outcomes (COs)",
                                   min_value=1, max_value=MAX_COS,
                                   value=SAMPLE_CO_COUNT, step=1))
        st.markdown("Changing the number of COs adds or removes CO rows.")

    with st.form("marks_form"):
        co_marks = marks_rows("1. Course outcome marks", co_labels(n_co),
                              SAMPLE_CO_MARKS, "co_mark")
        st.divider()
        bl_marks = marks_rows("2. Bloom's taxonomy marks", bloom_labels(),
                              SAMPLE_BLOOM_MARKS, "bl_mark")
        st.divider()
        st.form_submit_button("Generate charts", type="primary")

    co_total = sum(co_marks)
    bl_total = sum(bl_marks)
    m1, m2, m3 = st.columns(3)
    m1.metric("Total marks (CO)", f"{co_total:g} / {TOTAL_MARKS}")
    m2.metric("Total marks (Bloom)", f"{bl_total:g} / {TOTAL_MARKS}")
    m3.metric("COs with marks", sum(1 for m in co_marks if m > 0))

    problems = validate_totals(co_marks, bl_marks)
    if problems:
        st.error(" ".join(problems) + " Correct the marks and press Generate charts.")
        return

    base = safe_name(subject)
    cos = co_labels(n_co)
    jpgs = build_jpgs(cos, co_marks, bloom_labels(), bl_marks)
    jpg_names = {
        "co_marks": f"{base}_CO_marks.jpg",
        "bloom": f"{base}_Bloom_marks.jpg",
        "mapping": f"{base}_CO_mapping.jpg",
    }

    st.subheader("Charts")
    c1, c2 = st.columns(2)
    with c1:
        st.image(jpgs["co_marks"])
    with c2:
        st.image(jpgs["bloom"])
    st.image(jpgs["mapping"])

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
