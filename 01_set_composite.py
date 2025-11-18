import re

xml_file = r"..\..\..\..\Test\UnitTest\composites.xml"

new_values = {
    "Hard Check Point": "19CRG000005",
    "Release Level": "MS45",
    "Architecture revision": "224: Catalog_SW_V42_2_AM",
    "SW Tools Versions": "courage.umpire.6.21.0, CATCH_Plus_3.17.1",
}
# --- Update values ---
with open(xml_file, "r", encoding="utf-8") as f:
    content = f.read()

for key, new_val in new_values.items():
    pattern = rf'(<property\s+name\s*=\s*"{re.escape(key)}"[^>]*>)([^<]*)(</property>)'

    def repl(m):
        old_val = m.group(2).strip()
       #print(f"{key}: '{old_val}' -> '{new_val}'")
        return f"{m.group(1)}{new_val}{m.group(3)}"

    content, n = re.subn(pattern, repl, content)
    print(f"{key}: {n} occurrence(s) replaced\n")

with open(xml_file, "w", encoding="utf-8") as f:
    f.write(content)

# --- Verify updates robustly ---
with open(xml_file, "r", encoding="utf-8") as f:
    updated = f.read()

print("\nVerification results:")
for key, expected in new_values.items():
    # extract actual values from file
    pattern = rf'<property\s+name\s*=\s*"{re.escape(key)}"[^>]*>([^<]*)</property>'
    matches = re.findall(pattern, updated)
    if matches and all(val.strip() == expected for val in matches):
        print(f"✅ {key} updated correctly")
    else:
        print(f"❌ {key} NOT updated (found: {matches})")
