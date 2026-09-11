# Open Issues Ledger

*Current Open Items (Hold OPEN items only, one line each: what is wrong or unverified, and which round raised it)*:

- OCR tag extraction on low-contrast, heavily rotated physical blueprint scans without digital vector data when Tesseract is uninstalled. [Raised by Implementer R0]
- Live browser session execution with WebGL/Canvas pan-zoom rendering under extreme concurrent user load unverified. [Raised by Implementer R0]
- Pure raster blueprint scans without embedded text or OCR binary rely on simulated vision detection heuristics; full fidelity on arbitrary hand-drawn scans requires local Tesseract or vision model weights. [Raised by Implementer R0]
- Very high-resolution drawings (>4000px) render bounding boxes accurately, but text labels inside SVG viewbox appear small on mobile screens unless zoomed in. [Raised by Implementer R0]
- Non-standard vendor-proprietary symbology outside standard ISA-5.1 notation may require custom dictionary additions in RefineryTagNormalizer. [Raised by Reviewer R1]
- Live client-side pan-and-zoom rendering under extreme concurrent browser tabs unverified without browser automation. [Raised by Reviewer R2]
- Physical camera photographs of crumpled blueprints with low contrast and 45-degree skew rely on synthetic heuristics in air-gapped demo mode. [Raised by Reviewer R2]
