import os
import shutil

# Root path where "Modules" exists
MODULES_DIR = r"Modules"
CODE_COVERAGE_DIR = r"Code_coverage"

# --- Step 1: Remove existing Code_coverage folder if present ---
if os.path.exists(CODE_COVERAGE_DIR):
    shutil.rmtree(CODE_COVERAGE_DIR)
    print(f"Removed old folder: {CODE_COVERAGE_DIR}")

# --- Step 2: Create fresh Code_coverage folder ---
os.makedirs(CODE_COVERAGE_DIR, exist_ok=True)

# --- Step 3: Traverse inside Modules ---
for module_folder in os.listdir(MODULES_DIR):
    module_folder_path = os.path.join(MODULES_DIR, module_folder)

    if os.path.isdir(module_folder_path):
        # Create corresponding folder in Code_coverage
        target_module_folder = os.path.join(CODE_COVERAGE_DIR, module_folder)
        os.makedirs(target_module_folder, exist_ok=True)

        for module_name in os.listdir(module_folder_path):
            module_name_path = os.path.join(module_folder_path, module_name, "DONE")
            zip_file = os.path.join(module_name_path, f"{module_name}.zip")

            if os.path.isfile(zip_file):
                # Copy zip file to Code_coverage/MODULE_FOLDER/
                target_zip = os.path.join(target_module_folder, f"{module_name}.zip")
                shutil.copy2(zip_file, target_zip)
                print(f"Copied: {zip_file} -> {target_zip}")

                # Rename zip file with given format
                new_name = f"BASE_PBC_MC_SW_Moduletest_{module_name}_TestReport_V45_19C.zip"
                new_file = os.path.join(target_module_folder, new_name)
                os.rename(target_zip, new_file)
                print(f"Renamed: {target_zip} -> {new_file}")
