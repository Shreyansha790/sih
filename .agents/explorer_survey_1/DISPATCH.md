# Dispatch: Survey Explorer 1 (R1 & R2 Focus)

## Objective
Analyze ORIGINAL_REQUEST.md, system capabilities, and technical architecture for:
- R1: Local Model Gateway (profiles: Fast general, Deep Reasoner/Coder, Vision, Offline Mock Provider) and Adaptive LLM Efficiency Engine (zero-LLM deterministic tool avoidance, context pruning, semantic deduplication, task-aware compression, token/latency accounting).
- R2: Agent Orchestrator & State Machine (RECEIVED -> CLASSIFY -> PLAN -> PREPARE -> OPTIMIZE -> EXECUTE -> REVIEW -> COMPLETE, bounded retries, cycle detection, call budgets, step caps).

## Scope Boundaries
Read-only investigation and architectural mapping. Do NOT write production source code.

## Requirements
Produce a comprehensive architectural analysis and feature breakdown in your working directory `analysis.md` and complete handoff in `handoff.md`.
Include:
- Component contracts & APIs
- Algorithms for context pruning, semantic deduplication, and zero-LLM deterministic routing
- State machine transition table and anti-loop safeguards
- Offline mock provider design for standalone, deterministic testing
