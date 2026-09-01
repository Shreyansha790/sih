"""
Context Pruning Engine for Sovereign AI Workbench.
Strips boilerplate, disclaimers, repeated headers, and AST code comments while preserving logic.
"""

import ast
import re
from typing import List, Optional, Tuple

from sovereign_workbench.common.schemas import PrunedContext, TaskType


# Recurring document boilerplates, disclaimers, and noise patterns
DISCLAIMER_PATTERNS = [
    r"Confidentiality Notice:(?:(?!\n\s*\n)[\s\S])*?(?:strictly prohibited|delete this message)[^\n]*",
    r"Disclaimer:(?:(?!\n\s*\n)[\s\S])*?(?:express or implied|without warranty)[^\n]*",
    r"Copyright\s+(?:\(c\)|©)?\s*\d{4}[\w\s,.]+(?:All rights reserved|Proprietary)\.?",
    r"Page\s+\d+\s+of\s+\d+",
    r"Document Classification:\s*[^\n]*",
    r"Printed on:\s*\d{4}-\d{2}-\d{2}[^\n]*",
    r"---{3,}",
]


class ContextPruner:
    """Intelligent context pruning engine reducing token footprint without loss of semantics."""

    def __init__(self):
        self.disclaimer_regexes = [re.compile(p, re.IGNORECASE) for p in DISCLAIMER_PATTERNS]

    def prune(self, text: str, task_type: Optional[TaskType] = None) -> PrunedContext:
        """Prunes document bloat, disclaimers, excess whitespace, and AST code comments."""
        if not text or not text.strip():
            return PrunedContext(
                original_text=text,
                pruned_text="",
                original_token_count=0,
                pruned_token_count=0,
                reduction_ratio=0.0,
                removed_patterns=[],
            )

        original_tokens = self._estimate_tokens(text)
        removed_patterns: List[str] = []
        current_text = text

        # 1. Prune Boilerplate & Disclaimers
        for reg in self.disclaimer_regexes:
            matches = reg.findall(current_text)
            if matches:
                removed_patterns.append(f"Boilerplate pattern: {reg.pattern[:40]}...")
                current_text = reg.sub("", current_text)

        # 2. Prune Code Comments if task is code-related or contains Python code
        if self._contains_python_code(current_text):
            code_pruned, had_comments = self._prune_python_code_comments(current_text)
            if had_comments:
                removed_patterns.append("Inline Python comments stripped via AST/Regex")
                current_text = code_pruned

        # 3. Clean consecutive blank lines and trailing whitespaces
        cleaned_lines = []
        consecutive_empty = 0
        for line in current_text.splitlines():
            stripped = line.rstrip()
            if not stripped:
                consecutive_empty += 1
                if consecutive_empty <= 1:
                    cleaned_lines.append("")
            else:
                consecutive_empty = 0
                cleaned_lines.append(stripped)

        pruned_text = "\n".join(cleaned_lines).strip()
        pruned_tokens = self._estimate_tokens(pruned_text)

        reduction = round(
            max(0.0, (original_tokens - pruned_tokens) / original_tokens) if original_tokens > 0 else 0.0,
            4,
        )

        return PrunedContext(
            original_text=text,
            pruned_text=pruned_text,
            original_token_count=original_tokens,
            pruned_token_count=pruned_tokens,
            reduction_ratio=reduction,
            removed_patterns=removed_patterns,
        )

    def _contains_python_code(self, text: str) -> bool:
        """Checks if text contains Python code blocks or definitions."""
        if "```python" in text or "```py" in text:
            return True
        return bool(re.search(r"^(?:def\s+\w+\(|class\s+\w+|import\s+\w+)", text, re.MULTILINE))

    def _prune_python_code_comments(self, text: str) -> Tuple[str, bool]:
        """Strips inline comments from code blocks while preserving docstrings."""
        had_comments = False

        # Pattern to replace code inside markdown code blocks or whole text
        def strip_comments_from_block(code_block: str) -> str:
            nonlocal had_comments
            lines = []
            for line in code_block.splitlines():
                # Avoid stripping docstrings or shebangs
                if line.strip().startswith("#!"):
                    lines.append(line)
                    continue
                # If pure comment line
                if re.match(r"^\s*#", line):
                    had_comments = True
                    continue
                # If trailing inline comment (ensure not inside string)
                if "#" in line and not ('"' in line or "'" in line):
                    line_no_comment = re.sub(r"\s*#[^\"']*$", "", line)
                    if line_no_comment != line:
                        had_comments = True
                    lines.append(line_no_comment)
                else:
                    lines.append(line)
            return "\n".join(lines)

        # If inside markdown blocks
        if "```" in text:
            def replace_block(match):
                code = match.group(2)
                header = match.group(1)
                stripped = strip_comments_from_block(code)
                return f"{header}\n{stripped}\n```"

            return re.sub(r"(```(?:python|py)?)([\s\S]*?)```", replace_block, text), had_comments

        return strip_comments_from_block(text), had_comments

    def _estimate_tokens(self, text: str) -> int:
        if not text:
            return 0
        words = text.split()
        punctuation_count = len(re.findall(r"[{}\[\](),.:;!?<>/\\|#=+\-*^%$@~`]", text))
        return max(1, int(len(words) * 1.25 + punctuation_count * 0.4))
