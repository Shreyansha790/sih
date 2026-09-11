"""
FastAPI Backend Service for Sovereign AI Workbench.
Exposes REST and SSE endpoints for workflows, RAG, Sandbox, Sovereignty Auditing, and Deliverables.
"""

import json
import os
from typing import Any, Dict, List, Optional, Union
from fastapi import FastAPI, HTTPException, Request, Response, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
from pydantic import BaseModel

from sovereign_workbench.common.schemas import (
    GatewayRequest,
    GatewayResponse,
    GatewayMessage,
    MessageRole,
    ImagePayload,
    ModelProfile,
    TaskType,
    TaskContext,
    IngestDocumentRequest,
    IngestDocumentResponse,
    SearchQuery,
    SearchResponse,
    SandboxExecRequest,
    SandboxExecResult,
    DocxGenerationRequest,
    XlsxGenerationRequest,
    ArtifactMetadata,
    SovereigntyStatusResponse,
    SovereigntyProbeResponse,
)
from sovereign_workbench.orchestrator.workflow_runner import SovereignWorkflowRunner
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.rag.provenance import ProvenanceRegistry
from sovereign_workbench.rag.hybrid_retriever import HybridRetriever
from sovereign_workbench.sandbox.executor import SandboxExecutor
from sovereign_workbench.sandbox.repair_loop import SinglePassRepairEngine
from sovereign_workbench.sandbox.deliverable_gen import DeliverableManager
from sovereign_workbench.auth.auth_service import AuthService, PasswordGenerator, UserProfile, UserRole, SessionToken
from sovereign_workbench.auth.user_store import UserStore
from sovereign_workbench.rag.document_store import get_enterprise_knowledge_store, Department, SecurityClearance
from sovereign_workbench.gateway.telemetry import get_gateway_telemetry_tracker
from sovereign_workbench.sovereign_base import (
    get_sovereign_db,
    get_sovereign_storage,
    get_sovereign_functions,
    get_sovereign_config,
)
from sovereign_workbench.common.logger import get_logger
import base64

logger = get_logger("web_api_service")


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    success: bool
    session: Optional[SessionToken] = None
    error: Optional[str] = None


class GeneratePasswordRequest(BaseModel):
    length: int = 16
    include_symbols: bool = True
    avoid_ambiguous: bool = True


class GeneratePasswordResponse(BaseModel):
    password: str
    length: int
    entropy_bits: float


class CreateUserRequest(BaseModel):
    username: str
    full_name: str
    role: Union[UserRole, str] = UserRole.INSPECTION_ENGINEER
    email: str
    employee_id: str
    password: Optional[str] = None


class CreateRoleRequest(BaseModel):
    role_name: str


class CreateUserResponse(BaseModel):
    user: UserProfile
    generated_password: str


class ResetPasswordRequest(BaseModel):
    username: str
    password: Optional[str] = None


class ResetPasswordResponse(BaseModel):
    username: str
    new_password: str


class RoutePreviewRequest(BaseModel):
    query: str
    task_type: Optional[TaskType] = None
    has_images: bool = False
    profile: Optional[ModelProfile] = None


class WorkflowExecuteRequest(BaseModel):
    query: str
    task_type: Optional[TaskType] = None
    profile: Optional[ModelProfile] = ModelProfile.AUTO
    attached_documents: Optional[List[Dict[str, Any]]] = None
    attached_scans: Optional[List[Dict[str, Any]]] = None


class UploadDocumentRequest(BaseModel):
    filename: str
    content_b64: Optional[str] = None
    content_text: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = "ENGINEERING_MAINTENANCE"
    clearance: Optional[str] = "UNRESTRICTED"
    tags: Optional[List[str]] = None


class UploadDocumentResponse(BaseModel):
    doc_id: str
    filename: str
    title: str
    department: str
    clearance: str
    file_size_bytes: int
    chunk_count: int
    sha256_hash: str


class DbSetDocumentRequest(BaseModel):
    data: Dict[str, Any]
    merge: bool = False


class DbQueryRequest(BaseModel):
    collection: str
    field: Optional[str] = None
    op: Optional[str] = "=="
    value: Optional[Any] = None
    limit: Optional[int] = 50
    order_by: Optional[str] = None
    descending: bool = False


class StorageUploadRequest(BaseModel):
    blob_name: str
    content_b64: Optional[str] = None
    content_text: Optional[str] = None
    content_type: Optional[str] = None
    custom_metadata: Optional[Dict[str, Any]] = None


class ConfigUpdateRequest(BaseModel):
    value: Any
    description: Optional[str] = ""
    updated_by: Optional[str] = "admin"




def create_app() -> FastAPI:
    """Factory function creating the Sovereign AI Workbench FastAPI application."""
    app = FastAPI(
        title="Sovereign AI Workbench API",
        description="Air-Gapped Local Intelligence, Orchestration, RAG, and Sovereignty Auditing",
        version="2.4.0",
    )

    # Allow local origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:8000", "http://127.0.0.1:8000", "*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Core shared state
    auth_service = AuthService()
    user_store = UserStore(auth_service=auth_service)
    auditor = SovereigntyAuditor()
    provenance_registry = ProvenanceRegistry()
    hybrid_retriever = HybridRetriever(provenance_registry=provenance_registry)
    workflow_runner = SovereignWorkflowRunner(
        hybrid_retriever=hybrid_retriever,
        auditor=auditor,
    )
    sandbox_executor = SandboxExecutor()
    repair_engine = SinglePassRepairEngine(sandbox_executor)

    # 1. Web Workbench UI HTML
    @app.get("/", response_class=HTMLResponse)
    @app.get("/workbench", response_class=HTMLResponse)
    async def get_workbench_dashboard():
        from sovereign_workbench.web.dashboard_html import DASHBOARD_HTML
        return HTMLResponse(content=DASHBOARD_HTML, status_code=200)

    # 1b. Authentication & Access Control Endpoints
    @app.post("/api/v1/auth/login", response_model=LoginResponse)
    async def login_user(req: LoginRequest):
        success, profile, err = user_store.authenticate(req.username, req.password)
        if not success or not profile:
            return LoginResponse(success=False, error=err or "Invalid credentials.")
        
        session = auth_service.generate_token(profile)
        return LoginResponse(success=True, session=session)

    @app.post("/api/v1/auth/logout")
    async def logout_user(request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            auth_service.revoke_token(token)
        return {"status": "logged_out"}

    @app.get("/api/v1/auth/me")
    async def get_current_user(request: Request):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing or invalid Authorization header.")
        
        token = auth_header[7:].strip()
        payload = auth_service.validate_token(token)
        if not payload:
            raise HTTPException(status_code=401, detail="Session expired or invalid token.")
        
        user_profile = user_store.get_user(payload.get("sub", ""))
        return {
            "authenticated": True,
            "user": user_profile.model_dump() if user_profile else payload,
        }

    @app.post("/api/v1/auth/generate-password", response_model=GeneratePasswordResponse)
    async def generate_random_password(req: GeneratePasswordRequest, request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") != UserRole.REFINERY_ADMIN.value:
                raise HTTPException(status_code=403, detail="Admin privilege required to generate refinery passwords.")

        pwd = PasswordGenerator.generate(
            length=req.length,
            include_symbols=req.include_symbols,
            avoid_ambiguous=req.avoid_ambiguous,
        )
        entropy = PasswordGenerator.calculate_entropy(pwd)
        return GeneratePasswordResponse(password=pwd, length=len(pwd), entropy_bits=entropy)

    @app.post("/api/v1/auth/users/create", response_model=CreateUserResponse)
    async def create_refinery_user(req: CreateUserRequest, request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") != UserRole.REFINERY_ADMIN.value:
                raise HTTPException(status_code=403, detail="Admin privilege required to provision new personnel.")

        try:
            profile, plain_pwd = user_store.create_user(
                username=req.username,
                full_name=req.full_name,
                role=req.role,
                email=req.email,
                employee_id=req.employee_id,
                password=req.password,
            )
            return CreateUserResponse(user=profile, generated_password=plain_pwd)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/api/v1/auth/users/reset-password", response_model=ResetPasswordResponse)
    async def reset_refinery_user_password(req: ResetPasswordRequest, request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") != UserRole.REFINERY_ADMIN.value:
                raise HTTPException(status_code=403, detail="Admin privilege required to reset employee passwords.")

        try:
            new_pwd = user_store.reset_user_password(req.username, req.password)
            return ResetPasswordResponse(username=req.username, new_password=new_pwd)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

    @app.get("/api/v1/auth/users")
    async def list_refinery_users(request: Request):
        is_admin = False
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") == UserRole.REFINERY_ADMIN.value:
                is_admin = True

        if is_admin:
            records = user_store.list_admin_user_records()
            return {"total_users": len(records), "users": records, "is_admin_view": True}
        else:
            users = [u.model_dump() for u in user_store.list_users()]
            return {"total_users": len(users), "users": users, "is_admin_view": False}

    @app.get("/api/v1/auth/roles")
    async def list_refinery_roles():
        return {"roles": user_store.get_roles()}

    @app.post("/api/v1/auth/roles")
    async def create_refinery_role(req: CreateRoleRequest, request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") != UserRole.REFINERY_ADMIN.value:
                raise HTTPException(status_code=403, detail="Admin privilege required to create new roles.")
        try:
            role = user_store.add_role(req.role_name)
            return {"role": role, "roles": user_store.get_roles()}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.delete("/api/v1/auth/roles/{role_name}")
    async def delete_refinery_role(role_name: str, request: Request):
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and payload.get("role") != UserRole.REFINERY_ADMIN.value:
                raise HTTPException(status_code=403, detail="Admin privilege required to delete roles.")
        try:
            success = user_store.delete_role(role_name)
            if not success:
                raise HTTPException(status_code=404, detail=f"Role '{role_name}' not found.")
            return {"status": "deleted", "role": role_name, "roles": user_store.get_roles()}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # 2. Health & Status
    @app.get("/api/v1/health")
    async def health_check():
        gateway_health = workflow_runner.gateway.check_health()
        return {
            "status": "healthy",
            "sovereign_air_gapped": True,
            "external_egress_count": 0,
            "version": "2.4.0",
            "gateway_mode": gateway_health.get("mode", "live"),
            "local_model_online": gateway_health.get("overall_healthy", False),
            "healthy_providers_count": gateway_health.get("healthy_providers_count", 0),
            "total_providers_count": gateway_health.get("total_providers_count", 0),
        }

    @app.get("/api/v1/gateway/status")
    async def get_gateway_status():
        """Returns live status of registered local models, endpoints, and health."""
        return workflow_runner.gateway.get_gateway_status()

    @app.get("/api/v1/models")
    async def list_available_models():
        """Lists all registered model profiles and their operational parameters."""
        status = workflow_runner.gateway.get_gateway_status()
        return {
            "mode": status.get("mode"),
            "air_gapped": True,
            "models": status.get("providers", {}),
        }

    @app.get("/api/v1/gateway/metrics")
    async def get_gateway_metrics():
        """Returns live aggregate telemetry, model distribution, latency, and VRAM footprints."""
        tracker = get_gateway_telemetry_tracker()
        return tracker.get_metrics_summary()

    @app.post("/api/v1/gateway/metrics/reset")
    async def reset_gateway_metrics():
        """Flushes the in-memory telemetry buffer."""
        tracker = get_gateway_telemetry_tracker()
        tracker.reset()
        return {"status": "reset", "message": "Gateway telemetry buffer reset successfully."}

    @app.post("/api/v1/gateway/route-preview")
    async def preview_model_route(req: RoutePreviewRequest):
        """Simulates autonomous model routing decision and returns detailed rationale."""
        messages = [GatewayMessage(role=MessageRole.USER, content=req.query)]
        if req.has_images:
            messages[0].images = [ImagePayload(mime_type="image/png", file_path="preview.png")]

        target_profile = req.profile if req.profile and req.profile != ModelProfile.AUTO else ModelProfile.AUTO
        g_req = GatewayRequest(
            messages=messages,
            profile=target_profile,
            task_type=req.task_type,
            metadata={"has_images": req.has_images},
        )
        decision = workflow_runner.gateway.router.route(g_req)

        expected_savings_pct = getattr(decision, "expected_token_savings_pct", 0.0)
        recommended_model = getattr(decision, "recommended_model_name", "qwen3:8b")

        return {
            "query": req.query,
            "selected_profile": decision.selected_profile.value,
            "model_name": recommended_model,
            "intent_type": decision.intent.intent_type.value,
            "confidence": decision.intent.confidence,
            "rationale": decision.intent.rationale,
            "detected_markers": decision.intent.detected_markers,
            "detected_domain_markers": decision.intent.detected_markers,
            "complexity": {
                "token_density": decision.complexity.token_density,
                "code_syntax_markers": decision.complexity.code_syntax_markers,
                "reasoning_depth": decision.complexity.reasoning_depth,
                "composite_score": decision.complexity.composite_score,
                "is_high_complexity": decision.complexity.is_high_complexity,
                "is_speculative_candidate": decision.complexity.is_speculative_candidate,
                "arithmetic_density": getattr(decision.complexity, "arithmetic_density", 0.0),
                "token_count": getattr(decision.complexity, "token_count", len(req.query.split())),
                "has_multimodal_attachments": getattr(decision.complexity, "has_multimodal_attachments", req.has_images),
            },
            "is_zero_llm": decision.is_zero_llm,
            "estimated_latency_ms": decision.estimated_latency_ms,
            "estimated_vram_gb": decision.estimated_vram_gb,
            "expected_token_savings": f"{expected_savings_pct:.1f}%",
            "expected_token_savings_pct": expected_savings_pct,
            "speculative_candidate": decision.speculative_candidate,
        }

    @app.get("/api/v1/gateway/route-preview")
    async def preview_model_route_get(
        query: str = "",
        task_type: Optional[TaskType] = None,
        has_images: bool = False,
        profile: Optional[ModelProfile] = None,
    ):
        """GET query support for previewing autonomous model routing decision."""
        req = RoutePreviewRequest(query=query, task_type=task_type, has_images=has_images, profile=profile)
        return await preview_model_route(req)

    # 3. Sovereignty Monitor Endpoints
    @app.get("/api/v1/sovereignty/status", response_model=SovereigntyStatusResponse)
    async def get_sovereignty_status():
        return auditor.get_status()

    @app.get("/api/v1/sovereignty/events")
    async def get_sovereignty_events():
        return {"total_events": len(auditor.events), "events": auditor.events}

    @app.post("/api/v1/sovereignty/probe", response_model=SovereigntyProbeResponse)
    async def trigger_egress_probe():
        return auditor.run_active_egress_probe()

    @app.get("/api/v1/sovereignty/certificate")
    async def get_compliance_certificate():
        return auditor.generate_compliance_certificate()

    # 4. Workflow Execution Endpoints
    @app.post("/api/v1/workflow/execute")
    async def execute_workflow(req: WorkflowExecuteRequest):
        try:
            # Route request to determine optimal model if AUTO
            has_images = bool(req.attached_scans)
            messages = [GatewayMessage(role=MessageRole.USER, content=req.query)]
            if has_images:
                messages[0].images = [
                    ImagePayload(
                        mime_type=s.get("mime_type", "image/png"),
                        file_path=s.get("filename", s.get("file_path", "scan.png")),
                    )
                    for s in (req.attached_scans or [])
                ]

            g_req = GatewayRequest(
                messages=messages,
                profile=req.profile or ModelProfile.AUTO,
                task_type=req.task_type,
                metadata={"has_images": has_images},
            )
            decision = workflow_runner.gateway.router.route(g_req)
            effective_profile = decision.selected_profile if req.profile == ModelProfile.AUTO else req.profile

            logger.info(
                f"ROUTER DECISION: Selected profile [{effective_profile.value}] for query: '{req.query[:60]}...'. "
                f"Rationale: {decision.intent.rationale} (is_zero_llm: {decision.is_zero_llm})"
            )

            ctx = workflow_runner.run_workflow(
                query=req.query,
                task_type=req.task_type,
                model_profile=effective_profile,
                attached_documents=req.attached_documents,
                attached_scans=req.attached_scans,
                output_dir="artifacts",
            )
            return {
                "task_id": ctx.task_id,
                "task_type": ctx.task_type.value if ctx.task_type else "SOP_ANALYSIS",
                "final_state": ctx.state.value,
                "total_tokens_consumed": ctx.total_tokens_consumed,
                "total_tokens_saved": ctx.total_tokens_saved,
                "routing_decision": {
                    "selected_profile": decision.selected_profile.value,
                    "model_name": getattr(decision, "recommended_model_name", "qwen3:8b"),
                    "intent_type": decision.intent.intent_type.value,
                    "confidence": decision.intent.confidence,
                    "rationale": decision.intent.rationale,
                    "detected_markers": decision.intent.detected_markers,
                    "detected_domain_markers": decision.intent.detected_markers,
                    "is_zero_llm": decision.is_zero_llm,
                    "estimated_latency_ms": decision.estimated_latency_ms,
                    "estimated_vram_gb": decision.estimated_vram_gb,
                    "expected_token_savings_pct": getattr(decision, "expected_token_savings_pct", 0.0),
                },
                "execution_artifacts": ctx.execution_artifacts,
                "review_verdicts": ctx.review_verdicts,
                "error_message": ctx.error_message,
            }
        except Exception as e:
            logger.error(f"Error executing workflow: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/v1/workflow/stream")
    async def stream_workflow(req: WorkflowExecuteRequest):
        async def event_generator():
            async for evt in workflow_runner.stream_workflow_events(
                query=req.query,
                task_type=req.task_type,
                model_profile=req.profile,
                attached_documents=req.attached_documents,
                attached_scans=req.attached_scans,
                output_dir="artifacts",
            ):
                yield f"event: {evt['event']}\ndata: {json.dumps(evt['data'])}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    # 5. Enterprise Knowledge Base & RAG Endpoints
    doc_store = get_enterprise_knowledge_store()

    @app.post("/api/v1/rag/documents/upload", response_model=UploadDocumentResponse)
    async def upload_knowledge_document(req: UploadDocumentRequest, request: Request):
        try:
            # Parse raw content bytes
            if req.content_b64:
                content_bytes = base64.b64decode(req.content_b64)
            elif req.content_text:
                content_bytes = req.content_text.encode("utf-8")
            else:
                raise HTTPException(status_code=400, detail="Missing document content (content_b64 or content_text required).")

            dept = Department(req.department) if req.department in [d.value for d in Department] else Department.ENGINEERING_MAINTENANCE
            clearance = SecurityClearance(req.clearance) if req.clearance in [c.value for c in SecurityClearance] else SecurityClearance.UNRESTRICTED

            record = doc_store.ingest_document(
                filename=req.filename,
                content_bytes=content_bytes,
                title=req.title or req.filename,
                department=dept,
                clearance=clearance,
                tags=req.tags,
            )

            return UploadDocumentResponse(
                doc_id=record.doc_id,
                filename=record.filename,
                title=record.title,
                department=record.department.value,
                clearance=record.clearance.value,
                file_size_bytes=record.file_size_bytes,
                chunk_count=record.chunk_count,
                sha256_hash=record.sha256_hash,
            )
        except Exception as e:
            logger.error(f"Error ingesting document: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/v1/rag/documents")
    async def list_knowledge_documents(department: Optional[str] = None):
        dept_enum = Department(department) if department and department in [d.value for d in Department] else None
        docs = doc_store.list_documents(department=dept_enum)
        return {
            "total_documents": len(docs),
            "documents": [d.model_dump() for d in docs],
        }

    @app.delete("/api/v1/rag/documents/{doc_id}")
    async def delete_knowledge_document(doc_id: str):
        success = doc_store.delete_document(doc_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"Document {doc_id} not found.")
        return {"status": "deleted", "doc_id": doc_id}

    @app.post("/api/v1/rag/ingest", response_model=IngestDocumentResponse)
    async def ingest_document(req: IngestDocumentRequest):
        if not os.path.exists(req.filepath):
            raise HTTPException(status_code=404, detail=f"File not found: {req.filepath}")

        with open(req.filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        chunker = HierarchicalChunker(chunk_size=req.chunk_size, chunk_overlap=req.chunk_overlap)
        chunks = chunker.chunk_document(
            text=content,
            doc_id=req.doc_id or os.path.basename(req.filepath),
            doc_name=os.path.basename(req.filepath),
        )
        hybrid_retriever.index_chunks(chunks)

        return IngestDocumentResponse(
            doc_id=req.doc_id or os.path.basename(req.filepath),
            doc_name=os.path.basename(req.filepath),
            doc_hash=chunks[0].doc_hash if chunks else "",
            total_chunks=len(chunks),
            total_tokens=sum(c.token_count for c in chunks),
            chunk_ids=[c.chunk_id for c in chunks],
        )

    @app.post("/api/v1/rag/search", response_model=SearchResponse)
    async def search_rag(query_req: SearchQuery, request: Request):
        # Extract user role from bearer token if present
        user_role = "INSPECTION_ENGINEER"
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and "role" in payload:
                user_role = payload["role"]

        return hybrid_retriever.search(
            query=query_req.query,
            top_k=query_req.top_k,
            alpha=query_req.alpha,
            min_relevance_threshold=query_req.min_relevance_threshold,
            filter_doc_ids=query_req.filter_doc_ids,
        )

    @app.post("/api/v1/rag/search-rbac")
    async def search_rag_rbac(query_req: SearchQuery, request: Request):
        user_role = "INSPECTION_ENGINEER"
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = auth_service.validate_token(auth_header[7:].strip())
            if payload and "role" in payload:
                user_role = payload["role"]

        results = doc_store.search_with_rbac(
            query=query_req.query,
            user_role=user_role,
            top_k=query_req.top_k or 5,
        )
        return {
            "query": query_req.query,
            "user_role": user_role,
            "total_hits": len(results),
            "chunks": results,
        }

    # 6. Sandbox Execution Endpoint
    @app.post("/api/v1/sandbox/execute", response_model=SandboxExecResult)
    async def execute_sandbox(req: SandboxExecRequest):
        initial = sandbox_executor.execute(req.code, timeout_seconds=req.timeout_seconds, input_files=req.input_files)
        if not initial.success and req.auto_repair:
            return repair_engine.diagnose_and_repair(req.code, initial, timeout_seconds=req.timeout_seconds)
        return initial

    # 7. Deliverables Endpoints
    @app.post("/api/v1/deliverables/docx", response_model=ArtifactMetadata)
    async def generate_docx(req: DocxGenerationRequest):
        return DeliverableManager.generate_docx_approval_note(req, output_dir="artifacts")

    @app.post("/api/v1/deliverables/xlsx", response_model=ArtifactMetadata)
    async def generate_xlsx(req: XlsxGenerationRequest):
        return DeliverableManager.generate_xlsx_audit_workbook(req, output_dir="artifacts")

    # 8. SovereignBase BaaS (Firebase Alternative) Endpoints
    s_db = get_sovereign_db()
    s_storage = get_sovereign_storage()
    s_config = get_sovereign_config()

    # --- SovereignStore (Firestore clone) ---
    @app.get("/api/v1/sovereign-base/collections")
    async def list_db_collections():
        return {"collections": s_db.list_collections()}

    @app.get("/api/v1/sovereign-base/collections/{col_name}")
    async def get_db_collection_docs(col_name: str):
        docs = s_db.collection(col_name).get()
        return {
            "collection": col_name,
            "total_documents": len(docs),
            "documents": [d.model_dump() for d in docs],
        }

    @app.get("/api/v1/sovereign-base/collections/{col_name}/{doc_id}")
    async def get_db_document(col_name: str, doc_id: str):
        snap = s_db.collection(col_name).doc(doc_id).get()
        if not snap.exists:
            raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found in '{col_name}'.")
        return snap.model_dump()

    @app.post("/api/v1/sovereign-base/collections/{col_name}/{doc_id}")
    async def set_db_document(col_name: str, doc_id: str, req: DbSetDocumentRequest):
        snap = s_db.collection(col_name).doc(doc_id).set(req.data, merge=req.merge)
        return snap.model_dump()

    @app.delete("/api/v1/sovereign-base/collections/{col_name}/{doc_id}")
    async def delete_db_document(col_name: str, doc_id: str):
        success = s_db.collection(col_name).doc(doc_id).delete()
        if not success:
            raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
        return {"status": "deleted", "doc_id": doc_id, "collection": col_name}

    @app.post("/api/v1/sovereign-base/query")
    async def query_db_collection(req: DbQueryRequest):
        col_ref = s_db.collection(req.collection)
        if req.field and req.value is not None:
            q = col_ref.where(req.field, req.op or "==", req.value)
        else:
            q = col_ref.order_by(req.order_by, descending=req.descending) if req.order_by else col_ref
        
        if req.order_by and req.field:
            q = q.order_by(req.order_by, descending=req.descending)
        if req.limit:
            q = q.limit(req.limit)

        results = q.get() if hasattr(q, "get") else col_ref.get()
        return {
            "collection": req.collection,
            "total_matches": len(results),
            "documents": [d.model_dump() for d in results],
        }

    # --- SovereignStorage (Cloud Storage clone) ---
    @app.get("/api/v1/sovereign-base/storage/buckets")
    async def list_storage_buckets():
        return {"buckets": s_storage.list_buckets()}

    @app.get("/api/v1/sovereign-base/storage/buckets/{bucket_name}")
    async def list_bucket_blobs(bucket_name: str):
        blobs = s_storage.bucket(bucket_name).list_blobs()
        return {
            "bucket": bucket_name,
            "total_files": len(blobs),
            "files": [b.model_dump() for b in blobs],
        }

    @app.post("/api/v1/sovereign-base/storage/buckets/{bucket_name}/upload")
    async def upload_bucket_blob(bucket_name: str, req: StorageUploadRequest):
        if req.content_b64:
            data = base64.b64decode(req.content_b64)
        elif req.content_text:
            data = req.content_text.encode("utf-8")
        else:
            raise HTTPException(status_code=400, detail="content_b64 or content_text required.")

        meta = s_storage.bucket(bucket_name).upload_bytes(
            blob_name=req.blob_name,
            data=data,
            content_type=req.content_type,
            custom_metadata=req.custom_metadata,
        )
        return meta.model_dump()

    @app.delete("/api/v1/sovereign-base/storage/buckets/{bucket_name}/{blob_name}")
    async def delete_bucket_blob(bucket_name: str, blob_name: str):
        success = s_storage.bucket(bucket_name).delete_blob(blob_name)
        if not success:
            raise HTTPException(status_code=404, detail=f"Blob '{blob_name}' not found in '{bucket_name}'.")
        return {"status": "deleted", "blob_name": blob_name, "bucket": bucket_name}

    # --- SovereignConfig (Remote Config clone) ---
    @app.get("/api/v1/sovereign-base/config")
    async def get_all_remote_config():
        params = s_config.get_all_parameters()
        return {
            "total_parameters": len(params),
            "parameters": {k: v.model_dump() for k, v in params.items()},
        }

    @app.post("/api/v1/sovereign-base/config/{key}")
    async def update_remote_config(key: str, req: ConfigUpdateRequest):
        param = s_config.set_parameter(
            key=key,
            value=req.value,
            description=req.description or "",
            updated_by=req.updated_by or "admin",
        )
        return param.model_dump()

    @app.delete("/api/v1/sovereign-base/config/{key}")
    async def delete_remote_config(key: str):
        success = s_config.delete_parameter(key)
        if not success:
            raise HTTPException(status_code=404, detail=f"Config key '{key}' not found.")
        return {"status": "deleted", "key": key}

    @app.get("/api/v1/sovereign-base/storage/buckets/{bucket_name}/{blob_name}/download")
    async def download_bucket_blob(bucket_name: str, blob_name: str):
        data = s_storage.bucket(bucket_name).download_bytes(blob_name)
        if data is None:
            raise HTTPException(status_code=404, detail=f"Blob '{blob_name}' not found in '{bucket_name}'.")
        from starlette.responses import Response
        return Response(content=data, media_type="application/octet-stream", headers={
            "Content-Disposition": f'attachment; filename="{blob_name}"'
        })

    @app.get("/api/v1/artifacts/{artifact_filename}")
    async def get_artifact(artifact_filename: str):
        file_path = os.path.join("artifacts", artifact_filename)
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Artifact file not found.")
        return FileResponse(file_path, filename=artifact_filename)

    # --- 9. Multimodal P&ID Vision & Schematic Analysis Endpoints ---
    from sovereign_workbench.vision.pid_analyzer import get_pid_analyzer, PIDAnalysisResult

    vision_analyzer = get_pid_analyzer()

    @app.post("/api/v1/vision/analyze-pid", response_model=PIDAnalysisResult)
    async def analyze_pid_endpoint(request: Request):
        content_type = request.headers.get("content-type", "")
        drawing_id = None
        drawing_title = None
        input_data = ""

        filename = None
        if "multipart/form-data" in content_type:
            form = await request.form()
            try:
                drawing_id = form.get("drawing_id")
                drawing_title = form.get("drawing_title")
                file_item = form.get("file")
                if file_item is not None and hasattr(file_item, "read"):
                    input_data = await file_item.read()
                    filename = getattr(file_item, "filename", None)
                    if hasattr(file_item, "close"):
                        await file_item.close()
                elif "image_base64" in form:
                    input_data = str(form["image_base64"])
                if not filename and "filename" in form:
                    filename = str(form["filename"])
            finally:
                if hasattr(form, "close"):
                    await form.close()
        else:
            try:
                body = await request.json()
                if isinstance(body, dict):
                    input_data = (
                        body.get("image_base64")
                        or body.get("image")
                        or body.get("svg")
                        or body.get("file_path")
                        or body.get("raw_data")
                        or ""
                    )
                    drawing_id = body.get("drawing_id")
                    drawing_title = body.get("drawing_title")
                    filename = body.get("filename")
                else:
                    input_data = body
            except Exception:
                raw_body = await request.body()
                input_data = raw_body

        result = vision_analyzer.analyze_pid(
            input_data=input_data,
            drawing_id=drawing_id,
            drawing_title=drawing_title,
            filename=filename,
        )
        return result

    @app.get("/api/v1/vision/pids")
    async def list_analyzed_pids_endpoint():
        history = vision_analyzer.get_history()
        return {
            "total_pids": len(history),
            "pids": history,
        }

    @app.get("/api/v1/vision/sample-pid", response_model=PIDAnalysisResult)
    async def get_sample_pid_endpoint():
        return vision_analyzer.get_sample_pid()

    return app


app = create_app()
