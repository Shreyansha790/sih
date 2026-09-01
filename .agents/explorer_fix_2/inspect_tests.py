import glob
import re

for f in sorted(glob.glob('tests/**/*.py', recursive=True)):
    with open(f, 'r', encoding='utf-8') as fp:
        content = fp.read()
    if 'ASTSecurityInspector' in content or 'SandboxExecutor' in content:
        print('==============================')
        print('FILE:', f)
        for match in re.finditer(r'"""(.*?)"""', content, re.DOTALL):
            txt = match.group(1).strip()
            if 'import' in txt or 'os' in txt or 'sys' in txt:
                print('--- SNIPPET ---')
                print(txt)
