# Open Issues Ledger

*Current open issues carried across refinement rounds:*
- [Round implementer_r1] Live human rendering and browser CSS appearance in an actual Chromium/Firefox window (only checked HTML/JS AST structure and endpoint contracts via TestClient).
- [Round implementer_r1] Real GPU VRAM allocation under actual Ollama multi-model hot-swapping under high concurrency (offline test environment used mock provider).
- [Round implementer_r1] End-to-end browser testing of Agent Studio typing debounce behavior and verifying live Ollama model swapping on GPU hardware.
- [Round reviewer_r1] Live browser CSS rendering and typography aesthetics were inspected via DOM string assertion rather than Selenium/Playwright headless screenshots.
- [Round reviewer_r2] Highly convoluted natural language sentences with multiple contradictory clauses (e.g., "Do not not write code, except when verifying the blueprint, unless you find an error") may default to FAST_GENERAL or DEEP_REASONER_CODER depending on clause parsing depth.
