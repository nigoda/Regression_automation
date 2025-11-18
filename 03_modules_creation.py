import os
import shutil

def main():
    # Base path where this script is located
    base_path = os.path.dirname(os.path.abspath(__file__))

    # Path to UnitTest folder (where PMC_* folders are located)
    unittest_path = os.path.join(base_path, "UnitTest")

    # Path to new Modules folder
    modules_path = os.path.join(base_path, "Modules")

    # print(f"📂 UnitTest path: {unittest_path}")
    # print(f"📂 Modules path: {modules_path}")

    # Remove old Modules folder if it exists
    if os.path.exists(modules_path):
        # print("⚠️ Removing old 'Modules' folder...")
        shutil.rmtree(modules_path)

    # Create fresh Modules folder
    os.makedirs(modules_path, exist_ok=True)

    # Loop through all items in UnitTest
    for item in os.listdir(unittest_path):
        item_path = os.path.join(unittest_path, item)

        # Process only directories with MODNAME_functionname format
        if os.path.isdir(item_path) and "_" in item:
            modname = item.split("_")[0]  # Get MODNAME

            # Create destination path: Modules/MODNAME/
            dest_mod_folder = os.path.join(modules_path, modname)
            os.makedirs(dest_mod_folder, exist_ok=True)

            # Destination for copied folder
            dest_path = os.path.join(dest_mod_folder, item)

            # Copy folder
            # print(f"➡️ Copying {item} -> {dest_path}")
            shutil.copytree(item_path, dest_path)

    print("Reorganization complete! Check the 'Modules' folder.")

if __name__ == "__main__":
    main()
