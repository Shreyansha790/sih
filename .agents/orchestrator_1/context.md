# Project Context & Environment

## Target System
- OS: Windows (x64)
- Shell: PowerShell
- Working Directory: C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih
- Integrity Mode: Development (Strict Sovereign Requirements)

## Key Technical Specifications
- Pure local execution, no cloud APIs or external telemetry
- High modularity: clean API separation between Gateway, Orchestrator, RAG, Sandbox, Monitor, and UI
- Full mock local offline provider for automated testing and deterministic evaluation without requiring huge external model downloads during CI/tests
- Integration with real open-weight model endpoints when present (vLLM, Ollama, llama.cpp, HuggingFace)
- Exact provenance tracking down to document chunks, page numbers, line ranges
- Zero-LLM avoidance engine with rule-based / AST deterministic handlers
- Real document generation (.docx, .xlsx) producing valid binary office documents
