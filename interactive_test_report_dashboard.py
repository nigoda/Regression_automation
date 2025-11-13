import streamlit as st
import pandas as pd
import glob
import io
import os
import plotly.express as px
import subprocess
import sys

st.set_page_config(page_title="UnitTest Report Dashboard", layout="wide")

@st.cache_data
def list_excel_files(search_paths):
    files = []
    for p in search_paths:
        try:
            files.extend(glob.glob(os.path.join(p, "*.xlsx")))
        except Exception:
            continue
    # remove duplicates while preserving order and return sorted list
    return sorted(list(dict.fromkeys(files)))

@st.cache_data
def load_workbook_bytes(file_bytes):
    if isinstance(file_bytes, (bytes, bytearray)):
        return pd.read_excel(io.BytesIO(file_bytes), sheet_name=None)
    raise TypeError("Expected bytes for load_workbook_bytes")

@st.cache_data
def load_workbook_from_path(path):
    return pd.read_excel(path, sheet_name=None)

def refresh_app():
    """
    Clear caches (best-effort) and rerun the Streamlit app.
    Uses the new st.rerun() when available, falls back to the old experimental API.
    """
    try:
        # Clear cached data produced by @st.cache_data
        try:
            st.cache_data.clear()
        except Exception:
            # some streamlit versions may not expose clear() or may error — ignore
            pass
        # Prefer stable rerun if present
        if hasattr(st, "rerun"):
            st.rerun()
        else:
            # fallback for older streamlit versions
            st.experimental_rerun()
    except Exception as e:
        # If rerun is unavailable for some reason, show a message and raise
        st.error(f"Failed to refresh the app: {e}")
        raise

def run_regression_script(script_path: str):
    """
    Launches the given Python script using the same Python interpreter.
    Returns (success: bool, output: str)
    """
    try:
        # Use sys.executable to ensure same environment; provide script path as argument.
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        if result.returncode == 0:
            return True, result.stdout or "Script completed with no output."
        else:
            # combine stdout+stderr for more context
            out = result.stdout or ""
            err = result.stderr or ""
            return False, (out + ("\n\nSTDERR:\n" + err if err else ""))
    except Exception as e:
        return False, str(e)

st.title("📊 UnitTest Report — Interactive Dashboard")
st.markdown(
    "This dashboard reads the Excel report and shows interactive tables and charts.\n\n"
    "You can also run the **Regression Report Generator** directly from here."
)

with st.sidebar:
    st.header("⚙️ Data source & Actions")

    # Paths to search for .xlsx
    search_paths = [".", "/mnt/data", "./reports"]
    excel_files = list_excel_files(search_paths)

    # default expected file produced by your script
    default_path = os.path.abspath("test_report.xlsx")
    if os.path.exists(default_path) and default_path not in excel_files:
        excel_files.insert(0, default_path)

    selected_path = None
    options = ["-- choose file --"] + excel_files
    default_index = 0
    if os.path.exists(default_path):
        try:
            default_index = options.index(default_path)
        except ValueError:
            default_index = 0

    chosen = st.selectbox("Choose existing .xlsx file", options, index=default_index)
    if chosen and chosen != "-- choose file --":
        selected_path = chosen

    uploaded_file = st.file_uploader("Or upload an Excel file (.xlsx)", type=["xlsx"])
    script_path = os.path.join(os.getcwd(), "02_Regression_report_updated_v2.py")

    if st.button("▶️ Run Report (Generate test_report.xlsx)"):
        if os.path.exists(script_path):
            with st.spinner("Running regression report... Please wait ⏳"):
                success, output = run_regression_script(script_path)
            if success:
                st.success("✅ Report generation completed successfully.")
                st.text_area("Script Output", output, height=200)
                # refresh app so that newly created test_report.xlsx is picked up
                refresh_app()
            else:
                st.error("❌ Report generation failed.")
                st.text_area("Error Output", output, height=200)
        else:
            st.error(f"Script not found: {script_path}")

    max_rows = st.number_input("Max rows to show per table", min_value=10, max_value=10000, value=500, step=10)
    show_charts = st.checkbox("Show charts", value=True)
    st.caption("Excel files found in current working directory or /mnt/data are listed above.")

workbook = None
source_label = "No file loaded"

try:
    if uploaded_file is not None:
        source_label = f"Uploaded: {uploaded_file.name}"
        file_bytes = uploaded_file.read()
        workbook = load_workbook_bytes(file_bytes)
    elif selected_path:
        selected_abs = os.path.abspath(selected_path)
        source_label = f"Path: {selected_abs}"
        workbook = load_workbook_from_path(selected_abs)
    else:
        if os.path.exists(default_path):
            source_label = f"Path: {default_path}"
            workbook = load_workbook_from_path(default_path)
except Exception as e:
    st.error(f"Failed to load workbook: {e}")

if workbook is None:
    st.warning("No workbook loaded. Pick a file, upload one, or click 'Run Report' to generate it.")
    st.stop()

st.success(f"✅ Loaded: {source_label}")

sheets = {name: df for name, df in workbook.items()}
st.markdown("## 📋 Summary")
col1, col2, col3, col4 = st.columns(4)
summary_df = sheets.get("Summary")

with col1:
    st.metric("Sheets", len(sheets))
if summary_df is not None and not summary_df.empty:
    def get_val(cat):
        try:
            return int(summary_df.loc[summary_df["Category"] == cat, "Count"].values[0])
        except Exception:
            return None

    total_tests = get_val("Total Test Case Executed")
    not_exec = get_val("Not Executed Test Case")
    failed = get_val("Failed Test Cases")
else:
    total_tests = not_exec = failed = None

with col2:
    st.metric("Total Executed", total_tests or "—")
with col3:
    st.metric("Not Executed", not_exec or "—")
with col4:
    st.metric("Failed Cases", failed or "—")

if show_charts and summary_df is not None and not summary_df.empty:
    try:
        fig = px.bar(summary_df, x="Category", y="Count", text="Count", title="Summary Overview")
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        pass

st.markdown("---")
st.markdown("## 📑 Sheets")
tab_names = list(sheets.keys())
if not tab_names:
    st.info("Workbook has no sheets.")
    st.stop()

tabs = st.tabs(tab_names)
for idx, name in enumerate(tab_names):
    df = sheets[name]
    with tabs[idx]:
        st.subheader(name)
        if df is None or df.empty:
            st.info("Sheet is empty.")
            continue

        df_display = df.copy()
        if "Module" in df_display.columns:
            modules = sorted(df_display["Module"].dropna().astype(str).unique().tolist())
            sel_modules = st.multiselect(f"Filter {name} by Module", modules, default=[])
            if sel_modules:
                df_display = df_display[df_display["Module"].isin(sel_modules)]

        search = st.text_input(f"Search {name}", value="", key=f"search_{name}")
        if search:
            mask = pd.Series(False, index=df_display.index)
            for c in df_display.columns:
                mask |= df_display[c].astype(str).str.contains(search, case=False, na=False)
            df_display = df_display[mask]

        st.write(f"Showing up to {max_rows} rows — {len(df_display)} matched.")
        st.dataframe(df_display.head(int(max_rows)), use_container_width=True)

        if show_charts and "Tester comments" in df_display.columns:
            comments = df_display["Tester comments"].dropna().astype(str)
            exploded = comments.str.split(",").explode().str.strip()
            if not exploded.empty:
                top = exploded.value_counts().head(15).reset_index()
                top.columns = ["Comment", "Count"]
                fig = px.bar(top, x="Comment", y="Count", title="Top Tester Comments")
                st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.header("📤 Export")
export_sheet = st.selectbox("Select sheet to export", options=list(sheets.keys()))
if st.button("💾 Export filtered sheet"):
    out_df = sheets.get(export_sheet).copy()
    key = f"search_{export_sheet}"
    search = st.session_state.get(key, "")
    if search:
        mask = pd.Series(False, index=out_df.index)
        for c in out_df.columns:
            mask |= out_df[c].astype(str).str.contains(search, case=False, na=False)
        out_df = out_df[mask]
    towrite = io.BytesIO()
    with pd.ExcelWriter(towrite, engine="openpyxl") as writer:
        out_df.to_excel(writer, index=False, sheet_name=export_sheet)
    towrite.seek(0)
    st.download_button(
        label="⬇️ Download Filtered Excel",
        data=towrite.getvalue(),
        file_name=f"{export_sheet}_filtered.xlsx"
    )

st.markdown("---")
st.caption("Dashboard with integrated report generation — created by SAM WBS 🚀")
