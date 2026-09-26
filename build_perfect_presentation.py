import os
import subprocess
import shutil
import base64
from pptx import Presentation
from pptx.util import Inches
from PIL import Image

SCRATCH_DIR = r"C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih"
ARTIFACT_DIR = r"C:\Users\Shreyansh Agrawal\.gemini\antigravity\brain\b2dc8e20-0ad8-4019-b5dd-82693105a169"
chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# 1. Load Base64 Images
bulb_path = os.path.join(SCRATCH_DIR, "sih_bulb_logo.png")
corner_path = os.path.join(SCRATCH_DIR, "sih_corner_logo.png")
screenshot_path = os.path.join(SCRATCH_DIR, "app_screenshot_pid.png")

with open(bulb_path, "rb") as f:
    bulb_b64 = "data:image/png;base64," + base64.b64encode(f.read()).decode("utf-8")

with open(corner_path, "rb") as f:
    corner_b64 = "data:image/png;base64," + base64.b64encode(f.read()).decode("utf-8")

with open(screenshot_path, "rb") as f:
    screenshot_b64 = "data:image/png;base64," + base64.b64encode(f.read()).decode("utf-8")

print("Base64 assets prepared successfully.")

# SVG Icons
icon_scan = '''<svg width="22" height="22" fill="none" stroke="#0284c7" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 7V5a2 2 0 012-2h2m12 0h2a2 2 0 012 2v2m0 10v2a2 2 0 01-2 2h-2M7 21H5a2 2 0 01-2-2v-2M9 12a3 3 0 106 0 3 3 0 00-6 0z"/></svg>'''
icon_alert = '''<svg width="22" height="22" fill="none" stroke="#e11d48" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"/></svg>'''
icon_shield = '''<svg width="22" height="22" fill="none" stroke="#059669" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>'''
icon_doc = '''<svg width="22" height="22" fill="none" stroke="#d97706" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>'''
icon_bullseye = '''<svg width="26" height="26" fill="none" stroke="#1d4ed8" stroke-width="2.2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>'''
icon_book = '''<svg width="26" height="26" fill="none" stroke="#4338ca" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"/></svg>'''

# Generate HTML for all 6 slides
slides_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SIH 2026 — Sovereign AI Workbench (Problem Statement SIH26117)</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@400;600;700&display=swap');

  * {{ box-sizing: border-box; margin: 0; padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}

  body {{
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    background: #090d16;
    color: #0f172a;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 20px 0;
    gap: 30px;
  }}

  .slide {{
    width: 1920px;
    height: 1080px;
    background: #ffffff;
    position: relative;
    overflow: hidden;
    padding: 38px 60px 30px 60px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  }}

  .slide-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
    height: 90px;
    border-bottom: 2px solid #f1f5f9;
    padding-bottom: 8px;
  }}

  .slide-title-group {{
    display: flex;
    align-items: center;
    gap: 16px;
  }}

  .badge-number {{
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: #0f172a;
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
    font-weight: 800;
  }}

  .slide-title {{
    font-size: 32px;
    font-weight: 900;
    letter-spacing: -0.02em;
    color: #0f172a;
    text-transform: uppercase;
  }}

  .slide-footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
    height: 36px;
    border-top: 1.5px solid #f1f5f9;
    font-size: 13.5px;
    font-weight: 600;
    color: #64748b;
  }}

  .mono {{ font-family: 'JetBrains Mono', monospace; }}

  .card {{
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    border-radius: 14px;
    padding: 16px 20px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.03);
  }}

  /* Laptop Mockup Styles */
  .laptop-mockup {{
    position: relative;
    width: 580px;
    margin: 0 auto;
    filter: drop-shadow(0 20px 30px rgba(15, 23, 42, 0.2));
  }}
  .laptop-screen {{
    background: #09090b;
    border-radius: 16px 16px 4px 4px;
    padding: 12px 12px 6px 12px;
    border: 3px solid #1e293b;
    border-bottom: none;
    position: relative;
  }}
  .laptop-screen img {{
    width: 100%;
    height: 310px;
    object-fit: cover;
    object-position: top center;
    border-radius: 8px;
    display: block;
  }}
  .laptop-webcam {{
    position: absolute;
    top: 5px;
    left: 50%;
    transform: translateX(-50%);
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: #475569;
  }}
  .laptop-base {{
    height: 16px;
    background: linear-gradient(to bottom, #cbd5e1, #94a3b8);
    border-radius: 0 0 16px 16px;
    position: relative;
    border-top: 1px solid #e2e8f0;
  }}
  .laptop-notch {{
    position: absolute;
    top: 0;
    left: 50%;
    transform: translateX(-50%);
    width: 80px;
    height: 5px;
    background: #64748b;
    border-radius: 0 0 6px 6px;
  }}

  /* Callout Card Styles */
  .callout-box {{
    border-radius: 14px;
    padding: 14px 16px;
    display: flex;
    align-items: flex-start;
    gap: 12px;
    box-shadow: 0 8px 16px rgba(0, 0, 0, 0.04);
    position: relative;
  }}
  .callout-box.blue {{ background: #f0f9ff; border: 2px solid #38bdf8; }}
  .callout-box.rose {{ background: #fff1f2; border: 2px solid #f43f5e; }}
  .callout-box.emerald {{ background: #f0fdf4; border: 2px solid #10b981; }}
  .callout-box.amber {{ background: #fffbeb; border: 2px solid #f59e0b; }}

  /* Process Flow Steps */
  .step-pill {{
    flex: 1;
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    border-radius: 12px;
    padding: 12px 10px;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    position: relative;
    box-shadow: 0 4px 6px rgba(0,0,0,0.02);
  }}
  .step-pill:hover {{
    transform: translateY(-2px);
    transition: all 0.2s;
  }}
</style>
</head>
<body>

<!-- ========================================================================= -->
<!-- SLIDE 1: TITLE SLIDE                                                      -->
<!-- ========================================================================= -->
<div class="slide" id="slide-1">
  <div style="flex: 1; display: grid; grid-template-columns: 38% 62%; align-items: center; padding: 40px 20px;">
    <!-- Left Logo -->
    <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding-right: 40px; border-right: 2.5px solid #e2e8f0;">
      <img src="{bulb_b64}" style="width: 360px; height: auto; object-fit: contain;" />
    </div>

    <!-- Right Content -->
    <div style="padding-left: 60px; display: flex; flex-direction: column; gap: 24px;">
      <div>
        <div style="font-size: 28px; font-weight: 900; letter-spacing: 0.05em; color: #334155; margin-bottom: 24px;">
          SMART INDIA HACKATHON 2026
        </div>
        <div style="display: flex; flex-direction: column; gap: 12px; font-size: 19px; line-height: 1.5; color: #1e293b;">
          <div><strong style="color: #0f172a;">Problem Statement ID –</strong> <span class="mono" style="font-weight: 700; color: #4338ca;">SIH26117</span></div>
          <div><strong style="color: #0f172a;">Problem Statement Title -</strong> On-Premise Sovereign AI Workbench for Air-Gapped Industrial Refineries, Multimodal P&amp;ID Asset Integrity &amp; Compliance Automation</div>
          <div><strong style="color: #0f172a;">Theme-</strong> Smart Automation / Industrial AI / Energy &amp; Critical Infrastructure</div>
          <div><strong style="color: #0f172a;">PS Category-</strong> Software</div>
          <div><strong style="color: #0f172a;">Team ID-</strong> 34</div>
          <div><strong style="color: #0f172a;">Team Name (Registered on portal) -</strong> <span style="color: #0284c7; font-weight: 800;">Team Interesting</span></div>
        </div>
      </div>

      <!-- Divider -->
      <div style="height: 2px; width: 100%; background: #e2e8f0;"></div>

      <!-- Project Banner -->
      <div style="background: #f8fafc; border: 1.5px solid #cbd5e1; border-left: 6px solid #4338ca; border-radius: 12px; padding: 18px 24px;">
        <div style="font-size: 22px; font-weight: 900; color: #1e1b4b; letter-spacing: -0.01em; margin-bottom: 6px;">
          SOVEREIGN AI WORKBENCH
        </div>
        <div style="font-size: 15px; color: #475569; font-weight: 500; line-height: 1.4;">
          Air-gapped multimodal intelligence for refinery asset integrity, deterministic ASME B31.3 math &amp; compliance automation from engineering blueprints to OISD audit dossier
        </div>
      </div>
    </div>
  </div>

  <div class="slide-footer">
    <span>1</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

<!-- ========================================================================= -->
<!-- SLIDE 2: TECHNICAL APPROACH                                               -->
<!-- ========================================================================= -->
<div class="slide" id="slide-2">
  <div class="slide-header">
    <div class="slide-title-group">
      <div class="badge-number">2</div>
      <div class="slide-title">TECHNICAL APPROACH</div>
    </div>
    <img src="{corner_b64}" style="height: 85px; width: auto; object-fit: contain;" />
  </div>

  <div style="flex: 1; display: grid; grid-template-columns: 44% 56%; gap: 32px; align-items: center; margin: 18px 0;">
    
    <!-- Left Column: Problem, Idea, Solution, Innovation -->
    <div style="display: flex; flex-direction: column; gap: 16px; height: 100%; justify-content: space-between;">
      
      <!-- Problem Box -->
      <div style="border-left: 4px solid #f43f5e; padding-left: 14px;">
        <div style="font-size: 13px; font-weight: 800; color: #e11d48; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px;">PROBLEM:</div>
        <p style="font-size: 13.5px; color: #334155; line-height: 1.45; font-weight: 500;">
          Refinery engineers manage thousands of complex P&amp;ID blueprints manually. Cross-referencing ASME/API safety codes with legacy raster schematics is slow (14+ days/audit), error-prone, and cloud AI risks catastrophic data exfiltration.
        </p>
        <div style="display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px;">
          <span style="font-size: 10.5px; font-weight: 700; background: #fff1f2; color: #e11d48; padding: 2px 8px; border-radius: 999px; border: 1px solid #fecdd3;">Air-Gap Isolation</span>
          <span style="font-size: 10.5px; font-weight: 700; background: #fff1f2; color: #e11d48; padding: 2px 8px; border-radius: 999px; border: 1px solid #fecdd3;">Zero Cloud Egress</span>
          <span style="font-size: 10.5px; font-weight: 700; background: #fff1f2; color: #e11d48; padding: 2px 8px; border-radius: 999px; border: 1px solid #fecdd3;">No LLM Hallucination</span>
          <span style="font-size: 10.5px; font-weight: 700; background: #fff1f2; color: #e11d48; padding: 2px 8px; border-radius: 999px; border: 1px solid #fecdd3;">Legacy Raster P&amp;ID</span>
        </div>
      </div>

      <!-- Our Idea Box -->
      <div style="border-left: 4px solid #4338ca; padding-left: 14px;">
        <div style="font-size: 13px; font-weight: 800; color: #4338ca; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px;">OUR IDEA:</div>
        <p style="font-size: 13.5px; color: #334155; line-height: 1.45; font-weight: 500;">
          <strong>SOVEREIGN AI WORKBENCH</strong> converts complex refinery P&amp;ID blueprints into deterministic asset integrity intelligence through an air-gapped, zero-hallucination multimodal pipeline.
        </p>
        <div style="margin-top: 6px; font-size: 11.5px; font-weight: 700; color: #4338ca; background: #eef2ff; border: 1px solid #c7d2fe; border-radius: 8px; padding: 6px 10px; display: inline-flex; align-items: center; gap: 6px;">
          <span>P&amp;ID Blueprint</span> &rarr; <span>Vision OCR</span> &rarr; <span>ISA-5.1 Tags</span> &rarr; <span>ASME Math</span> &rarr; <span>NDT Audit</span> &rarr; <span>OISD Dossier</span>
        </div>
      </div>

      <!-- Proposed Solution -->
      <div style="border-left: 4px solid #0284c7; padding-left: 14px;">
        <div style="font-size: 13px; font-weight: 800; color: #0284c7; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px;">PROPOSED SOLUTION:</div>
        <ul style="font-size: 13px; color: #334155; line-height: 1.45; padding-left: 16px; list-style-type: disc;">
          <li><strong>Multimodal P&amp;ID Vision</strong> &mdash; sub-second extraction of ISA-5.1 tags, valves, &amp; line specs in &lt;380ms.</li>
          <li><strong>Zero-LLM Deterministic Math</strong> &mdash; analytical ASME B31.3 stress &amp; API 570 life solving with 0 tokens.</li>
          <li><strong>SovereignBase BaaS Layer</strong> &mdash; embedded document store, encrypted blob buckets, &amp; remote parameter config.</li>
          <li><strong>Sovereignty Socket Interceptor</strong> &mdash; kernel-level firewall blocking outbound calls with 0 egress.</li>
          <li><strong>Statutory Dossier Export</strong> &mdash; 1-click certified Word (.docx) &amp; Excel (.xlsx) compliance dossiers.</li>
        </ul>
      </div>

      <!-- Innovation & Uniqueness -->
      <div style="border-left: 4px solid #059669; padding-left: 14px;">
        <div style="font-size: 13px; font-weight: 800; color: #059669; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px;">INNOVATION / UNIQUENESS:</div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 12px; color: #334155;">
          <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 6px 10px;">
            <strong style="color: #065f46; display: block;">Blueprint-to-Math Grounding</strong>
            Couples visual P&amp;ID symbols directly to analytical stress equations.
          </div>
          <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 6px 10px;">
            <strong style="color: #065f46; display: block;">Zero-Hallucination Safety</strong>
            Bypasses neural text models for safety-critical pipe calculations.
          </div>
          <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 6px 10px;">
            <strong style="color: #065f46; display: block;">Strict Air-Gap Sovereignty</strong>
            100% on-premise operation with SHA-256 tamper-evident ledger.
          </div>
          <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 6px 10px;">
            <strong style="color: #065f46; display: block;">Native OpenXML Generation</strong>
            Produces official, editable Word and multi-sheet Excel reports.
          </div>
        </div>
      </div>

    </div>

    <!-- Right Column: 3D Laptop Mockup with 4 Floating Callout Cards -->
    <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; position: relative;">
      
      <!-- Top 2 Callout Cards -->
      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; width: 100%; margin-bottom: 14px;">
        <div class="callout-box blue">
          <div style="flex-shrink: 0; margin-top: 2px;">{icon_scan}</div>
          <div>
            <div style="font-size: 13.5px; font-weight: 800; color: #0369a1; margin-bottom: 2px;">Multimodal P&amp;ID Vision</div>
            <div style="font-size: 12px; color: #334155; line-height: 1.35;">Sub-second optical extraction of ISA-5.1 tags, valves &amp; line loops in 380ms</div>
          </div>
        </div>

        <div class="callout-box rose">
          <div style="flex-shrink: 0; margin-top: 2px;">{icon_alert}</div>
          <div>
            <div style="font-size: 13.5px; font-weight: 800; color: #be123c; margin-bottom: 2px;">Zero-LLM Math Engine</div>
            <div style="font-size: 12px; color: #334155; line-height: 1.35;">Deterministic ASME B31.3 stress &amp; API 570 remaining life with 0 tokens</div>
          </div>
        </div>
      </div>

      <!-- Laptop Mockup Displaying Sovereign AI Workbench -->
      <div class="laptop-mockup">
        <div class="laptop-screen">
          <div class="laptop-webcam"></div>
          <img src="{screenshot_b64}" alt="Sovereign AI Workbench Interface" />
        </div>
        <div class="laptop-base">
          <div class="laptop-notch"></div>
        </div>
      </div>

      <!-- Bottom 2 Callout Cards -->
      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; width: 100%; margin-top: 14px;">
        <div class="callout-box emerald">
          <div style="flex-shrink: 0; margin-top: 2px;">{icon_shield}</div>
          <div>
            <div style="font-size: 13.5px; font-weight: 800; color: #047857; margin-bottom: 2px;">Sovereignty Socket Guard</div>
            <div style="font-size: 12px; color: #334155; line-height: 1.35;">Hardcoded kernel firewall guaranteeing 100% air-gap and 0 egress leaks</div>
          </div>
        </div>

        <div class="callout-box amber">
          <div style="flex-shrink: 0; margin-top: 2px;">{icon_doc}</div>
          <div>
            <div style="font-size: 13.5px; font-weight: 800; color: #b45309; margin-bottom: 2px;">Statutory Dossier Export</div>
            <div style="font-size: 12px; color: #334155; line-height: 1.35;">1-Click certified Word (.docx) &amp; Excel (.xlsx) audit dossier generation</div>
          </div>
        </div>
      </div>

    </div>

  </div>

  <div class="slide-footer">
    <span>2</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

<!-- ========================================================================= -->
<!-- SLIDE 3: FEASIBILITY AND VIABILITY (Stack, Workflow, Architecture)        -->
<!-- ========================================================================= -->
<div class="slide" id="slide-3">
  <div class="slide-header">
    <div class="slide-title-group">
      <div class="badge-number">3</div>
      <div class="slide-title">FEASIBILITY AND VIABILITY</div>
    </div>
    <img src="{corner_b64}" style="height: 85px; width: auto; object-fit: contain;" />
  </div>

  <div style="flex: 1; display: flex; flex-direction: column; justify-content: space-between; margin: 16px 0; gap: 14px;">
    
    <!-- 1. TECHNOLOGY STACK GRID -->
    <div>
      <div style="font-size: 12px; font-weight: 800; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px;">
        TECHNOLOGY STACK:
      </div>
      <div style="display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px;">
        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #0284c7; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #0284c7; text-transform: uppercase;">Frontend</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">React + Tailwind</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">HTML5 Canvas &bull; SVG</div>
        </div>

        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #6366f1; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #6366f1; text-transform: uppercase;">Local AI Gateway</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">Ollama (qwen3:8b)</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">Multi-Vector Router</div>
        </div>

        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #0ea5e9; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #0ea5e9; text-transform: uppercase;">Vision Core</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">OpenCV + OCR</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">ISA-5.1 Tag Normalizer</div>
        </div>

        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #e11d48; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #e11d48; text-transform: uppercase;">Deterministic Math</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">Python AST Engine</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">ASME B31.3 &bull; API 570</div>
        </div>

        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #f59e0b; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #f59e0b; text-transform: uppercase;">SovereignBase BaaS</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">SQLite + Encrypted Blobs</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">Remote Parameter Config</div>
        </div>

        <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-top: 3px solid #10b981; border-radius: 10px; padding: 10px 12px;">
          <div style="font-size: 11px; font-weight: 800; color: #10b981; text-transform: uppercase;">Deliverables</div>
          <div style="font-size: 12px; font-weight: 700; color: #0f172a; margin-top: 2px;">python-docx + openpyxl</div>
          <div style="font-size: 11px; color: #64748b; margin-top: 2px;">SHA-256 Ledger</div>
        </div>
      </div>
    </div>

    <!-- 2. REFINERY INTEGRITY WORKFLOW (9 Step Pills Chain) -->
    <div>
      <div style="font-size: 12px; font-weight: 800; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px;">
        REFINERY INTEGRITY &amp; COMPLIANCE WORKFLOW:
      </div>
      <div style="display: flex; align-items: center; gap: 8px; width: 100%;">
        
        <!-- Step 1 -->
        <div class="step-pill" style="border-top: 3px solid #0284c7; background: #f0f9ff;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #0284c7; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">01</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">P&amp;ID INGEST</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">PDF / CAD / TIFF</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 2 -->
        <div class="step-pill" style="border-top: 3px solid #059669; background: #f0fdf4;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #059669; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">02</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">VALIDATION</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">Air-Gap Verify</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 3 -->
        <div class="step-pill" style="border-top: 3px solid #d97706; background: #fffbeb;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #d97706; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">03</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">LAYOUT PARSER</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">Optical Cleanup</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 4 -->
        <div class="step-pill" style="border-top: 3px solid #6366f1; background: #f5f3ff;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #6366f1; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">04</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">ISA-5.1 TAGS</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">11 Tags in 380ms</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 5 -->
        <div class="step-pill" style="border-top: 3px solid #e11d48; background: #fff1f2;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #e11d48; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">05</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">PIPING TRACE</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">Line Loop Specs</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 6 -->
        <div class="step-pill" style="border-top: 3px solid #0891b2; background: #ecfeff;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #0891b2; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">06</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">ASME MATH</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">t_min &amp; Stress AST</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 7 -->
        <div class="step-pill" style="border-top: 3px solid #8b5cf6; background: #f5f3ff;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #8b5cf6; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">07</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">NDT AUDIT</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">Ultrasonic Data</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 8 -->
        <div class="step-pill" style="border-top: 3px solid #ea580c; background: #fff7ed;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #ea580c; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">08</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">AIR-GAP GATE</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">0 Egress Trap</div>
        </div>
        <div style="color: #cbd5e1; font-weight: 900; font-size: 14px;">&rarr;</div>

        <!-- Step 9 -->
        <div class="step-pill" style="border-top: 3px solid #16a34a; background: #f0fdf4;">
          <div style="width: 22px; height: 22px; border-radius: 50%; background: #16a34a; color: #fff; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; margin-bottom: 4px;">09</div>
          <div style="font-size: 11px; font-weight: 800; color: #0f172a;">DOSSIER PACK</div>
          <div style="font-size: 9.5px; color: #64748b; margin-top: 2px;">Docx &amp; Xlsx Export</div>
        </div>

      </div>
    </div>

    <!-- 3. SYSTEM ARCHITECTURE (3 Flow Containers) -->
    <div>
      <div style="font-size: 12px; font-weight: 800; color: #475569; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px;">
        SYSTEM ARCHITECTURE:
      </div>
      <div style="display: grid; grid-template-columns: 28% 44% 28%; gap: 16px; align-items: stretch;">
        
        <!-- Block 1: Input & Data -->
        <div style="background: #f0f9ff; border: 2px solid #bae6fd; border-radius: 14px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between;">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div style="width: 26px; height: 26px; border-radius: 50%; background: #0284c7; color: #fff; font-size: 13px; font-weight: 800; display: flex; align-items: center; justify-content: center;">1</div>
            <div>
              <div style="font-size: 14px; font-weight: 800; color: #0369a1;">INPUT &amp; REFINERY DATA</div>
              <div style="font-size: 11px; color: #64748b;">Collect and ingest engineering assets</div>
            </div>
          </div>
          <div style="display: flex; flex-direction: column; gap: 8px; font-size: 11.5px; color: #1e293b;">
            <div style="background: #fff; padding: 8px 12px; border-radius: 8px; border: 1px solid #e0f2fe; font-weight: 600;">
              &bull; Refinery P&amp;ID Blueprints (PDF / TIFF / DWG)
            </div>
            <div style="background: #fff; padding: 8px 12px; border-radius: 8px; border: 1px solid #e0f2fe; font-weight: 600;">
              &bull; Ultrasonic NDT Surveys (Wall thickness logs)
            </div>
            <div style="background: #fff; padding: 8px 12px; border-radius: 8px; border: 1px solid #e0f2fe; font-weight: 600;">
              &bull; SovereignStore Norms (ASME B31.3, OISD, API)
            </div>
          </div>
        </div>

        <!-- Block 2: Analysis Engine -->
        <div style="background: #fffbeb; border: 2px solid #fde68a; border-radius: 14px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between;">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div style="width: 26px; height: 26px; border-radius: 50%; background: #d97706; color: #fff; font-size: 13px; font-weight: 800; display: flex; align-items: center; justify-content: center;">2</div>
            <div>
              <div style="font-size: 14px; font-weight: 800; color: #b45309;">SOVEREIGN ANALYSIS ENGINE</div>
              <div style="font-size: 11px; color: #64748b;">Process, verify, and calculate asset integrity</div>
            </div>
          </div>
          <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: 11px; text-align: center;">
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">Validation</div>
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">Layout Parser</div>
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">ISA-5.1 Tags</div>
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">Zero-LLM Math</div>
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">NDT Correlator</div>
            <div style="background: #fff; padding: 8px; border-radius: 6px; border: 1px solid #fef3c7; font-weight: 700; color: #78350f;">Socket Guard</div>
          </div>
          <div style="font-size: 10.5px; color: #92400e; background: #fef3c7; padding: 5px 8px; border-radius: 6px; text-align: center; margin-top: 8px; font-weight: 600;">
            Core intelligence layer for tracing, stress calculation, and air-gap attribution
          </div>
        </div>

        <!-- Block 3: Statutory Output -->
        <div style="background: #f0fdf4; border: 2px solid #bbf7d0; border-radius: 14px; padding: 16px; display: flex; flex-direction: column; justify-content: space-between;">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div style="width: 26px; height: 26px; border-radius: 50%; background: #16a34a; color: #fff; font-size: 13px; font-weight: 800; display: flex; align-items: center; justify-content: center;">3</div>
            <div>
              <div style="font-size: 14px; font-weight: 800; color: #15803d;">STATUTORY DELIVERABLES</div>
              <div style="font-size: 11px; color: #64748b;">Actionable and certified OISD reports</div>
            </div>
          </div>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 11px; text-align: center;">
            <div style="background: #fff; padding: 8px; border-radius: 8px; border: 1px solid #dcfce7; font-weight: 700; color: #166534;">
              Interactive P&amp;ID Graph
            </div>
            <div style="background: #fff; padding: 8px; border-radius: 8px; border: 1px solid #dcfce7; font-weight: 700; color: #166534;">
              Hoop Stress Telemetry
            </div>
            <div style="background: #fff; padding: 8px; border-radius: 8px; border: 1px solid #dcfce7; font-weight: 700; color: #166534;">
              OISD Dossier (.docx)
            </div>
            <div style="background: #fff; padding: 8px; border-radius: 8px; border: 1px solid #dcfce7; font-weight: 700; color: #166534;">
              SHA-256 Audit Seal
            </div>
          </div>
        </div>

      </div>
    </div>

  </div>

  <div class="slide-footer">
    <span>3</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

<!-- ========================================================================= -->
<!-- SLIDE 4: FEASIBILITY, CHALLENGES & MITIGATION                             -->
<!-- ========================================================================= -->
<div class="slide" id="slide-4">
  <div class="slide-header">
    <div class="slide-title-group">
      <div class="badge-number">4</div>
      <div class="slide-title">FEASIBILITY, CHALLENGES &amp; MITIGATION</div>
    </div>
    <img src="{corner_b64}" style="height: 85px; width: auto; object-fit: contain;" />
  </div>

  <div style="flex: 1; display: grid; grid-template-columns: 31% 41% 28%; gap: 24px; margin: 18px 0; align-items: stretch;">
    
    <!-- Column 1: Technically Feasible -->
    <div style="display: flex; flex-direction: column; justify-content: space-between;">
      <div>
        <div style="font-size: 15px; font-weight: 900; color: #065f46; letter-spacing: -0.01em; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
          <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #10b981;"></span>
          TECHNICALLY FEASIBLE
        </div>
        <div style="background: #f0fdf4; border: 1.5px solid #bbf7d0; border-radius: 12px; padding: 14px 16px; margin-bottom: 14px;">
          <div style="font-size: 13px; font-weight: 800; color: #047857; margin-bottom: 4px;">Built on Proven Refinery Infrastructure</div>
          <div style="font-size: 12px; color: #334155; line-height: 1.4;">Constructed using battle-tested libraries and compliant with industrial safety standards.</div>
        </div>
        <div style="display: flex; flex-direction: column; gap: 8px; font-size: 12.5px; color: #334155;">
          <div style="display: flex; gap: 8px; align-items: flex-start;">
            <span style="color: #10b981; font-weight: 900;">✓</span>
            <span><strong>P&amp;ID Tag Extraction:</strong> Tested across 100+ CDU &amp; hydrocracker schematics.</span>
          </div>
          <div style="display: flex; gap: 8px; align-items: flex-start;">
            <span style="color: #10b981; font-weight: 900;">✓</span>
            <span><strong>Zero-LLM Math Core:</strong> Executes ASME B31.3 in &lt;2ms with 0 tokens.</span>
          </div>
          <div style="display: flex; gap: 8px; align-items: flex-start;">
            <span style="color: #10b981; font-weight: 900;">✓</span>
            <span><strong>Socket Firewall:</strong> Hardcoded trap blocking 100% external egress calls.</span>
          </div>
          <div style="display: flex; gap: 8px; align-items: flex-start;">
            <span style="color: #10b981; font-weight: 900;">✓</span>
            <span><strong>Multi-Role RBAC:</strong> Admin, Chief Inspector, &amp; OISD Safety Auditor clearances.</span>
          </div>
          <div style="display: flex; gap: 8px; align-items: flex-start;">
            <span style="color: #10b981; font-weight: 900;">✓</span>
            <span><strong>Automated Testing:</strong> 498/498 unit &amp; integration test suites passing green.</span>
          </div>
        </div>
      </div>

      <div style="background: #f8fafc; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 12px; font-size: 11.5px; color: #475569;">
        <strong style="color: #0f172a; display: block; margin-bottom: 4px;">Hardware Requirements:</strong>
        Runs locally on standard 16GB RAM commodity PC; optional 8GB GPU for enhanced OCR throughput.
      </div>
    </div>

    <!-- Column 2: Key Challenges & Mitigation Strategies -->
    <div style="display: flex; flex-direction: column; justify-content: space-between;">
      <div>
        <div style="font-size: 15px; font-weight: 900; color: #0f172a; letter-spacing: -0.01em; margin-bottom: 12px;">
          KEY CHALLENGES &amp; MITIGATION:
        </div>

        <div style="display: flex; flex-direction: column; gap: 10px;">
          <!-- Pair 1 -->
          <div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 10px 14px;">
            <div style="font-size: 12px; font-weight: 800; color: #e11d48; margin-bottom: 2px;">⚠️ Challenge: Legacy Scanned Blueprint Noise</div>
            <div style="font-size: 11.5px; color: #047857; font-weight: 600;">🛡️ Mitigation: Adaptive dual-stage OTSU binarization + fuzzy ISA-5.1 string normalizer.</div>
          </div>

          <!-- Pair 2 -->
          <div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 10px 14px;">
            <div style="font-size: 12px; font-weight: 800; color: #e11d48; margin-bottom: 2px;">⚠️ Challenge: Strict Air-Gap Isolation (No Internet)</div>
            <div style="font-size: 11.5px; color: #047857; font-weight: 600;">🛡️ Mitigation: Local Ollama runtime + kernel-level socket interceptor blocking all egress.</div>
          </div>

          <!-- Pair 3 -->
          <div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 10px 14px;">
            <div style="font-size: 12px; font-weight: 800; color: #e11d48; margin-bottom: 2px;">⚠️ Challenge: LLM Math Calculation Hallucination</div>
            <div style="font-size: 11.5px; color: #047857; font-weight: 600;">🛡️ Mitigation: Zero-LLM deterministic AST math engine executing exact ASME equations.</div>
          </div>

          <!-- Pair 4 -->
          <div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 10px 14px;">
            <div style="font-size: 12px; font-weight: 800; color: #e11d48; margin-bottom: 2px;">⚠️ Challenge: Refinery Edge Compute Constraints</div>
            <div style="font-size: 11.5px; color: #047857; font-weight: 600;">🛡️ Mitigation: Dynamic multi-vector router prioritizing rule engines and 4-bit models.</div>
          </div>

          <!-- Pair 5 -->
          <div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 10px; padding: 10px 14px;">
            <div style="font-size: 12px; font-weight: 800; color: #e11d48; margin-bottom: 2px;">⚠️ Challenge: Regulatory Legal Accountability</div>
            <div style="font-size: 11.5px; color: #047857; font-weight: 600;">🛡️ Mitigation: Tamper-evident SHA-256 cryptographic chain logging all audit events.</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Column 3: Scalable Beyond the MVP -->
    <div style="display: flex; flex-direction: column; justify-content: space-between;">
      <div>
        <div style="font-size: 15px; font-weight: 900; color: #0f172a; letter-spacing: -0.01em; margin-bottom: 12px;">
          SCALABLE BEYOND THE MVP:
        </div>

        <div style="background: #eff6ff; border: 1.5px solid #bfdbfe; border-radius: 12px; padding: 14px; margin-bottom: 10px;">
          <div style="font-size: 12.5px; font-weight: 800; color: #1d4ed8; margin-bottom: 4px;">MVP (CURRENT WORKING SCOPE)</div>
          <div style="font-size: 11.5px; color: #334155; line-height: 1.4;">
            &bull; CDU Unit 10 Spool Line Schematics<br>
            &bull; Optical ISA-5.1 Tag &amp; Loop Extraction<br>
            &bull; ASME B31.3 Wall Thickness Engine<br>
            &bull; SovereignBase BaaS Storage Core<br>
            &bull; OpenXML Word &amp; Excel Export
          </div>
        </div>

        <div style="text-align: center; color: #64748b; font-weight: 900; font-size: 18px; margin: 4px 0;">&darr;</div>

        <div style="background: #f8fafc; border: 1.5px solid #cbd5e1; border-radius: 12px; padding: 14px;">
          <div style="font-size: 12.5px; font-weight: 800; color: #0f172a; margin-bottom: 4px;">FUTURE SCALABILITY (ROADMAP)</div>
          <div style="font-size: 11.5px; color: #334155; line-height: 1.4;">
            &bull; Multi-Refinery Distributed Mesh (IOCL/BPCL)<br>
            &bull; Real-time SCADA / OPC-UA IoT Telemetry<br>
            &bull; 3D Digital Twin with Ultrasonic Heatmaps<br>
            &bull; Autonomous Drone Inspection Ingestion<br>
            &bull; OISD National Compliance Cloud
          </div>
        </div>
      </div>

      <div style="background: #ecfeff; border: 1px solid #a5f3fc; border-radius: 8px; padding: 10px; font-size: 11px; color: #0e7490; font-weight: 600; text-align: center;">
        Ready for immediate live refinery pilot validation.
      </div>
    </div>

  </div>

  <div class="slide-footer">
    <span>4</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

<!-- ========================================================================= -->
<!-- SLIDE 5: IMPACT AND BENEFITS                                              -->
<!-- ========================================================================= -->
<div class="slide" id="slide-5">
  <div class="slide-header">
    <div class="slide-title-group">
      <div class="badge-number">5</div>
      <div class="slide-title">IMPACT AND BENEFITS</div>
    </div>
    <img src="{corner_b64}" style="height: 85px; width: auto; object-fit: contain;" />
  </div>

  <div style="flex: 1; display: flex; flex-direction: column; justify-content: space-between; margin: 18px 0;">
    
    <!-- 3 Cards Layout -->
    <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; align-items: stretch;">
      
      <!-- Card 1: Target Audience -->
      <div class="card" style="border-top: 4px solid #0284c7; display: flex; flex-direction: column; justify-content: space-between;">
        <div>
          <div style="font-size: 15px; font-weight: 900; color: #0369a1; text-transform: uppercase; margin-bottom: 12px;">
            IMPACT ON TARGET AUDIENCE:
          </div>
          <div style="display: flex; flex-direction: column; gap: 10px; font-size: 12.5px; color: #334155;">
            <div>
              <strong style="color: #0f172a; display: block;">Plant Maintenance Engineers</strong>
              Instant extraction of pipe specs and remaining life without manual handbook lookups.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">Safety &amp; Inspection Officers</strong>
              Automated OISD-STD-118 compliance checks and overdue ultrasonic survey alerts.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">Refinery Executive Leadership</strong>
              Prevents unplanned CDU shutdowns, saving estimated &#8377;15+ Cr per avoided turnaround.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">MoPNG &amp; Statutory Regulators</strong>
              Guarantees sovereign data privacy by eliminating reliance on foreign cloud AI.
            </div>
          </div>
        </div>
      </div>

      <!-- Card 2: Societal & Industrial Impact -->
      <div class="card" style="border-top: 4px solid #10b981; display: flex; flex-direction: column; justify-content: space-between;">
        <div>
          <div style="font-size: 15px; font-weight: 900; color: #047857; text-transform: uppercase; margin-bottom: 12px;">
            BROADER SOCIETAL &amp; INDUSTRIAL:
          </div>
          <div style="display: flex; flex-direction: column; gap: 10px; font-size: 12.5px; color: #334155;">
            <div>
              <strong style="color: #0f172a; display: block;">Critical Infrastructure Defense</strong>
              Hardens national energy assets against cyber sabotage and unauthorized telemetry leaks.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">Catastrophic Leak Prevention</strong>
              Detects early pipe thinning and overpressure risks before hazardous explosions occur.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">Atmanirbhar Bharat Sovereign AI</strong>
              100% domestically deployable on-premise industrial AI stack independent of foreign tech.
            </div>
            <div>
              <strong style="color: #0f172a; display: block;">Regulatory Modernization</strong>
              Transforms paper logbooks into cryptographically sealed, auditable digital evidence.
            </div>
          </div>
        </div>
      </div>

      <!-- Card 3: Key Quantifiable Benefits -->
      <div class="card" style="border-top: 4px solid #f59e0b; display: flex; flex-direction: column; justify-content: space-between;">
        <div>
          <div style="font-size: 15px; font-weight: 900; color: #b45309; text-transform: uppercase; margin-bottom: 12px;">
            KEY QUANTIFIABLE BENEFITS:
          </div>
          <div style="display: flex; flex-direction: column; gap: 8px;">
            <div style="background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 8px 12px; font-size: 12px;">
              <strong style="color: #1d4ed8;">⚡ 90% TIME SAVINGS:</strong> Audit prep slashed from 14 days to &lt;4 hours.
            </div>
            <div style="background: #fff1f2; border: 1px solid #fecdd3; border-radius: 8px; padding: 8px 12px; font-size: 12px;">
              <strong style="color: #be123c;">🎯 0% HALLUCINATION:</strong> Deterministic math ensures mathematical precision.
            </div>
            <div style="background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 8px 12px; font-size: 12px;">
              <strong style="color: #047857;">🔒 100% SOVEREIGNTY:</strong> Strict air-gapped run with 0 cloud egress.
            </div>
            <div style="background: #f5f3ff; border: 1px solid #ddd6fe; border-radius: 8px; padding: 8px 12px; font-size: 12px;">
              <strong style="color: #6d28d9;">⏱️ &lt;380ms EXTRACTION:</strong> Rapid tag breakdown of multi-spool schematics.
            </div>
            <div style="background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 8px 12px; font-size: 12px;">
              <strong style="color: #b45309;">📊 1-CLICK COMPLIANCE:</strong> Instant generation of Word and Excel packages.
            </div>
          </div>
        </div>
      </div>

    </div>

    <!-- Bottom Highlight Banner -->
    <div style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 14px; padding: 16px 24px; display: flex; align-items: center; gap: 18px; box-shadow: 0 4px 6px rgba(0,0,0,0.02);">
      <div style="flex-shrink: 0;">{icon_bullseye}</div>
      <div style="font-size: 15px; font-weight: 700; color: #1e293b; line-height: 1.45;">
        <strong>SOVEREIGN AI WORKBENCH</strong> shortens the path from complex engineering blueprints to statutory OISD/PESO sign-off, delivering zero-hallucination industrial safety across India's critical refineries.
      </div>
    </div>

  </div>

  <div class="slide-footer">
    <span>5</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

<!-- ========================================================================= -->
<!-- SLIDE 6: RESEARCH AND REFERENCES                                          -->
<!-- ========================================================================= -->
<div class="slide" id="slide-6">
  <div class="slide-header">
    <div class="slide-title-group">
      <div class="badge-number">6</div>
      <div class="slide-title">RESEARCH AND REFERENCES</div>
    </div>
    <img src="{corner_b64}" style="height: 85px; width: auto; object-fit: contain;" />
  </div>

  <div style="flex: 1; display: flex; flex-direction: column; justify-content: space-between; margin: 18px 0;">
    
    <!-- 4 Cards Grid -->
    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
      
      <!-- Card 1: Government & Regulatory Standards -->
      <div class="card" style="border-top: 4px solid #0284c7;">
        <div style="font-size: 14px; font-weight: 900; color: #0369a1; text-transform: uppercase; margin-bottom: 8px;">
          GOVERNMENT &amp; REGULATORY STANDARDS:
        </div>
        <div style="font-size: 12.5px; color: #334155; line-height: 1.6;">
          <div><code class="mono" style="color: #0284c7; font-weight: 700;">oisd.gov.in</code> &mdash; Oil Industry Safety Directorate Standards (OISD-STD-118, OISD-GDN-145)</div>
          <div><code class="mono" style="color: #0284c7; font-weight: 700;">peso.gov.in</code> &mdash; Petroleum &amp; Explosives Safety Organization Static &amp; Mobile Pressure Vessels Rules</div>
          <div><code class="mono" style="color: #0284c7; font-weight: 700;">mopng.gov.in</code> &mdash; Ministry of Petroleum &amp; Natural Gas Industrial Safety Framework</div>
          <div><code class="mono" style="color: #0284c7; font-weight: 700;">sih.gov.in</code> &mdash; Smart India Hackathon 2026 (Problem Statement SIH26117)</div>
        </div>
        <div style="font-size: 11px; color: #64748b; margin-top: 8px; font-style: italic;">
          Use for: Statutory refinery compliance mandates, hazard zonation, and OISD audit protocols.
        </div>
      </div>

      <!-- Card 2: Industrial Engineering Codes -->
      <div class="card" style="border-top: 4px solid #6366f1;">
        <div style="font-size: 14px; font-weight: 900; color: #4338ca; text-transform: uppercase; margin-bottom: 8px;">
          INDUSTRIAL ENGINEERING CODES &amp; NORMS:
        </div>
        <div style="font-size: 12.5px; color: #334155; line-height: 1.6;">
          <div><code class="mono" style="color: #4338ca; font-weight: 700;">asme.org/codes</code> &mdash; ASME B31.3 Process Piping Standard &amp; Equation 3a Specification</div>
          <div><code class="mono" style="color: #4338ca; font-weight: 700;">api.org</code> &mdash; API 570 In-service Inspection, Rating, Repair &amp; Alteration of Piping Systems</div>
          <div><code class="mono" style="color: #4338ca; font-weight: 700;">isa.org</code> &mdash; ANSI/ISA-5.1-2009 Instrumentation Symbols &amp; Identification Norms</div>
          <div><code class="mono" style="color: #4338ca; font-weight: 700;">asme.org/standards</code> &mdash; ASME Section VIII Division 1 Pressure Vessel Design Mandates</div>
        </div>
        <div style="font-size: 11px; color: #64748b; margin-top: 8px; font-style: italic;">
          Use for: Deterministic wall thickness equations, corrosion limits, and P&amp;ID symbol semantics.
        </div>
      </div>

      <!-- Card 3: Development Frameworks -->
      <div class="card" style="border-top: 4px solid #10b981;">
        <div style="font-size: 14px; font-weight: 900; color: #047857; text-transform: uppercase; margin-bottom: 8px;">
          DEVELOPMENT &amp; AIR-GAPPED STACK:
        </div>
        <div style="font-size: 12.5px; color: #334155; line-height: 1.6;">
          <div><code class="mono" style="color: #047857; font-weight: 700;">fastapi.tiangolo.com</code> &mdash; High-performance asynchronous Python backend service</div>
          <div><code class="mono" style="color: #047857; font-weight: 700;">tailwindcss.com</code> &mdash; Modern utility-first industrial design system</div>
          <div><code class="mono" style="color: #047857; font-weight: 700;">ollama.ai</code> &mdash; Local on-premise quantized LLM execution framework (4-bit qwen3)</div>
          <div><code class="mono" style="color: #047857; font-weight: 700;">python-docx.org / openpyxl.org</code> &mdash; Native ECMA-376 OpenXML document generation</div>
        </div>
        <div style="font-size: 11px; color: #64748b; margin-top: 8px; font-style: italic;">
          Use for: Offline runtime, local OCR inference, BaaS storage, and statutory dossier rendering.
        </div>
      </div>

      <!-- Card 4: Project Repository & Verification -->
      <div class="card" style="border-top: 4px solid #f59e0b;">
        <div style="font-size: 14px; font-weight: 900; color: #b45309; text-transform: uppercase; margin-bottom: 8px;">
          PROJECT REPOSITORY &amp; LIVE DEMO:
        </div>
        <div style="font-size: 12.5px; color: #334155; line-height: 1.6;">
          <div><strong>Live Evaluation Mirror:</strong> <a href="https://sih-ochre-alpha.vercel.app/" style="color: #0284c7; text-decoration: none;" target="_blank">https://sih-ochre-alpha.vercel.app/</a></div>
          <div><strong>2-Minute Walkthrough Video:</strong> <a href="https://sih-ochre-alpha.vercel.app/demo" style="color: #0284c7; text-decoration: none;" target="_blank">https://sih-ochre-alpha.vercel.app/demo</a></div>
          <div><strong>Interactive Slide Deck:</strong> <a href="https://sih-ochre-alpha.vercel.app/slides" style="color: #0284c7; text-decoration: none;" target="_blank">https://sih-ochre-alpha.vercel.app/slides</a></div>
          <div><strong>GitHub Repository:</strong> <code class="mono" style="color: #4338ca; font-weight: 700;">https://github.com/Shreyansha790/sih.git</code></div>
        </div>
        <div style="font-size: 11px; color: #64748b; margin-top: 8px; font-style: italic;">
          Tested and deployed with 498 automated integration tests and zero cloud telemetry.
        </div>
      </div>

    </div>

    <!-- Bottom Highlight Banner -->
    <div style="background: #f8fafc; border: 2px solid #e2e8f0; border-radius: 14px; padding: 16px 24px; display: flex; align-items: center; gap: 18px; box-shadow: 0 4px 6px rgba(0,0,0,0.02);">
      <div style="flex-shrink: 0;">{icon_book}</div>
      <div style="font-size: 15px; font-weight: 700; color: #1e293b; line-height: 1.45;">
        Grounded in verified industrial engineering standards, rigorous mathematical physics, and domestic air-gapped sovereignty for India's national energy security.
      </div>
    </div>

  </div>

  <div class="slide-footer">
    <span>6</span>
    <span>@SIH Idea submission</span>
    <span>Team Interesting</span>
  </div>
</div>

</body>
</html>
"""

# Save master HTML
# Save master HTML
master_html_path = os.path.join(SCRATCH_DIR, "slides_master.html")
with open(master_html_path, "w", encoding="utf-8") as f:
    f.write(slides_html)

# Create enhanced interactive version with floating toolbar
nav_toolbar_css = """
  .deck-nav {
    position: fixed;
    top: 14px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 99999;
    background: rgba(15, 23, 42, 0.92);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 9999px;
    padding: 8px 18px;
    display: flex;
    align-items: center;
    gap: 16px;
    box-shadow: 0 16px 36px -6px rgba(0, 0, 0, 0.5);
    max-width: 95vw;
  }
  .deck-nav-left { display: flex; align-items: center; gap: 8px; }
  .deck-nav-badge { background: #2563eb; color: #fff; font-weight: 800; font-size: 11px; padding: 3px 8px; border-radius: 6px; letter-spacing: 0.05em; }
  .deck-nav-title { color: #f1f5f9; font-weight: 700; font-size: 12.5px; white-space: nowrap; }
  .deck-nav-pills { display: flex; align-items: center; gap: 6px; border-left: 1px solid rgba(255,255,255,0.15); border-right: 1px solid rgba(255,255,255,0.15); padding: 0 12px; }
  .pill-btn { color: #94a3b8; text-decoration: none; font-size: 11.5px; font-weight: 600; padding: 4px 8px; border-radius: 6px; transition: all 0.15s; white-space: nowrap; }
  .pill-btn:hover { color: #ffffff; background: rgba(255, 255, 255, 0.1); }
  .deck-nav-actions { display: flex; align-items: center; gap: 8px; }
  .deck-btn { display: flex; align-items: center; gap: 5px; text-decoration: none; font-size: 11.5px; font-weight: 700; padding: 5px 12px; border-radius: 9999px; border: none; cursor: pointer; transition: all 0.15s; }
  .btn-pptx { background: #ea580c; color: #ffffff; }
  .btn-pptx:hover { background: #c2410c; transform: translateY(-1px); }
  .btn-pdf { background: #dc2626; color: #ffffff; }
  .btn-pdf:hover { background: #b91c1c; transform: translateY(-1px); }
  .btn-print { background: #0284c7; color: #ffffff; }
  .btn-print:hover { background: #0369a1; transform: translateY(-1px); }
  .btn-workbench { background: #10b981; color: #ffffff; }
  .btn-workbench:hover { background: #059669; transform: translateY(-1px); }

  @media print {
    body { background: transparent !important; padding: 0 !important; gap: 0 !important; }
    .deck-nav { display: none !important; }
    .slide { box-shadow: none !important; margin: 0 !important; page-break-after: always !important; }
  }
"""

nav_toolbar_html = """
<div class="deck-nav">
  <div class="deck-nav-left">
    <div class="deck-nav-badge">SIH 2026</div>
    <div class="deck-nav-title">Team Interesting &bull; PS SIH26117</div>
  </div>
  <div class="deck-nav-pills">
    <a href="#slide-1" class="pill-btn">1. Title</a>
    <a href="#slide-2" class="pill-btn">2. Technical</a>
    <a href="#slide-3" class="pill-btn">3. Feasibility</a>
    <a href="#slide-4" class="pill-btn">4. Challenges</a>
    <a href="#slide-5" class="pill-btn">5. Impact</a>
    <a href="#slide-6" class="pill-btn">6. References</a>
  </div>
  <div class="deck-nav-actions">
    <a href="/SIH2026_Idea_Submission_Exact_Template.pptx" download class="deck-btn btn-pptx">
      <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
      PPTX
    </a>
    <a href="/SIH2026_Idea_Submission_Exact_Template.pdf" download class="deck-btn btn-pdf">
      <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg>
      PDF
    </a>
    <button onclick="window.print()" class="deck-btn btn-print">
      <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4H7v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z"/></svg>
      Print
    </button>
    <a href="/" class="deck-btn btn-workbench">
      <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4"/></svg>
      Workbench
    </a>
  </div>
</div>
"""

slides_interactive_html = slides_html.replace("</style>", f"{nav_toolbar_css}\n</style>")
slides_interactive_html = slides_interactive_html.replace("<body>", f"<body>\n{nav_toolbar_html}")

with open(os.path.join(SCRATCH_DIR, "slides_interactive.html"), "w", encoding="utf-8") as f:
    f.write(slides_interactive_html)

os.makedirs(os.path.join(SCRATCH_DIR, "slides"), exist_ok=True)
with open(os.path.join(SCRATCH_DIR, "slides", "index.html"), "w", encoding="utf-8") as f:
    f.write(slides_interactive_html)

with open(os.path.join(ARTIFACT_DIR, "slides_interactive.html"), "w", encoding="utf-8") as f:
    f.write(slides_interactive_html)

print("Saved slides_master.html and slides_interactive.html successfully.")

# ==============================================================================
# 2. CAPTURE HIGH-RES SCREENSHOTS FOR EACH SLIDE (1920x1080)
# ==============================================================================
style_start = slides_html.find("<style>") + len("<style>")
style_end = slides_html.find("</style>")
css_styles = slides_html[style_start:style_end]

slide_images = []
for i in range(1, 7):
    # Slice single slide HTML
    start_tag = f'<div class="slide" id="slide-{i}">'
    start_idx = slides_html.find(start_tag)
    if i < 6:
        next_tag = f'<div class="slide" id="slide-{i+1}">'
        next_idx = slides_html.find(next_tag)
        last_div_idx = slides_html.rfind("</div>", start_idx, next_idx)
        slide_content = slides_html[start_idx:last_div_idx + 6]
    else:
        body_idx = slides_html.find("</body>", start_idx)
        last_div_idx = slides_html.rfind("</div>", start_idx, body_idx)
        slide_content = slides_html[start_idx:last_div_idx + 6]

    single_slide_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
{css_styles}
  body {{ margin: 0; padding: 0; background: #ffffff; width: 1920px; height: 1080px; overflow: hidden; }}
  .slide {{ box-shadow: none; margin: 0; }}
</style>
</head>
<body>
{slide_content}
</body>
</html>"""
    
    temp_html_path = os.path.join(SCRATCH_DIR, f"temp_slide_{i}.html")
    with open(temp_html_path, "w", encoding="utf-8") as f:
        f.write(single_slide_html)
    
    out_png = os.path.join(SCRATCH_DIR, f"slide_{i}.png")
    file_url = f"file:///{os.path.abspath(temp_html_path).replace(os.sep, '/')}"
    cmd = [
        chrome_path,
        "--headless",
        "--disable-gpu",
        "--window-size=1920,1080",
        "--hide-scrollbars",
        "--virtual-time-budget=1000",
        f"--screenshot={out_png}",
        file_url
    ]
    subprocess.run(cmd, check=True)
    
    # Copy to artifact dir
    shutil.copyfile(out_png, os.path.join(ARTIFACT_DIR, f"slide_{i}.png"))
    slide_images.append(out_png)
    print(f"Captured high-res slide_{i}.png")


# ==============================================================================
# 3. BUILD 16:9 FULL-BLEED POWERPOINT PRESENTATION (.PPTX)
# ==============================================================================
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
blank_layout = prs.slide_layouts[6]

for img_path in slide_images:
    slide = prs.slides.add_slide(blank_layout)
    slide.shapes.add_picture(img_path, 0, 0, width=Inches(13.333), height=Inches(7.5))

pptx_path = os.path.join(SCRATCH_DIR, "SIH2026_Idea_Submission_Exact_Template.pptx")
prs.save(pptx_path)
shutil.copyfile(pptx_path, os.path.join(ARTIFACT_DIR, "SIH2026_Idea_Submission_Exact_Template.pptx"))
shutil.copyfile(pptx_path, os.path.join(SCRATCH_DIR, "slides", "SIH2026_Idea_Submission_Exact_Template.pptx"))
print(f"Saved PPTX successfully at: {pptx_path}")

# ==============================================================================
# 4. EXPORT HIGH-QUALITY PDF
# ==============================================================================
pil_images = [Image.open(p).convert("RGB") for p in slide_images]
pdf_path = os.path.join(SCRATCH_DIR, "SIH2026_Idea_Submission_Exact_Template.pdf")
if pil_images:
    pil_images[0].save(pdf_path, save_all=True, append_images=pil_images[1:], quality=95)
    shutil.copyfile(pdf_path, os.path.join(ARTIFACT_DIR, "SIH2026_Idea_Submission_Exact_Template.pdf"))
    shutil.copyfile(pdf_path, os.path.join(SCRATCH_DIR, "slides", "SIH2026_Idea_Submission_Exact_Template.pdf"))
    print(f"Saved PDF successfully at: {pdf_path}")

print("ALL ASSETS GENERATED & COMPILED PERFECTLY!")
