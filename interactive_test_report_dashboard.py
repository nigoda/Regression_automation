import streamlit as st
import pandas as pd
import glob
import io
import os
import plotly.express as px
import subprocess
import sys
import re
import ast
import shutil
from pathlib import Path

st.set_page_config(page_title="UnitTest Report Dashboard", layout="wide")


# ------------------ Utilities / caching ------------------
@st.cache_data
def list_excel_files(search_paths):
    files = []
    for p in search_paths:
        try:
            files.extend(glob.glob(os.path.join(p, "*.xlsx")))
        except Exception:
            continue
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
    """Clear caches and rerun the Streamlit app."""
    try:
        st.cache_data.clear()
        if hasattr(st, "rerun"):
            st.rerun()
        else:
            st.experimental_rerun()
    except Exception as e:
        st.error(f"Failed to refresh the app: {e}")
        raise


def run_regression_script(script_path: str):
    """Launch Python script and return (success: bool, output: str)"""
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True, env=env)
        if result.returncode == 0:
            return True, result.stdout or "Script completed with no output."
        else:
            out = result.stdout or ""
            err = result.stderr or ""
            return False, (out + ("\n\nSTDERR:\n" + err if err else ""))
    except Exception as e:
        return False, str(e)


@st.cache_data
def load_rename_pattern_from_file(path: str):
    """Extract new_name pattern from code coverage script."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        pattern = r'new_name\s*=\s*f["\']([^"\']+)["\']'
        match = re.search(pattern, src)
        if match:
            return match.group(1)
    except Exception:
        pass
    return "BASE_PBC_MC_SW_Moduletest_{module_name}_TestReport_V42_19C.zip"


@st.cache_data
def load_set_composite_values_from_file(path: str):
    """Extract new_values dict from python file using AST."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        try:
            tree = ast.parse(src, filename=path)
            for node in tree.body:
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id == "new_values":
                            try:
                                val = ast.literal_eval(node.value)
                                if isinstance(val, dict):
                                    return {str(k): str(v) for k, v in val.items()}
                            except Exception:
                                pass
        except Exception:
            pass
        m = re.search(r"new_values\s*=\s*(\{[\s\S]*?\})", src)
        if m:
            candidate = m.group(1)
            try:
                val = ast.literal_eval(candidate)
                if isinstance(val, dict):
                    return {str(k): str(v) for k, v in val.items()}
            except Exception:
                pass
    except Exception:
        pass
    return {}


# ------------------ C Function Finder Class ------------------
class CFunctionFinder:
    def __init__(self):
        self.results = []
        self.current_directory = None
        self.status_data = {}

    def load_status_from_excel(self, excel_path):
        """Load status information from Excel file."""
        try:
            sheet_name = "Not Configured files"
            df = pd.read_excel(excel_path, sheet_name=sheet_name, engine='openpyxl')
            if df is None or df.shape[0] == 0:
                self.status_data = {}
                return True

            self.status_data = {}
            cols_lower = {c.lower(): c for c in df.columns}
            module_col = cols_lower.get('module')
            tester_comments_col = (cols_lower.get('tester comments') or 
                                  cols_lower.get('tester_comment') or 
                                  cols_lower.get('testercomments'))

            if module_col is None:
                return True

            for _, row in df.iterrows():
                module = str(row.get(module_col, "")).strip()
                tester_comments = ""
                if tester_comments_col:
                    tester_comments = str(row.get(tester_comments_col, "")).strip()

                if not module:
                    continue

                filename = module if module.lower().endswith('.c') else f"{module}.c"
                if tester_comments and 'not configured' in tester_comments.lower():
                    self.status_data[filename] = "Not Configured"

            return True
        except Exception as e:
            st.error(f"Error reading Excel file: {e}")
            return False

    def get_file_status(self, filename):
        """Return file status: 'Not Configured' or 'Configured'."""
        if filename in self.status_data:
            return self.status_data[filename]
        for key in self.status_data:
            if key.lower() == filename.lower():
                return self.status_data[key]
        return "Configured"

    def find_functions(self, directory, function_name=None):
        """Search for C function definitions in .c files."""
        self.results = []
        self.current_directory = directory

        function_pattern = re.compile(
            r'^([a-zA-Z_][a-zA-Z0-9_\s\*\(\)]*?)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^;{]*\)\s*\{',
            re.MULTILINE
        )

        for root, dirs, files in os.walk(directory):
            c_files = [f for f in files if f.endswith('.c')]
            for filename in c_files:
                filepath = os.path.join(root, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as fh:
                        content = fh.read()
                        for match in function_pattern.finditer(content):
                            return_type = match.group(1).strip()
                            func_name = match.group(2).strip()

                            if function_name and func_name.lower() != function_name.lower():
                                continue

                            line_num = content[:match.start()].count('\n') + 1
                            rel_path = os.path.relpath(filepath, directory)
                            status = self.get_file_status(filename)

                            self.results.append({
                                'function': func_name,
                                'return_type': return_type,
                                'file': filename,
                                'path': rel_path,
                                'full_path': filepath,
                                'line': line_num,
                                'Status': status
                            })
                except Exception as e:
                    st.warning(f"⚠️ Error reading {filepath}: {e}")

        return self.results


# ------------------ UI: View selector ------------------
with st.sidebar:
    st.header("⚙️ App Views")
    view = st.radio("Choose view", (
        "Report view", 
        "Set Composite", 
        "File Organization",
        "C Function Finder"
    ))
    
    if "last_view" not in st.session_state:
        st.session_state.last_view = view
    elif st.session_state.last_view != view:
        if view == "Set Composite":
            st.session_state.reload_from_file = True
        elif view == "File Organization":
            st.session_state.reload_file_org = True
        st.session_state.last_view = view


# ------------------ Report view ------------------
if view == "Report view":
    st.title("📊 UnitTest Report — Interactive Dashboard")
    st.markdown(
        "This dashboard reads the Excel report and shows interactive tables and charts.\n\n"
        "You can also run the **Regression Report Generator** directly from here."
    )

    with st.sidebar:
        st.header("⚙️ Data source & Actions")
        search_paths = [".", "/mnt/data", "./reports"]
        excel_files = list_excel_files(search_paths)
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
                    refresh_app()
                else:
                    st.error("❌ Report generation failed.")
                    st.text_area("Error Output", output, height=200)
            else:
                st.error(f"Script not found: {script_path}")

        max_rows = st.number_input("Max rows to show per table", min_value=10, max_value=10000, value=500, step=10)
        show_charts = st.checkbox("Show charts", value=True)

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
        workbook = None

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
    st.markdown("## 🔒 Sheets")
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


# ------------------ Set Composite view ------------------
elif view == "Set Composite":
    st.title("🔧 Set Composite")
    st.markdown("Use this page to preview and update the `new_values` used by the set composite script.")

    default_script_path = "01_set_composite.py"
    st.sidebar.header("Set Composite — Options")

    initial_vals = {}
    if os.path.exists(default_script_path):
        load_set_composite_values_from_file.clear()
        initial_vals = load_set_composite_values_from_file(default_script_path)

    if not initial_vals:
        st.info("No `new_values` dict could be read from the script. You can add keys below.")

    should_reload = (
        "composite_keys" not in st.session_state or 
        st.session_state.get("reload_from_file", False) or
        st.session_state.get("last_view") != "Set Composite"
    )
    
    if should_reload:
        st.session_state.composite_keys = list(initial_vals.keys()) if initial_vals else [
            "Hard Check Point", "Release Level", "Architecture revision", "SW Tools Versions"
        ]
        st.session_state.composite_vals = [initial_vals.get(k, "") for k in st.session_state.composite_keys]
        st.session_state.reload_from_file = False
        for i in range(len(st.session_state.composite_keys)):
            key = f"val_{i}"
            if key in st.session_state:
                del st.session_state[key]

    st.subheader("Configuration Values")
    st.markdown("Edit the values below that will be set in the composite:")
    
    for i, key in enumerate(st.session_state.composite_keys):
        value_for_display = st.session_state.composite_vals[i] if i < len(st.session_state.composite_vals) else ""
        col1, col2 = st.columns([1, 2])
        with col1:
            st.markdown(f"**{key}:**")
        with col2:
            new_value = st.text_input(f"Value for '{key}'", value=value_for_display, key=f"val_{i}", label_visibility="collapsed")
            if new_value != value_for_display:
                st.session_state.composite_vals[i] = new_value

    current_dict = {k: v for k, v in zip(st.session_state.composite_keys, st.session_state.composite_vals)}
    
    st.markdown("---")
    st.subheader("Preview of values to be set:")
    st.write(current_dict)

    st.markdown("---")
    st.write("Run Set Composite Script")
    st.write("The script will be updated with the values shown above and then executed.")
    
    persist_changes = st.checkbox("Save updated values to 01_set_composite.py permanently", value=True)

    if st.button("▶️ Run Set Composite"):
        script_path_to_run = default_script_path
        if not os.path.exists(script_path_to_run):
            st.error(f"Script not found: {script_path_to_run}")
        else:
            try:
                with open(script_path_to_run, "r", encoding="utf-8") as f:
                    orig = f.read()
            except Exception as e:
                st.error(f"Failed to read script: {e}")
                orig = None

            if orig is not None:
                replacement = "new_values = {\n"
                for k, v in current_dict.items():
                    safe_v = str(v).replace("\\", "\\\\").replace('"', '\\"')
                    replacement += f'    "{k}": "{safe_v}",\n'
                replacement += "}\n"

                pattern = r"new_values\s*=\s*\{[\s\S]*?\}\s*"
                if re.search(pattern, orig):
                    new_script = re.sub(pattern, replacement, orig)
                else:
                    new_script = orig + "\n\n# injected new_values for run\n" + replacement

                backup_path = None
                if not persist_changes:
                    backup_path = script_path_to_run + ".bak"
                    try:
                        shutil.copy2(script_path_to_run, backup_path)
                    except Exception as e:
                        st.warning(f"Could not create backup of the script: {e}. Proceeding with caution.")
                        backup_path = None

                wrote_ok = False
                try:
                    with open(script_path_to_run, "w", encoding="utf-8") as f:
                        f.write(new_script)
                    wrote_ok = True
                    if persist_changes:
                        st.info("✅ Updated values saved to 01_set_composite.py")
                        st.session_state.reload_from_file = True
                except Exception as e:
                    st.error(f"Failed to update the script: {e}")
                    wrote_ok = False

                if wrote_ok:
                    try:
                        with st.spinner("Running set composite script..."):
                            success, output = run_regression_script(script_path_to_run)
                        if success:
                            st.success("✅ Set Composite script executed successfully.")
                            st.text_area("Script Output", output, height=300)
                        else:
                            st.error("❌ Set Composite execution failed.")
                            st.text_area("Error Output", output, height=300)
                    finally:
                        if backup_path and os.path.exists(backup_path):
                            try:
                                shutil.copy2(backup_path, script_path_to_run)
                                os.remove(backup_path)
                                st.info("Original script restored from backup")
                            except Exception as e:
                                st.warning(f"Failed to restore original script from backup: {e}")
            else:
                st.error("Could not read the script; aborting run.")

    st.markdown("---")
    st.caption("The updated values will be saved to 01_set_composite.py in your working directory if 'Save permanently' is checked.")


# ------------------ File Organization view ------------------
elif view == "File Organization":
    st.title("📁 File Organization")
    st.markdown("Use this page to organize unit test files and create code coverage reports.")

    modules_script_path = "03_modules_creation.py"
    coverage_script_path = "04_code_coverage.py"

    st.sidebar.header("File Organization — Options")

    initial_pattern = ""
    if os.path.exists(coverage_script_path):
        load_rename_pattern_from_file.clear()
        initial_pattern = load_rename_pattern_from_file(coverage_script_path)

    should_reload_pattern = (
        "rename_pattern" not in st.session_state or 
        st.session_state.get("reload_file_org", False) or
        st.session_state.get("last_view") != "File Organization"
    )
    
    if should_reload_pattern:
        st.session_state.rename_pattern = initial_pattern
        st.session_state.reload_file_org = False
        if "rename_pattern_input" in st.session_state:
            del st.session_state["rename_pattern_input"]

    st.header("1️⃣ Create Module Structure")
    st.markdown("""
    This step organizes test folders from `UnitTest` directory into a structured `Modules` folder.
    - Reads folders with format `MODNAME_functionname`
    - Creates organized structure: `Modules/MODNAME/MODNAME_functionname/`
    """)

    if st.button("▶️ Run Modules Creation", key="run_modules"):
        if os.path.exists(modules_script_path):
            with st.spinner("Creating module structure... Please wait ⏳"):
                success, output = run_regression_script(modules_script_path)
            if success:
                st.success("✅ Module structure created successfully.")
                st.text_area("Script Output", output, height=200, key="modules_output")
            else:
                st.error("❌ Module creation failed.")
                st.text_area("Error Output", output, height=200, key="modules_error")
        else:
            st.error(f"Script not found: {modules_script_path}")

    st.markdown("---")

    st.header("2️⃣ Generate Code Coverage Reports")
    st.markdown("""
    This step extracts zip files from the module structure and renames them according to a specified pattern.
    - Looks for zip files in `Modules/MODULE/MODULE_NAME/DONE/`
    - Copies and renames them to `Code_coverage/MODULE/` folder
    """)

    st.subheader("Configure Rename Pattern")
    st.markdown("Specify the naming pattern for the renamed zip files. Use `{module_name}` as a placeholder.")

    rename_pattern = st.text_input(
        "Rename Pattern",
        value=st.session_state.rename_pattern,
        key="rename_pattern_input",
        help="Use {module_name} as placeholder for the module name in the pattern"
    )
    
    if rename_pattern != st.session_state.rename_pattern:
        st.session_state.rename_pattern = rename_pattern

    st.markdown("**Preview Example:**")
    example_module = "PAC_Action"
    preview_name = rename_pattern.replace("{module_name}", example_module)
    st.code(preview_name, language=None)

    persist_pattern = st.checkbox("Save updated pattern to 04_code_coverage.py permanently", value=True)

    if st.button("▶️ Run Code Coverage", key="run_coverage"):
        if not os.path.exists(coverage_script_path):
            st.error(f"Script not found: {coverage_script_path}")
        else:
            try:
                with open(coverage_script_path, "r", encoding="utf-8") as f:
                    orig = f.read()
            except Exception as e:
                st.error(f"Failed to read script: {e}")
                orig = None

            if orig is not None:
                replacement = r'\1new_name = f"' + rename_pattern + '"'
                pattern_regex = r'(\s*)new_name\s*=\s*f["\']([^"\']+)["\']'
                if re.search(pattern_regex, orig):
                    new_script = re.sub(pattern_regex, replacement, orig)
                else:
                    st.error("Could not find the new_name pattern in the script. Please check the script format.")
                    new_script = None

                if new_script:
                    backup_path = None
                    if not persist_pattern:
                        backup_path = coverage_script_path + ".bak"
                        try:
                            shutil.copy2(coverage_script_path, backup_path)
                        except Exception as e:
                            st.warning(f"Could not create backup of the script: {e}. Proceeding with caution.")
                            backup_path = None

                    wrote_ok = False
                    try:
                        with open(coverage_script_path, "w", encoding="utf-8") as f:
                            f.write(new_script)
                        wrote_ok = True
                        if persist_pattern:
                            st.info("✅ Updated pattern saved to 04_code_coverage.py")
                            st.session_state.reload_file_org = True
                    except Exception as e:
                        st.error(f"Failed to update the script: {e}")
                        wrote_ok = False

                    if wrote_ok:
                        try:
                            with st.spinner("Generating code coverage reports... Please wait ⏳"):
                                success, output = run_regression_script(coverage_script_path)
                            if success:
                                st.success("✅ Code coverage reports generated successfully.")
                                st.text_area("Script Output", output, height=10, key="coverage_output")
                            else:
                                st.error("❌ Code coverage generation failed.")
                                st.text_area("Error Output", output, height=10, key="coverage_error")
                        finally:
                            if backup_path and os.path.exists(backup_path):
                                try:
                                    shutil.copy2(backup_path, coverage_script_path)
                                    os.remove(backup_path)
                                    st.info("Original script restored from backup")
                                except Exception as e:
                                    st.warning(f"Failed to restore original script from backup: {e}")
            else:
                st.error("Could not read the script; aborting run.")

    st.markdown("---")
    st.caption("File organization tools — Streamline your test file management 🚀")


# ------------------ C Function Finder view ------------------
elif view == "C Function Finder":
    # Custom CSS
    st.markdown("""
        <style>
        .status-configured { color: #10b981; font-weight: bold; }
        .status-not-configured { color: #ef4444; font-weight: bold; }
        .func-pill {
            background-color: #667eea; color: white; padding: 5px 12px;
            border-radius: 15px; margin: 3px; display: inline-block; font-size: 14px;
        }
        </style>
    """, unsafe_allow_html=True)

    # Initialize session state
    if 'finder' not in st.session_state:
        st.session_state.finder = CFunctionFinder()
    if 'results' not in st.session_state:
        st.session_state.results = []
    if 'scanned' not in st.session_state:
        st.session_state.scanned = False
    if 'loaded_excel' not in st.session_state:
        st.session_state.loaded_excel = None
    if 'view_mode' not in st.session_state:
        st.session_state.view_mode = "📋 List View"

    # Header
    st.title("🔍 C Function Finder Dashboard")
    st.markdown("**Search, analyze, and explore C function definitions** - Display proper results only for executed builds.")

    # Sidebar Configuration
    with st.sidebar:
        st.header("⚙️ Configuration")

        # Excel file path for status
        st.subheader("📊 Status Configuration")
        excel_path = st.text_input(
            "📁 Excel File Path (Update 'Not Configured files' sheet before uploading.. )",
            value="test_report.xlsx",
            help="Path to the Excel file containing status information",
            key="excel_path_input"
        )

        # Manual load button
        if st.button("📥 Load Status from Excel"):
            if os.path.isfile(excel_path):
                ok = st.session_state.finder.load_status_from_excel(excel_path)
                if ok:
                    st.session_state.loaded_excel = excel_path
                    st.success(f"✅ Loaded status for {len(st.session_state.finder.status_data)} files!")
                else:
                    st.error("❌ Failed to load Excel.")
            else:
                st.error("❌ Excel file not found!")

        st.divider()

        # Directory Input
        default_path = r"..\..\..\..\Src\Pbc"
        directory = st.text_input(
            "📂 Directory Path",
            value=default_path,
            help="Enter the path to scan for C files",
            key="directory_path_input"
        )

        if directory:
            try:
                abs_path = os.path.abspath(directory)
                st.info(f"📍 **Resolved Path:**\n`{abs_path}`")
                if os.path.isdir(abs_path):
                    st.success("✅ Directory exists")
                else:
                    st.error("❌ Directory not found")
            except Exception as e:
                st.error(f"❌ Error resolving path: {e}")

        specific_function = st.text_input(
            "🎯 Specific Function (optional)",
            value="",
            help="Leave empty to find all functions",
            key="specific_function_input"
        )

        scan_button = st.button("🔄 Scan Directory", type="primary")

        st.divider()

        # View Options
        st.subheader("📊 View Options")
        view_mode = st.radio(
            "Select View",
            ["📋 List View", "📁 By File", "📈 Statistics"],
            index=["📋 List View", "📁 By File", "📈 Statistics"].index(st.session_state.view_mode),
            label_visibility="collapsed",
            key="view_mode_radio"
        )
        st.session_state.view_mode = view_mode

        st.divider()

        # Export Options
        st.subheader("💾 Export")
        if st.session_state.results:
            export_data = "\n".join([
                f"{idx+1}. {r['function']}()\n"
                f"   Return Type: {r['return_type']}\n"
                f"   File: {r['file']}\n"
                f"   Location: {r['path']}\n"
                f"   Line: {r['line']}\n"
                for idx, r in enumerate(st.session_state.results)
            ])

            st.download_button(
                label="📥 Download Results",
                data=export_data,
                file_name="function_results.txt",
                mime="text/plain"
            )

    # Auto-load Excel and auto-scan logic
    excel_exists = os.path.isfile(excel_path)
    directory_exists = os.path.isdir(directory) if directory else False

    # Auto-load Excel when valid file path is provided
    if excel_exists and st.session_state.loaded_excel != excel_path:
        ok = st.session_state.finder.load_status_from_excel(excel_path)
        if ok:
            st.session_state.loaded_excel = excel_path
            st.success(f"✅ Auto-loaded status for {len(st.session_state.finder.status_data)} files from '{excel_path}'")

    # Auto-scan directory after Excel load
    should_auto_scan = False
    if st.session_state.loaded_excel == excel_path and directory_exists:
        if (not st.session_state.scanned) or (st.session_state.finder.current_directory != os.path.abspath(directory)) or scan_button:
            should_auto_scan = True

    if should_auto_scan:
        with st.spinner("Auto-scanning directory with loaded status..."):
            func_name = specific_function.strip() if specific_function.strip() else None
            try:
                results = st.session_state.finder.find_functions(directory, func_name)
                st.session_state.results = results
                st.session_state.scanned = True
                st.success(f"✅ Auto-scanned {len(results)} functions in '{directory}'")
            except Exception as e:
                st.error(f"❌ Auto-scan failed: {e}")

    # Manual scan fallback
    if scan_button and not should_auto_scan:
        if os.path.isdir(directory):
            with st.spinner("Scanning directory..."):
                func_name = specific_function.strip() if specific_function.strip() else None
                results = st.session_state.finder.find_functions(directory, func_name)
                st.session_state.results = results
                st.session_state.scanned = True
                st.success(f"✅ Found {len(results)} functions!")
        else:
            st.error("❌ Invalid directory path!")

    # Main Content Area
    if not st.session_state.scanned or not st.session_state.results:
        st.info("👈 Configure settings in the sidebar and click 'Scan Directory' to get started!")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Functions", "0")
        with col2:
            st.metric("Total Files", "0")
        with col3:
            st.metric("Return Types", "0")
    else:
        results = st.session_state.results
        # Ensure Status exists on each entry
        for r in results:
            if 'Status' not in r and 'status' in r:
                r['Status'] = r.pop('status')
            elif 'Status' not in r:
                r['Status'] = "Configured"

        df = pd.DataFrame(results)

        total_functions = len(results)
        total_files = df['file'].nunique() if 'file' in df.columns else 0
        total_return_types = df['return_type'].nunique() if 'return_type' in df.columns else 0

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📊 Total Functions", total_functions)
        with col2:
            st.metric("📄 Total Files", total_files)
        with col3:
            st.metric("🏷️ Return Types", total_return_types)

        st.divider()

        # Search and Filter
        col1, col2 = st.columns([2, 1])
        with col1:
            search_query = st.text_input("🔎 Search functions or files", "")
        with col2:
            return_types = ["All"] + (sorted(df['return_type'].unique().tolist()) if 'return_type' in df.columns else [])
            filter_type = st.selectbox("🎯 Filter by Return Type", return_types)

        # Apply filters
        filtered_df = df.copy()
        if search_query:
            mask = pd.Series([False] * len(filtered_df))
            if 'function' in filtered_df.columns:
                mask = mask | filtered_df['function'].str.contains(search_query, case=False, na=False)
            if 'file' in filtered_df.columns:
                mask = mask | filtered_df['file'].str.contains(search_query, case=False, na=False)
            filtered_df = filtered_df[mask]
        if filter_type != "All" and 'return_type' in filtered_df.columns:
            filtered_df = filtered_df[filtered_df['return_type'] == filter_type]

        st.info(f"Showing {len(filtered_df)} of {total_functions} functions")

        # Display based on view mode
        if view_mode == "📋 List View":
            st.subheader("📋 Function List")

            for idx, row in filtered_df.iterrows():
                func_display = row.get('function', 'unknown')
                file_display = row.get('file', 'unknown')
                line_display = row.get('line', '-')
                return_type = row.get('return_type', '')
                path = row.get('path', '')
                status = row.get('Status', 'Configured')

                expander_title = f"🔹 {func_display}() — {file_display}:{line_display}"

                with st.expander(expander_title, expanded=False):
                    if str(status).strip().lower() == "not configured":
                        status_badge = "<span class='status-not-configured'>Not Configured</span>"
                    else:
                        status_badge = "<span class='status-configured'>Configured</span>"

                    colA, colB = st.columns(2)
                    with colA:
                        st.write(f"**Return Type:** `{return_type}`")
                        st.write(f"**File:** `{file_display}`")
                    with colB:
                        st.write(f"**Line:** `{line_display}`")
                        st.write(f"**Path:** `{path}`")

                    st.markdown(f"**Status:** {status_badge}", unsafe_allow_html=True)

                    if 'full_path' in row:
                        st.code(f"Full Path: {row['full_path']}", language="bash")

        elif view_mode == "📁 By File":
            st.subheader("📁 Functions Grouped by File")

            if 'file' in filtered_df.columns:
                grouped = filtered_df.groupby('file')
            else:
                grouped = []

            for file_name, group in grouped:
                expander_title = f"📄 {file_name} ({len(group)} functions)"

                with st.expander(expander_title, expanded=False):
                    file_path = group.iloc[0].get('path', '')
                    file_status = group.iloc[0].get('Status', 'Configured')

                    if str(file_status).strip().lower() == "not configured":
                        status_badge = "<span class='status-not-configured'>Not Configured</span>"
                    else:
                        status_badge = "<span class='status-configured'>Configured</span>"

                    st.markdown(f"**Path:** `{file_path}`")
                    st.markdown(f"**Status:** {status_badge}", unsafe_allow_html=True)
                    st.write("**Functions:**")

                    functions_list = group['function'].tolist()
                    pills_html = " ".join([f'<span class="func-pill">{func}()</span>' for func in functions_list])
                    st.markdown(pills_html, unsafe_allow_html=True)

                    display_cols = [c for c in ['function', 'return_type', 'line', 'Status'] if c in group.columns]
                    if display_cols:
                        st.dataframe(group[display_cols], use_container_width=True, hide_index=True)

        else:  # Statistics View
            st.subheader("📈 Statistics & Analytics")

            # Return Type Distribution
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("### 📊 Functions by Return Type")
                if 'return_type' in df.columns:
                    return_type_counts = df['return_type'].value_counts()
                else:
                    return_type_counts = pd.Series([], dtype=int)

                try:
                    fig_bar = px.bar(
                        x=return_type_counts.index,
                        y=return_type_counts.values,
                        labels={'x': 'Return Type', 'y': 'Count'},
                        color=return_type_counts.values,
                        color_continuous_scale='viridis'
                    )
                    fig_bar.update_layout(showlegend=False, height=400, xaxis_title="Return Type", yaxis_title="Count")
                    st.plotly_chart(fig_bar, use_container_width=True)
                except Exception:
                    st.write(return_type_counts)

            with col2:
                st.markdown("### 🥧 Return Type Distribution")
                if 'return_type' in df.columns and not df['return_type'].empty:
                    try:
                        fig_pie = px.pie(values=return_type_counts.values, names=return_type_counts.index, hole=0.4)
                        fig_pie.update_layout(height=400)
                        st.plotly_chart(fig_pie, use_container_width=True)
                    except Exception:
                        st.write("No chart library available.")
                else:
                    st.info("No return type data to show.")

            st.markdown("### 📄 Top Files by Function Count")
            if 'file' in df.columns:
                file_counts = df['file'].value_counts().head(10)
            else:
                file_counts = pd.Series([], dtype=int)

            if not file_counts.empty:
                try:
                    fig_top_files = px.bar(
                        x=file_counts.values,
                        y=file_counts.index,
                        orientation='h',
                        labels={'x': 'Number of Functions', 'y': 'File'},
                        color=file_counts.values,
                        color_continuous_scale='blues'
                    )
                    fig_top_files.update_layout(showlegend=False, height=400, yaxis={'categoryorder': 'total ascending'})
                    st.plotly_chart(fig_top_files, use_container_width=True)
                except Exception:
                    st.write(file_counts)

            st.markdown("### 📋 Return Type Statistics")
            if 'return_type' in df.columns:
                return_type_counts = df['return_type'].value_counts()
                stats_df = pd.DataFrame({
                    'Return Type': return_type_counts.index,
                    'Count': return_type_counts.values,
                    'Percentage': (return_type_counts.values / total_functions * 100).round(2)
                })
                stats_df['Percentage'] = stats_df['Percentage'].astype(str) + '%'
                st.dataframe(stats_df, use_container_width=True, hide_index=True)
            else:
                st.info("No return type statistics available.")

    # Footer
    st.divider()
    st.markdown("""
        <div style='text-align: center; color: #666;'>
            <p>🔍 C Function Finder Dashboard | Built with Streamlit</p>
        </div>
    """, unsafe_allow_html=True)