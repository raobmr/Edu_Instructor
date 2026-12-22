# EduPro Instructor Performance Dashboard (Streamlit) - loads data from GitHub
#
# Works on Streamlit Community Cloud. Files needed in your GitHub repo:
#   app.py            (this file - rename app_github.py to app.py, or pick it as the main file)
#   requirements.txt  (streamlit, pandas, plotly)
#   the 3 EduPro CSVs used here: Teachers, Courses, Transactions
#
# Run locally :  streamlit run app_github.py

import pandas as pd
import streamlit as st
import plotly.express as px
from urllib.parse import quote

# ---------------------------------------------------------------
# GITHUB SETTINGS  <-- EDIT THESE LINES (and the file names if different)
# ---------------------------------------------------------------
GITHUB_USER = "raobmr"
GITHUB_REPO = "education_platform"
GITHUB_BRANCH = "main"
# folder inside the repo, e.g. "data". Leave "" if CSVs are in the root
DATA_FOLDER = ""

# The exact file names of your CSVs in the GitHub repo (case-sensitive!)
FILE_NAMES = {
    "teachers": "EduPro_Online_Platform - Teachers.csv",
    "courses": "EduPro_Online_Platform - Courses.csv",
    "transactions": "EduPro_Online_Platform - Transactions.csv",
}

RAW_URL_TEMPLATE = "https://raw.githubusercontent.com/raobmr/education_platform/main/app_github.py -OutFile app_github.py"


# ---------------------------------------------------------------
# PAGE SETUP
# ---------------------------------------------------------------
st.set_page_config(page_title="EduPro Instructor Dashboard", layout="wide")
st.title("🎓 EduPro Instructor Performance Dashboard")


# ---------------------------------------------------------------
# STEP 1: LOAD DATA FROM GITHUB
# ---------------------------------------------------------------
def build_url(file_name):
    """Build the 'raw' GitHub link for one CSV file."""
    path = quote(file_name)                       # turns spaces etc. into %20
    if DATA_FOLDER.strip("/") != "":
        path = DATA_FOLDER.strip("/") + "/" + path
    return RAW_URL_TEMPLATE.format(user=GITHUB_USER, repo=GITHUB_REPO,
                                   branch=GITHUB_BRANCH, path=path)


@st.cache_data(ttl=3600, show_spinner="Loading data from GitHub...")
def load_data():
    # pandas can read a CSV straight from a web link
    teachers = pd.read_csv(build_url(FILE_NAMES["teachers"]))
    courses = pd.read_csv(build_url(FILE_NAMES["courses"]))
    transactions = pd.read_csv(build_url(FILE_NAMES["transactions"]))

    # Join the three tables: Transactions + Teachers + Courses
    data = transactions.merge(teachers, on="TeacherID")
    data = data.merge(courses, on="CourseID")
    return teachers, courses, data


# Stop with a helpful message if the settings were not edited yet
if GITHUB_USER == "your-github-username" or GITHUB_REPO == "your-repo-name":
    st.error("Please edit GITHUB_USER and GITHUB_REPO at the top of the script "
             "so the app knows where your CSV files are.")
    st.stop()

try:
    teachers, courses, data = load_data()
except Exception as error:
    st.error("Could not load the CSV files from GitHub. Check that the repo is PUBLIC, "
             "and that the branch, folder and file names (case-sensitive) are correct.")
    st.write("Link that was tried for the Teachers file:")
    st.code(build_url(FILE_NAMES["teachers"]))
    st.caption("Error: " + str(error))
    st.stop()


# ---------------------------------------------------------------
# STEP 2: SIDEBAR FILTERS
# ---------------------------------------------------------------
st.sidebar.header("Filters")

# Instructor expertise filter
all_expertise = sorted(data["Expertise"].unique())
chosen_expertise = st.sidebar.multiselect("Instructor expertise", all_expertise,
                                          default=all_expertise)

# Course category filter
all_categories = sorted(data["CourseCategory"].unique())
chosen_categories = st.sidebar.multiselect("Course category", all_categories,
                                           default=all_categories)

# Course level filter
all_levels = ["Beginner", "Intermediate", "Advanced"]
chosen_levels = st.sidebar.multiselect(
    "Course level", all_levels, default=all_levels)

# Rating range sliders
teacher_range = st.sidebar.slider(
    "Teacher rating range", 0.0, 5.0, (0.0, 5.0), step=0.1)
course_range = st.sidebar.slider(
    "Course rating range", 0.0, 5.0, (0.0, 5.0), step=0.1)

# Apply all filters to the data
filtered = data[
    (data["Expertise"].isin(chosen_expertise))
    & (data["CourseCategory"].isin(chosen_categories))
    & (data["CourseLevel"].isin(chosen_levels))
    & (data["TeacherRating"].between(teacher_range[0], teacher_range[1]))
    & (data["CourseRating"].between(course_range[0], course_range[1]))
]

# If nothing matches the filters, tell the user and stop
if filtered.empty:
    st.warning("No data matches these filters. Please widen your selection.")
    st.stop()

# One row per teacher (based on the filtered data)
teacher_summary = filtered.groupby(
    ["TeacherID", "TeacherName", "Expertise", "YearsOfExperience", "TeacherRating"]
).agg(
    Enrollments=("TransactionID", "count"),
    AvgCourseRating=("CourseRating", "mean"),
).reset_index()
teacher_summary["AvgCourseRating"] = teacher_summary["AvgCourseRating"].round(
    2)


# ---------------------------------------------------------------
# STEP 3: KPI CARDS
# ---------------------------------------------------------------
col1, col2, col3, col4 = st.columns(4)
col1.metric("Instructors", len(teacher_summary))
col2.metric("Avg Teacher Rating", round(
    teacher_summary["TeacherRating"].mean(), 2))
col3.metric("Avg Course Rating", round(filtered["CourseRating"].mean(), 2))
col4.metric("Total Enrollments", len(filtered))

st.divider()

# ---------------------------------------------------------------
# STEP 4: FOUR TABS (one for each module)
# ---------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "🏆 Leaderboard",
    "📈 Experience vs Rating",
    "🔥 Course Quality Heatmap",
    "📊 Expertise Comparison",
])

# ----- TAB 1: Instructor leaderboard -----
with tab1:
    st.subheader("Instructor Performance Leaderboard")

    sort_by = st.selectbox("Rank instructors by",
                           ["TeacherRating", "AvgCourseRating", "Enrollments"])
    top_n = st.slider("Number of instructors to show", 5, 30, 10)

    leaderboard = teacher_summary.sort_values(
        sort_by, ascending=False).head(top_n)

    fig = px.bar(leaderboard, x=sort_by, y="TeacherName", color="Expertise",
                 orientation="h", title="Top " + str(top_n) + " instructors by " + sort_by)
    fig.update_layout(
        yaxis={"categoryorder": "total ascending"})  # best on top
    st.plotly_chart(fig)

    st.dataframe(leaderboard, hide_index=True)

# ----- TAB 2: Experience vs rating scatter plots -----
with tab2:
    st.subheader("Does experience mean better ratings?")

    left, right = st.columns(2)

    fig1 = px.scatter(teacher_summary, x="YearsOfExperience", y="TeacherRating",
                      color="Expertise", hover_name="TeacherName",
                      title="Experience vs Teacher Rating")
    left.plotly_chart(fig1)

    fig2 = px.scatter(teacher_summary, x="YearsOfExperience", y="AvgCourseRating",
                      color="Expertise", hover_name="TeacherName",
                      title="Experience vs Average Course Rating")
    right.plotly_chart(fig2)

    # Correlation numbers (-1 to +1, near 0 = no relationship)
    if len(teacher_summary) > 2:
        c1 = teacher_summary["YearsOfExperience"].corr(
            teacher_summary["TeacherRating"])
        c2 = teacher_summary["YearsOfExperience"].corr(
            teacher_summary["AvgCourseRating"])
        c3 = teacher_summary["TeacherRating"].corr(
            teacher_summary["AvgCourseRating"])
        st.write("**Correlations** (−1 to +1, near 0 means no relationship)")
        a, b, c = st.columns(3)
        a.metric("Experience vs Teacher Rating", round(c1, 2))
        b.metric("Experience vs Course Rating", round(c2, 2))
        c.metric("Teacher vs Course Rating", round(c3, 2))

# ----- TAB 3: Course quality heatmap -----
with tab3:
    st.subheader("Course Rating Heatmap: Category × Level")

    heat = filtered.pivot_table(index="CourseCategory", columns="CourseLevel",
                                values="CourseRating", aggfunc="mean").round(2)

    fig = px.imshow(heat, text_auto=True, aspect="auto",
                    color_continuous_scale="RdYlGn",   # red = low, green = high
                    title="Average Course Rating")
    st.plotly_chart(fig)
    st.caption("Empty cells mean there is no data for that combination.")

    st.subheader("Teacher gender vs course level")
    gender_heat = filtered.pivot_table(index="Gender", columns="CourseLevel",
                                       values="CourseRating", aggfunc="mean").round(2)
    st.dataframe(gender_heat)

# ----- TAB 4: Expertise-wise comparison -----
with tab4:
    st.subheader("Performance by Instructor Expertise")

    expertise_table = teacher_summary.groupby("Expertise").agg(
        Instructors=("TeacherID", "count"),
        AvgTeacherRating=("TeacherRating", "mean"),
        AvgCourseRating=("AvgCourseRating", "mean"),
        AvgExperience=("YearsOfExperience", "mean"),
    ).round(2).reset_index()

    # Side-by-side bars: teacher rating vs course rating
    long_table = expertise_table.melt(id_vars="Expertise",
                                      value_vars=[
                                          "AvgTeacherRating", "AvgCourseRating"],
                                      var_name="Type", value_name="Rating")
    fig = px.bar(long_table, x="Expertise", y="Rating", color="Type", barmode="group",
                 title="Teacher Rating vs Course Rating by Expertise")
    st.plotly_chart(fig)

    st.dataframe(expertise_table.sort_values("AvgCourseRating", ascending=False),
                 hide_index=True)

    # Simple training-need finder
    weak = expertise_table[
        (expertise_table["AvgTeacherRating"] <
         expertise_table["AvgTeacherRating"].mean())
        & (expertise_table["AvgCourseRating"] < expertise_table["AvgCourseRating"].mean())
    ]
    if len(weak) > 0:
        st.warning("Possible training needs (below average on both ratings): "
                   + ", ".join(weak["Expertise"]))
    else:
        st.success("No expertise area is below average on both ratings.")
