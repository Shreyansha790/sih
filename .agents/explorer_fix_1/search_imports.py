import glob
import re

print("Scanning all test scripts for sandboxed code snippets...")
for path in sorted(glob.glob("tests/**/*.py", recursive=True)):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Find all multiline strings or execute calls
    for match in re.finditer(r'"""(.*?)"""', content, re.DOTALL):
        snippet = match.group(1)
        if "import " in snippet or "from " in snippet:
            lines = [l.strip() for l in snippet.splitlines() if l.strip().startswith(("import ", "from "))]
            if lines:
                print(f"{path}:")
                for l in lines:
                    print(f"    {l}")
