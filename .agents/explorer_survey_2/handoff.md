# Handoff Report: Survey Explorer 2 (R3 & R4 Focus)

## 1. Observation
- **Original Request & Constraints**:
  - `ORIGINAL_REQUEST.md:21-29`: Defined Requirement R3 (Local RAG & Multimodal Pipeline: local ingestion and hybrid retrieval with dense embedding + BM25 sparse search, layout-aware PDF extraction, local OCR/vision for scans/drawings, strict chunk provenance citations) and Requirement R4 (Sandboxed Tools & Real Deliverables Generation: isolated Python execution sandbox with non-root/restricted constraints, timeout enforcement, stdout/stderr capture, deterministic document generation for `.docx` approval notes and `.xlsx` workbooks).
  - `ORIGINAL_REQUEST.md:41-45`: Defined acceptance criteria including end-to-end multi-step task execution (synthetic scanned inspection report + SOP -> analysis -> valid `.docx` approval note created), sandbox coding task with automated single-pass repair on failure, and local RAG retrieval with exact chunk provenance.
- **Environment Tooling & Installed Libraries**:
  - Python version: `Python 3.11.9` (`run_command` verified).
  - Node.js version: `v24.15.0` (`run_command` verified).
  - Installed packages (`pip list` output): `pypdf 6.14.2`, `xlsxwriter 3.2.9`, `pandas 2.3.1`, `numpy 2.3.1`, `scikit-learn 1.7.1`, `scipy 1.16.1`, `pillow 11.3.0`, `fastapi 0.136.0`, `uvicorn 0.44.0`, `pydantic 2.13.3`, `psutil 7.0.0`, `pywin32 310`, `lxml 6.1.1`.
  - `python-docx` was absent in base environment, demonstrating the necessity of providing both a native pure-Python OpenXML `.docx` generator and an optional `python-docx` bridge to guarantee zero-dependency execution.
- **Artifacts Produced**:
  - `analysis.md`: Detailed architectural design, mathematical models (BM25, RRF fusion), security AST visitor, sandbox controller, `.docx`/`.xlsx` schemas, and Pydantic API data contracts.

## 2. Logic Chain
1. **Air-Gapped Sovereign Invariant**: Because the workbench operates in an air-gapped environment with 0 external network egress, all retrieval and document processing must execute locally without cloud APIs (e.g. OpenAI/Anthropic/Pinecone/AWS Textract).
2. **Hybrid RAG Precision**: Engineering SOPs require exact keyword matching (for clause IDs like `Clause 4.2.1` and tolerance codes like `NDT-702`) alongside conceptual matching (e.g., "high temperature tolerance"). Therefore, a hybrid retrieval engine combining BM25Okapi sparse scoring with dense vector embeddings (using Reciprocal Rank Fusion, $k=60$) was designed to guarantee both lexical and semantic precision.
3. **Exact Provenance Traceability**: To prevent hallucination and support regulatory auditing, each chunk is assigned a deterministic ID (`DOC_{hash[:8]}_P{page}_C{index}`) with character offsets and hierarchical section breadcrumbs. The `.docx` and `.xlsx` generators directly incorporate these citations (`[Doc: <name>, Sec: <section>, P.<page>, Chunk: <id>]`) into findings tables and provenance sheets.
4. **Multimodal Intelligence & Mockability**: Layout-aware PDF extraction uses `pypdf` with bounding coordinate tracking, while scanned inspection reports use Pillow/NumPy preprocessing with a local vision model/OCR. A synthetic report generator and mock OCR provider ensure automated test suites pass without GPU/Tesseract dependencies.
5. **Execution Sandboxing & Single-Pass Repair**: Untrusted generated code must not breach host security. An AST security visitor blocks dangerous modules (`subprocess`, `socket`, `ctypes`, `os.system`, `eval`, `__import__`). The sandbox executes in isolated temporary directories with environment variable scrubbing, 10-second timeout, and 512MB RAM limits (via Win32 Job Objects on Windows and `rlimit` on POSIX). When runtime errors occur, a diagnostic parser extracts the traceback and line numbers for a single-pass automatic repair loop before re-execution.
6. **Real Deliverables Integrity**: The system generates binary, non-corrupted `.docx` approval notes (with agency headers, metadata, findings tables, and status badges) and `.xlsx` multi-sheet workbooks (with summary KPIs, dynamic Excel formulas `=IF(...)`, conditional formatting, and provenance sheets) using `xlsxwriter` and native OpenXML structures.

## 3. Caveats
- GPU acceleration for dense embeddings / local vision models is hardware-dependent; the architecture includes pure-Python/CPU fallbacks and deterministic test mocks to guarantee 100% functionality on any standard CPU machine.
- Windows Job Objects require administrative privileges for certain advanced security token restrictions; standard memory/process limits and ephemeral directory isolation are utilized for maximum compatibility.

## 4. Conclusion
The technical architecture and specifications for Requirements R3 and R4 are complete, verified against local system capabilities, and documented in `analysis.md`. The design provides:
- A hybrid dense/BM25 local RAG engine with exact chunk provenance.
- Layout-aware PDF and multimodal scanned document processing with synthetic test mockability.
- An AST-hardened, resource-bounded Python sandbox with single-pass automated error repair.
- A deterministic deliverable generation engine producing professional, compliant `.docx` approval notes and `.xlsx` audit workbooks.

## 5. Verification Method
1. **Inspect Analysis Specification**:
   - View `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_survey_2\analysis.md`.
2. **Verify Architecture Alignment**:
   - Check data contracts in Section 6 against `ORIGINAL_REQUEST.md` requirements R3 and R4.
   - Verify that Pydantic models cover `DocumentChunk`, `ProvenanceCitation`, `SandboxExecRequest`, `SandboxExecResult`, `DocxGenerationRequest`, and `XlsxGenerationRequest`.
3. **Verify Environment Primitives**:
   - Run `python -c "import pypdf, xlsxwriter, numpy, sklearn, psutil; print('All R3/R4 dependencies verified')"` to confirm local execution capability.
