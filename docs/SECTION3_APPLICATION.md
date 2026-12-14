# Section 3 application

DRIFT serves version-aware Django evidence, bounded G3 answers, and structured comparisons through a Windows-native loopback application. The browser also presents the reviewed public development experiments. The hosted and local LLM implementations remain offline research artifacts. The release retains BM25 as default and exposes the existing dense and hybrid rankings as explicit evidence-search options.

## Kun architecture critique

The product's value is visible when a developer can reconcile a result with a pinned passage or understand an abstention. Kun recommended one shared request boundary, exact G3 evidence for structured facts, a small static client, and archived experiments with denominators and failure examples. DRIFT adopted those choices. The dashboard shows relevance, exact citation attribution, and semantic support separately. The lab projects fixed, hash-checked public receipts. It accepts no dataset or path from browser input.

The independent post-implementation review found that removal queries could exclude conflicting positives, and a value request about a qualified name or private source could be misread as a framework request. The final request boundary checks contradictory eligible evidence and rejects unsupported subjects and requested scopes. It also limits dense/hybrid to one in-flight embedding request and preserves archived bytes across Windows Git line-ending settings. Tests cover those application boundaries. The evaluator, ranking logic and archived outputs retain their original code or data.

## Start on Windows

From `W:\DRIFT`, use the existing project-local CPython 3.12 environment and the pinned Windows x64 lock.

```powershell
$DriftPython = '.\.drift\retrieval-venv\Scripts\python.exe'
& $DriftPython -m pip install --require-hashes -r requirements-app.txt
& $DriftPython -m drift serve --host 127.0.0.1 --port 8765
```

Open [the dashboard](http://127.0.0.1:8765). Keep the server terminal open. Stop a foreground launch with Ctrl+C. The application uses FastAPI 0.168.1 and Uvicorn 0.57.0 without optional cloud CLI or WebSocket extras. The 14 approved wheel hashes matched PyPI metadata. Installation reused the two matching dependencies already present. [FastAPI manual deployment](https://fastapi.tiangolo.com/deployment/manually/) · [Uvicorn socket settings](https://uvicorn.dev/settings/#socket-binding)

The working corpus and active indexes are already available locally. For a clean local rebuild, verify pinned sources with `python -m drift corpus verify`, build with `python -m drift index build`, and build vectors with `python -m drift index embed` if the existing approved BGE artifacts and retrieval dependencies are available. A replacement lexical generation needs its own bound vector sidecars. BM25 and G3 work without the optional embedding artifacts. The setup checks do not download models.

## API and CLI

| Route | Purpose |
| --- | --- |
| `POST /v1/query` | Ranked evidence, with `retrieval` of `lexical`, `dense`, or `hybrid` |
| `POST /v1/answers` | G3 exact structured answer or explicit abstention |
| `POST /v1/compare` | Two release selectors or a framework/template comparison with one selector |
| `GET /v1/releases` | Pinned versions, aliases, and commit hashes |
| `GET /healthz`, `GET /readyz` | Liveness and readiness for evidence, G3 and optional embeddings |
| `GET /v1/lab` | Reviewed public archives and provisional development metrics |
| `GET /openapi.json` | Typed API schema |

```powershell
$Base = 'http://127.0.0.1:8765'
Invoke-RestMethod "$Base/readyz"
Invoke-RestMethod "$Base/v1/query" -Method Post -ContentType 'application/json' -Body '{"version":"5.0","question":"What is the default for USE_TZ?"}'
Invoke-RestMethod "$Base/v1/answers" -Method Post -ContentType 'application/json' -Body '{"version":"4.2","question":"What is the default for USE_TZ?"}'
Invoke-RestMethod "$Base/v1/compare" -Method Post -ContentType 'application/json' -Body '{"subject":"USE_TZ","from_version":"4.2","to_version":"5.0"}'
& $DriftPython -m drift query --project django --version 4.2 --mode answer --query 'What is the default for USE_TZ?'
& $DriftPython -m drift compare --project django --subject USE_TZ --from 4.2 --to 5.0
```

The live examples returned two ranked and pinned Django 5.0.0 passages for `USE_TZ = True`, a G3 Django 4.2.0 framework value of `False`, and the two-sided `changed_value` verdict. An unsupported patch returned `unknown_version`. HTTP 200 represents completed domain outcomes. Malformed requests produce a sanitized 400, foreign origins a 403, and unavailable artifacts a 503. The canonical evidence contains release, applicability, source commit, path, heading, line span and byte span.

G3 verifies exact settings, generated template values, and explicitly dated introduction/removal records. It does not interpret arbitrary prose, project overrides, private sources, or unrelated qualified symbols. Comparisons pin each side independently and use explicit evidence of a change or dated event. Dense and hybrid use the existing CPU BGE stack, retain per-request vector verification, and may be slower on cold calls. Readiness reports embedding artifact presence. A retrieval call verifies their binding and integrity.

## Boundary and archived experiments

The server accepts loopback clients and valid local hosts, and rejects foreign browser origins, requested role overrides, query-string overrides, and out-of-contract input fields. It limits JSON body size and disables Uvicorn access logging. Application logs contain bounded status codes, request IDs, and stage durations. The dashboard loads local assets under a same-origin content policy. Source excerpts are displayed as text. No API key, local artifact path, private index data, raw prompt, or provider error body is exposed through lab or telemetry.

Historical entry points remain documented for reproducibility. They have no live API route or UI action.

| Historical interface | Purpose |
| --- | --- |
| `python -m evals.replay_g0 --help` | Original frozen local Qwen replay |
| `python -m evals.requalify_generation --help` | Historical local prose, selection and deterministic controls |
| `python -m evals.qualify_groq --help` | Historical hosted preflight and receipt evaluation |
| `python -m evals.diagnose_groq --help`, `python -m evals.continue_groq --help` | Bounded diagnostic and completed continuation receipts |

Live LLM runs are closed for this release. `python -m drift eval qualify` continues to report `generation_disabled`. The preserved hosted ledger remains at 41 attempts. The live API and lab emit public archived measurements only.

## Validation and release handoff

Development reruns wrote new files under `.drift/section3-rechecks`. BM25 reproduced **21/22** established answerable questions with a gold passage in the top five. Structured comparisons passed **12/12** with **29/29** expected source occurrences. The dense ablation rerun reproduced **21/22** top-five hits for R0, R2 and R3 on established cases. Dense and hybrid each hit **6/11** answerable provisional challenge cases, with zero wrong-version returns in the serving methods. The intentionally mixed-release R1 remained offline. Local, original hosted, and continuation outcomes were re-scored from archived receipts without LLM inference.

The full suite passed 92 deterministic tests, including all 84 existing behaviors, and Python compilation and JavaScript syntax checks passed. Ten live HTTP checks covered normal responses, rejected role and origin, and the absent hosted route. Edge passed 20 desktop and mobile interaction checks with zero browser exceptions and loopback-only requests. Six screenshots and the live API examples are available in the ignored local results directories. The audit confirmed unchanged prior receipts, model weights, corpus and hosted ledger.

The next release-hardening task is a clean Windows rebuild and rollback exercise. Validate repeatable dependency and corpus setup, activation failure recovery, and vector rebinding on a fresh local store before release gates.
