"""Loopback-only FastAPI transport and static dashboard."""

from ipaddress import ip_address
import logging
from pathlib import Path
import re
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from .application import FAULTS, execute, log_result, readiness, rejected, release_list
from .index import STORE
from .lab import lab_report


ASSETS = Path(__file__).with_name("dashboard")
LOCAL_HOST = re.compile(r"(?:127\.0\.0\.1|localhost|\[::1\])(?::[0-9]{1,5})?", re.IGNORECASE)
ROLE_HEADERS = {"x-profile", "x-role", "x-user-role", "x-drift-profile", "x-drift-role"}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                               "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
MAX_REQUEST_BYTES = 4096
Version = Annotated[str, Field(max_length=64)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Question(Payload):
    project: Literal["django"] = "django"
    question: str = Field(min_length=1, max_length=512)
    version: Version | None = None


class QueryRequest(Question):
    mode: Literal["evidence", "answer"] = "evidence"
    retrieval: Literal["lexical", "dense", "hybrid"] = "lexical"
    rank_constant: int = Field(60, ge=1, le=1000)
    depth: int = Field(20, ge=5, le=50)


class ComparisonRequest(Payload):
    project: Literal["django"] = "django"
    subject: str = Field(min_length=1, max_length=128)
    version: Version | None = None
    from_version: Version | None = None
    to_version: Version | None = None
    kind: Literal["default", "template", "capability"] | None = None


class Stage(BaseModel):
    stage: str
    us: int
    outcome: str | None = None


class Source(BaseModel):
    project: str
    release: str
    commit: str
    path: str
    heading: str
    line: int
    end_line: int
    byte_span: tuple[int, int]
    url: str | None


class Evidence(BaseModel):
    id: str
    subject: str
    snippet: str
    surface: str
    applies_to: str
    rule: str
    literal_value: JsonValue = None
    event_release: str | None = None
    bm25: float | None = None
    cosine: float | None = None
    rrf: float | None = None
    side: str | None = None
    source: Source


class Result(BaseModel):
    request_id: str
    status: str
    reason: str | None = None
    trace: list[Stage]
    elapsed_us: int


class QueryResult(Result):
    mode: str
    requested_version: str | None = None
    resolved_version: str | None = None
    commit: str | None = None
    view_id: str | None = None
    retrieval_method: str | None = None
    eligible_dense_candidates: int | None = None
    fusion: dict[str, int] | None = None
    evidence: list[Evidence] | None = None
    engine: str | None = None
    answer: str | None = None
    claim: dict[str, JsonValue] | None = None
    citations: list[Evidence] | None = None


class ComparisonSide(BaseModel):
    side: str
    condition: str
    requested_version: str | None
    resolved_version: str | None
    commit: str | None
    status: str
    reason: str | None
    budget: int
    observation: dict[str, JsonValue]
    evidence: list[Evidence]
    trace: list[Stage]
    view_id: str | None = None


class ComparisonResult(Result):
    subject: str
    scope: str | None = None
    kind: str | None = None
    sides: list[ComparisonSide]
    verdict: dict[str, JsonValue] | None = None


class Release(BaseModel):
    version: str
    alias: str
    commit: str


class Releases(BaseModel):
    project: str
    releases: list[Release]


class Health(BaseModel):
    status: str


class Readiness(Health):
    indexed_releases: list[str]
    evidence: str
    deterministic_answers: str
    embeddings: str
    llm_generation: str


def reply(result):
    return JSONResponse(result, status_code=FAULTS.get(result["status"], 200))


def denied(reason, status_code=400):
    result = rejected(reason)
    log_result("http_boundary", result)
    return JSONResponse(result, status_code=status_code)


def local_request(request):
    try:
        client_local = request.client is not None and ip_address(request.client.host).is_loopback
    except ValueError:
        return False
    hosts = request.headers.getlist("host")
    if not client_local or len(hosts) != 1 or not LOCAL_HOST.fullmatch(hosts[0]):
        return False
    origin = request.headers.get("origin")
    return ((origin is None or origin.lower() == f"http://{hosts[0].lower()}")
            and request.headers.get("sec-fetch-site") != "cross-site")


def create_app(root=STORE):
    app = FastAPI(title="DRIFT", version="0.3.0", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if not local_request(request):
            response = denied("loopback_origin_required", 403)
        elif ROLE_HEADERS.intersection(request.headers) or request.query_params:
            response = denied("unexpected_request_fields")
        elif request.method == "POST":
            lengths = request.headers.getlist("content-length")
            if ("transfer-encoding" in request.headers or len(lengths) != 1
                    or not re.fullmatch(r"[0-9]{1,5}", lengths[0]) or int(lengths[0]) > MAX_REQUEST_BYTES):
                response = denied("request_body_limit", 413)
            elif request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                response = denied("json_body_required", 415)
            else:
                response = await safe_call(request, call_next)
        else:
            response = await safe_call(request, call_next)
        response.headers.update(HEADERS)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_body(_request, _error):
        return denied("invalid_body")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(ASSETS / "index.html", media_type="text/html; charset=utf-8")

    @app.get("/assets/styles.css", include_in_schema=False)
    def styles():
        return FileResponse(ASSETS / "styles.css", media_type="text/css; charset=utf-8")

    @app.get("/assets/app.js", include_in_schema=False)
    def javascript():
        return FileResponse(ASSETS / "app.js", media_type="text/javascript; charset=utf-8")

    @app.get("/healthz", response_model=Health)
    def health():
        return {"status": "ok"}

    @app.get("/readyz", response_model=Readiness)
    def ready():
        return reply(readiness(root))

    @app.get("/v1/releases", response_model=Releases)
    def releases():
        return release_list()

    @app.post("/v1/query", response_model=QueryResult)
    def evidence(body: QueryRequest):
        return reply(execute("query", root=root, **body.model_dump()))

    @app.post("/v1/answers", response_model=QueryResult)
    def answers(body: Question):
        return reply(execute("query", root=root, mode="answer", **body.model_dump()))

    @app.post("/v1/compare", response_model=ComparisonResult)
    def comparison(body: ComparisonRequest):
        return reply(execute("comparison", root=root, **body.model_dump()))

    @app.get("/v1/lab")
    def lab():
        try:
            return lab_report()
        except (OSError, ValueError, KeyError, TypeError):
            return reply(rejected("archive_unavailable", "lab_unavailable"))

    return app


async def safe_call(request, call_next):
    try:
        return await call_next(request)
    except Exception:
        result = rejected("application_failure", "internal_error")
        log_result("http_boundary", result)
        return reply(result)


def serve(host, port, *, root=STORE):
    if host != "127.0.0.1":
        raise ValueError("loopback host required")
    import uvicorn
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    uvicorn.run(create_app(root), host=host, port=port, proxy_headers=False, access_log=False,
                server_header=False, http="h11", ws="none", timeout_keep_alive=5)
