# Dispatch: Survey Explorer 2 (R3 & R4 Focus)

## Objective
Analyze ORIGINAL_REQUEST.md, system capabilities, and technical architecture for:
- R3: Local RAG & Multimodal Pipeline (hybrid dense+BM25 sparse retrieval, layout-aware PDF extraction, local OCR/vision processing for scans/diagrams, strict chunk provenance citation).
- R4: Sandboxed Tools & Real Deliverables Generation (isolated Python code execution sandbox with non-root/restricted constraints, timeout, stdout/stderr capture, deterministic document generation producing real .docx, .xlsx, code artifacts).

## Scope Boundaries
Read-only investigation and architectural mapping. Do NOT write production source code.

## Requirements
Produce a comprehensive architectural analysis and feature breakdown in your working directory `analysis.md` and complete handoff in `handoff.md`.
Include:
- Ingestion, indexing, and hybrid retrieval architecture
- Layout-aware PDF and scanned image processing strategy (pure local offline / mockable)
- Chunk provenance data structure linking chunks to final document notes
- Sandbox isolation architecture, process management, timeout & error repair loop
- Deterministic document generation specs (.docx approval notes, .xlsx spreadsheets)
