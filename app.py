"""
CO Chart Generator - charts-only Streamlit app.

Enter the subject, the number of course outcomes (COs) and the marks for
each CO and each Bloom's taxonomy level (L1 to L6). Totals and charts
update automatically as marks are entered. Press Tab to move to the next
mark.

Rules
  * The CO marks total and the Bloom marks total must both equal 42.
    Charts are shown only when both totals are 42.
  * COs or Bloom levels with 0 marks are left out of their chart.
  * COURSE OUTCOME MAPPING shows a level per CO, from the CO's marks:
        1 to 5 marks    -> level 1
        6 to 10 marks   -> level 2
        11 or more      -> level 3

Outputs: each chart as JPG, all charts as a ZIP, and all charts in one
Word (.docx) file that can be opened and copied into any document.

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
from docx import Document  # noqa: E402
from docx.shared import Inches  # noqa: E402

TOTAL_MARKS = 42
MAX_COS = 12
BLOOM_LEVELS = 6

# Default subject and CO count. Mark inputs start empty.
SAMPLE_SUBJECT = "Programming in C"
SAMPLE_CO_COUNT = 4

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

CHART_ORDER = ["co_marks", "bloom", "mapping"]

# Hides the -/+ stepper buttons and browser spin arrows on the mark boxes.
HIDE_STEPPERS_CSS = """
<style>
div[data-testid="stNumberInput"] button { display: none !important; }
input[type=number]::-webkit-inner-spin-button,
input[type=number]::-webkit-outer-spin-button {
    -webkit-appearance: none; margin: 0;
}
input[type=number] { -moz-appearance: textfield; }
</style>
"""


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


def validate_totals(co_marks, bl_marks):
    """Return a list of problems. An empty list means both totals equal TOTAL_MARKS."""
    problems = []
    co_total = sum(co_marks)
    bl_total = sum(bl_marks)
    if abs(co_total - TOTAL_MARKS) > 1e-9:
        problems.append(f"CO marks total is {co_total}; it must be {TOTAL_MARKS}.")
    if abs(bl_total - TOTAL_MARKS) > 1e-9:
        problems.append(f"Bloom marks total is {bl_total}; it must be {TOTAL_MARKS}.")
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
# Word export
# --------------------------------------------------------------------------
def build_docx(subject, jpgs):
    """One Word file with a heading and the three charts, one after another."""
    doc = Document()
    doc.add_heading(subject, level=1)
    for key in CHART_ORDER:
        doc.add_picture(io.BytesIO(jpgs[key]), width=Inches(6.0))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@st.cache_data(show_spinner=False)
def build_outputs(subject, n_co, co_marks, bl_marks):
    """All chart files for one set of inputs. Cached, so unchanged inputs are instant."""
    base = safe_name(subject)
    cos = co_labels(n_co)
    jpgs = build_jpgs(cos, list(co_marks), bloom_labels(), list(bl_marks))
    names = {
        "co_marks": f"{base}_CO_marks.jpg",
        "bloom": f"{base}_Bloom_marks.jpg",
        "mapping": f"{base}_CO_mapping.jpg",
    }
    return {
        "jpgs": jpgs,
        "names": names,
        "zip": zip_files({names[k]: v for k, v in jpgs.items()}),
        "docx": build_docx(subject.strip() or "Subject", jpgs),
        "base": base,
    }


# --------------------------------------------------------------------------
# Streamlit UI
# --------------------------------------------------------------------------
def marks_rows(title, item_name, labels, key_prefix):
    """Table-style section: one row per item, label on the left, whole-number box on the right.

    Each box is a separate input, so the Tab key moves from one row to the next.
    """
    st.subheader(title)
    head_left, head_right = st.columns([1, 2])
    head_left.markdown(f"**{item_name}**")
    head_right.markdown("**Marks**")
    values = []
    for i, label in enumerate(labels):
        left, right = st.columns([1, 2])
        left.markdown(f"**{label}**")
        entered = right.number_input(
            f"{label} marks", min_value=0, max_value=TOTAL_MARKS, step=1,
            value=None, format="%d", placeholder="0",
            key=f"{key_prefix}_{i}", label_visibility="collapsed")
        values.append(0 if entered is None else int(entered))
    return values


@st.fragment
def marks_and_charts(subject, n_co):
    """Marks, totals and charts. Only this part reruns when a mark changes."""
    co_marks = marks_rows("Course outcome marks", "CO", co_labels(n_co),
                          key_prefix=f"co_mark_{n_co}")
    st.divider()
    bl_marks = marks_rows("Bloom's taxonomy marks", "Bloom Level", bloom_labels(),
                          key_prefix="bl_mark")
    st.divider()

    co_total = sum(co_marks)
    bl_total = sum(bl_marks)
    m1, m2, m3 = st.columns(3)
    m1.metric("Total marks (CO)", f"{co_total} / {TOTAL_MARKS}")
    m2.metric("Total marks (Bloom)", f"{bl_total} / {TOTAL_MARKS}")
    m3.metric("COs with marks", sum(1 for m in co_marks if m > 0))

    problems = validate_totals(co_marks, bl_marks)
    if problems:
        st.error(" ".join(problems) + " Charts appear when both totals are "
                 f"{TOTAL_MARKS}.")
        return

    out = build_outputs(subject, n_co, tuple(co_marks), tuple(bl_marks))
    jpgs, names = out["jpgs"], out["names"]

    st.subheader("Charts")
    c1, c2 = st.columns(2)
    with c1:
        st.image(jpgs["co_marks"])
    with c2:
        st.image(jpgs["bloom"])
    st.image(jpgs["mapping"])

    st.subheader("Downloads")
    d1, d2, d3, d4, d5 = st.columns(5)
    for col, key, label in zip((d1, d2, d3), CHART_ORDER,
                               ("CO marks (.jpg)", "Bloom marks (.jpg)", "CO mapping (.jpg)")):
        col.download_button(label, jpgs[key], file_name=names[key], mime="image/jpeg")
    d4.download_button("All charts (.zip)", out["zip"],
                       file_name=f"{out['base']}_charts.zip", mime="application/zip")
    d5.download_button("All charts (Word .docx)", out["docx"],
                       file_name=f"{out['base']}_charts.docx",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def main():
    st.set_page_config(page_title="CO Chart Generator", layout="wide")
    st.markdown(HIDE_STEPPERS_CSS, unsafe_allow_html=True)
    st.title("CO Chart Generator")
    st.caption("Enter whole-number marks. Totals and charts update automatically; "
               "press Tab to move to the next mark. "
               f"Both totals must equal {TOTAL_MARKS}.")

    with st.sidebar:
        st.header("Subject")
        subject = st.text_input("Subject name (used in file names)", value=SAMPLE_SUBJECT)
        n_co = int(st.selectbox("Number of course outcomes (COs)",
                                options=list(range(1, MAX_COS + 1)),
                                index=SAMPLE_CO_COUNT - 1))
        st.caption("Changing the number of COs resets the CO table.")

    marks_and_charts(subject, n_co)


if __name__ == "__main__":
    main()
