import os
import xml.etree.ElementTree as ET
import pandas as pd
from pathlib import Path
import glob

def find_failed_tests(xml_file):
    ns = {
        "result": "http://contiautomotive.com/courage/coxml_result",
        "junit": "http://contiautomotive.com/courage/junit"
    }

    failed_cases = []
    module_name_from_path = os.path.basename(os.path.dirname(xml_file))  # Parent folder name

    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()

        for testsuite in root.findall(".//junit:testsuite", ns):
            for testcase in testsuite.findall("junit:testcase", ns):
                assertions_failed = testcase.get("assertions_failed")
                if assertions_failed and int(assertions_failed) > 0:
                    failed_cases.append({
                        "Module": module_name_from_path,
                        "Test Name": testcase.get("name", "Unknown Test"),
                        "File": testcase.get("file", "Unknown File"),
                        "Line": testcase.get("line", "Unknown Line"),
                        "Suite": testcase.get("classname", "Unknown Suite"),
                        "Failed Assertions": int(assertions_failed),
                        "XML Path": xml_file
                    })
    except ET.ParseError as e:
        print(f"Error parsing {xml_file}: {e}")

    return failed_cases


def scan_all_modules(base_path):
    all_failed_cases = []
    missing_xml_modules = []

    for entry in os.scandir(base_path):
        if entry.is_dir():
            module_path = entry.path
            xml_path = os.path.join(module_path, "importToQualityCenter.xml")

            if os.path.isfile(xml_path):
                failed_cases = find_failed_tests(xml_path)
                all_failed_cases.extend(failed_cases)
            else:
                missing_xml_modules.append(os.path.basename(module_path))

    return all_failed_cases, missing_xml_modules


def list_test_folders(directory):
    """
    List all folders in the specified directory.
    Returns a list of folder names.
    """
    test_dir = Path(directory)
    folders = [f for f in test_dir.iterdir() if f.is_dir()]
    return [f.name for f in folders]


def list_c_files(directory):
    """
    List all .c files in the specified directory and its subdirectories.
    Returns a list of .c filenames with 'UnitTest_' prefix removed.
    """
    test_dir = Path(directory)
    c_files = list(test_dir.rglob('*.c'))
    
    # Return filenames with 'UnitTest_' prefix and .c extension removed
    return [f.stem[9:] if f.stem.startswith('UnitTest_') else f.stem 
            for f in c_files]


def compare_folders_and_tests(folders, test_files):
    """
    Compare folder names with test file names and find missing names.
    Comparison is case-insensitive.
    Returns a dictionary with comparison results.
    """
    # Convert to lowercase for case-insensitive comparison
    folder_lower = {f.lower(): f for f in folders}  # Store original case
    test_lower = {t.lower(): t for t in test_files}  # Store original case
    
    # Convert to sets of lowercase for comparison
    folder_set = set(folder_lower.keys())
    test_set = set(test_lower.keys())
    
    # Find missing in each set (in original case)
    missing_in_folders = [test_lower[t] for t in (test_set - folder_set)]
    missing_in_tests = [folder_lower[f] for f in (folder_set - test_set)]
    
    # Sort the results
    missing_in_folders.sort()
    missing_in_tests.sort()
    
    # Print comparison results
    print("\nComparison Results: Unit test Files")
    print("-" * 40)
    print(f"Total folders: {len(folders)}")
    print(f"Total test files: {len(test_files)}")
    
    return {
        'folders': folders,
        'test_files': test_files,
        'missing_in_folders': missing_in_folders,
        'missing_in_tests': missing_in_tests
    }

def compare_folders_and_srcs(folders, sources_files):
    """
    Compare folder names with source file names and find missing names.
    Comparison is case-insensitive.
    Returns a dictionary with comparison results.
    """
    # Convert to lowercase for case-insensitive comparison
    folder_lower = {f.lower(): f for f in folders}  # Store original case
    source_lower = {t.lower(): t for t in sources_files}  # Store original case
    
    # Convert to sets of lowercase for comparison
    folder_set = set(folder_lower.keys())
    source_set = set(source_lower.keys())
    
    # Find missing in each set (in original case)
    missing_in_folders = [source_lower[t] for t in (source_set - folder_set)]
    missing_in_tests = [folder_lower[f] for f in (folder_set - source_set)]
    
    # Sort the results
    missing_in_folders.sort()
    missing_in_tests.sort()
    
    # Print comparison results
    print("\nComparison Results: Source Files")
    print("-" * 40)
    print(f"Total folders: {len(folders)}")
    print(f"Total source files: {len(sources_files)}")
    
    return {
        'folders': folders,
        'test_files': sources_files,
        'missing_in_folders': missing_in_folders,
        'missing_in_tests': missing_in_tests
    }

def get_composite_names(xml_path):
    """
    Return a set of composite names in their ORIGINAL case.
    """
    composite_names = set()
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        for composite in root.findall('.//{http://contiautomotive.com/courage/coxml}composite'):
            name = composite.get('name')
            if name:
                composite_names.add(name.strip())  # KEEP ORIGINAL CASE
    except Exception:
        pass
    return composite_names

def normalize_name(name):
    return name.strip().lower()

def scan_logs_for_excel(project_root, composite_names=None):
    """
    Scan *.log files under UnitTest/** for the 'waiting for unfinished jobs' message.
    'Missing files in composite' decision is CASE-SENSITIVE against composite_names.
    """
    base_log_folder =  "UnitTest"
    composite_xml_path = os.path.join(project_root, "Test", "UnitTest", "composites.xml")
    print(f"\nFetching composites.xml from: {composite_xml_path}")
    print(f"File exists: {os.path.isfile(composite_xml_path)}")
    if composite_names is None:
        composite_names = get_composite_names(composite_xml_path)  # ORIGINAL CASE
    not_configured = []
    missing_in_composite = []

    for log_file in glob.glob(os.path.join(base_log_folder, "**", "*.log"), recursive=True):
        module_folder = os.path.basename(os.path.dirname(log_file))
        # CASE-SENSITIVE check vs composite names
        module_original = module_folder.strip()
        found_waiting = False
        try:
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "waiting for unfinished jobs" in line.lower():
                        found_waiting = True
                        break
        except Exception:
            continue

        if found_waiting:
            if module_original in composite_names:
                not_configured.append(module_folder)
            else:
                missing_in_composite.append(module_folder)
        else:
            if module_original not in composite_names:
                missing_in_composite.append(module_folder)

    # Remove duplicates and sort
    return sorted(list(set(not_configured))), sorted(list(set(missing_in_composite)))

def find_case_sensitive_mismatches(folders, composite_names):
    """
    Return modules where there is a case-insensitive match to a composite,
    but the exact case does NOT match. (Used only for 'Missing files in composite')
    - folders: list of folder names (original case)
    - composite_names: set of composite names (original case)
    """
    comp_by_lower = {c.strip().lower(): c.strip() for c in composite_names}
    mismatches = []
    for folder in folders:
        f = folder.strip()
        fl = f.lower()
        if fl in comp_by_lower and f != comp_by_lower[fl]:
            mismatches.append(folder)
    return sorted(set(mismatches))

def cross_reference_sheets(unknown_test_cases,
                           not_configured_modules,
                           missing_in_composite_modules,
                           missing_xml_modules,
                           case_sensitive_mismatch_modules=None):
    """
    Cross-reference Source File not exist sheet with Not Configured and Missing in Composite sheets.
    Also cross-reference missing_xml_modules with not_configured modules.
    Additionally, append 'Case case-sensitive' for case-sensitive mismatches in
    the 'Missing files in composite' sheet (and add rows if needed).
    """
    case_sensitive_mismatch_modules = case_sensitive_mismatch_modules or []

    # Create normalized lookup dictionaries (lowercase for case-insensitive matching)
    unknown_norm = {name.lower(): name for name in unknown_test_cases}
    missing_xml_norm = {name.lower(): name for name in missing_xml_modules}
    not_configured_norm_dict = {name.lower(): name for name in not_configured_modules}

    # -------- Not Configured sheet
    not_configured_data = []
    processed_missing_xml = set()

    for module in not_configured_modules:
        module_norm = module.lower()
        comments = []

        if module_norm in unknown_norm:
            comments.append("Source code missing UT files")
        if module_norm in missing_xml_norm:
            comments.append("Not Configured")
            processed_missing_xml.add(module_norm)

        not_configured_data.append({
            "Module": module,
            "Tester comments": ", ".join(comments) if comments else ""
        })

    for module in missing_xml_modules:
        module_norm = module.lower()
        if module_norm not in not_configured_norm_dict:
            comments = []
            if module_norm in unknown_norm:
                comments.append("Source code missing UT files")
            comments.append("Broken - Issue")
            not_configured_data.append({
                "Module": module,
                "Tester comments": ", ".join(comments)
            })

    # -------- Missing files in composite sheet
    missing_in_composite_data = []
    unknown_set = {n.lower() for n in unknown_test_cases}
    case_mismatch_set = {m.lower() for m in case_sensitive_mismatch_modules}
    mic_norm_set = set()

    for module in missing_in_composite_modules:
        module_norm = module.lower()
        mic_norm_set.add(module_norm)

        comments = []
        if module_norm in unknown_set:
            comments.append("Source code missing UT files")
        if module_norm in case_mismatch_set:
            comments.append("Case Insensitive")

        missing_in_composite_data.append({
            "Module": module,
            "Tester comments": ", ".join(comments) if comments else ""
        })

    # Add case-mismatch-only modules that weren't already included
    for module in case_sensitive_mismatch_modules:
        mn = module.lower()
        if mn not in mic_norm_set:
            missing_in_composite_data.append({
                "Module": module,
                "Tester comments": "Case Insensitive"
            })

    # -------- Source File not exist sheet (with ticks)
    unknown_test_data = []
    not_configured_norm = {m.lower() for m in not_configured_modules}
    missing_composite_norm = {m.lower() for m in missing_in_composite_modules} | case_mismatch_set

    for folder in unknown_test_cases:
        folder_norm = folder.lower()
        tick_marks = []
        if folder_norm in not_configured_norm:
            tick_marks.append("✓ Not Configured")
        if folder_norm in missing_composite_norm:
            tick_marks.append("✓ Missing in Composite")
        tester_comment = " | ".join(tick_marks) if tick_marks else ""
        unknown_test_data.append({
            "Folder (Source code missing UT files)": folder,
            "Tester comments": tester_comment
        })

    return (pd.DataFrame(not_configured_data),
            pd.DataFrame(missing_in_composite_data),
            pd.DataFrame(unknown_test_data))


if __name__ == "__main__":
    base_directory = "UnitTest"  # Output directory containing test results
    test_dir = r"..\..\..\..\Test\UnitTest"  # Source test directory
    src_dir = r"..\..\..\..\Src\Pbc"  # Source test directory
    
    # Configurable project root and output path
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    output_file = os.path.join(os.path.dirname(__file__), "test_report.xlsx")

    # Load composite names ONCE (original case)
    composite_xml_path = os.path.join(project_root, "Test", "UnitTest", "composites.xml")
    composite_names = get_composite_names(composite_xml_path)
    
    # Get folders and test files
    folders = list_test_folders(base_directory)
    test_files = list_c_files(test_dir)
    source_files = list_c_files(src_dir)
    
    # Get test results and comparison data
    failed, missing_xml_modules = scan_all_modules(base_directory)
    comparison = compare_folders_and_tests(folders, test_files)
    comparison_src = compare_folders_and_srcs(folders, source_files)

    # Case-sensitive scan of logs vs composites
    not_configured_logs, missing_in_composite_logs = scan_logs_for_excel(project_root, composite_names=composite_names)

    # Case-sensitive mismatches between folder names and composite names
    case_sensitive_mismatches = find_case_sensitive_mismatches(folders, composite_names)

    # Cross-reference the sheets (now includes case-sensitive mismatches)
    df_not_configured, df_missing_composite, df_unknown_tests = cross_reference_sheets(
        comparison_src['missing_in_tests'],
        not_configured_logs,
        missing_in_composite_logs,
        missing_xml_modules,
        case_sensitive_mismatch_modules=case_sensitive_mismatches
    )

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        # Sheet 1: Failed Test Cases
        if failed:
            df_failed = pd.DataFrame(failed, columns=[
                "Module", "Test Name", "File", "Line",
                "Suite", "Failed Assertions", "XML Path"
            ])
            df_failed.to_excel(writer, index=False, sheet_name="Failed Test Cases")
        else:
            pd.DataFrame(columns=[
                "Module", "Test Name", "File", "Line",
                "Suite", "Failed Assertions", "XML Path"
            ]).to_excel(writer, index=False, sheet_name="Failed Test Cases")

        # Sheet 2: Not Configured files (with cross-references)
        df_not_configured.to_excel(writer, sheet_name="Not Configured files", index=False)

        # Sheet 3: Missing files in composite (with cross-references + CASE comment)
        df_missing_composite.to_excel(writer, sheet_name="Missing files in composite", index=False)

        # Sheet 4: Test Files Without Folders (NO Tester comments here)
        if comparison['missing_in_folders']:
            df_missing_folders = pd.DataFrame(
                comparison['missing_in_folders'], 
                columns=["UnitTest File (DONE cmd missing files)"]
            )
            df_missing_folders.to_excel(writer, sheet_name="Not Executed Test Case", index=False)
            
        # Sheet 5: Source File not exist (with tick marks showing cross-references)
        df_unknown_tests.to_excel(writer, sheet_name="Source File not exist", index=False)
            
        # Sheet 6: Summary
        summary_data = {
            'Category': [
                'Total Test Case Executed',
                'Not Executed Test Case', 
                'Total .c UnitTest Files',
                'Source File not exist',
                'Failed Test Cases',
                'Not Configured files',
                'Missing files in composite'
            ],
            'Count': [
                len(comparison['folders']),
                len(comparison['missing_in_folders']),
                len(comparison['test_files']),
                len(comparison_src['missing_in_tests']),
                len(failed) if failed else 0,
                len(not_configured_logs),
                len(set(df_missing_composite["Module"])) if not df_missing_composite.empty else 0
            ]
        }
        df_summary = pd.DataFrame(summary_data)
        df_summary.to_excel(writer, sheet_name="Summary", index=False)
        print(df_summary)
        print(f"\nReport generated: {output_file}")
