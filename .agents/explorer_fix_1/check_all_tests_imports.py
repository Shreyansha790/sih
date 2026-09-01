import glob
import re

print("Checking for sys imports in sandbox tests...")
for path in sorted(glob.glob("tests/**/*.py", recursive=True)):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    # Find occurrences of 'import sys' or 'from sys' inside multiline strings
    for m in re.finditer(r'("""|\'\'\')(.*?)(\1)', content, re.DOTALL):
        text = m.group(2)
        if "import sys" in text or "from sys" in text:
            print(f"Found in {path}:")
            for line in text.splitlines():
                if "sys" in line:
                    print(f"  {line.strip()}")
