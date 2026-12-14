"""PowerShell entry point: python -m drift."""

import argparse
import json
from pathlib import Path
import sqlite3

from .application import FAULTS, execute, readiness, release_list
from .corpus import CorpusError, MANIFEST, verified_files
from .embeddings import BGE, EmbeddingError
from .index import STORE
from .lifecycle import LifecycleError, metadata, needs_vectors, prepare, switch


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"status": "invalid_request", "reason": "invalid_arguments"}))
        self.exit(2)


def main():
    parser = Arguments(prog="python -m drift", allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=STORE, help="local operator catalog directory")
    commands = parser.add_subparsers(dest="command", required=True)
    corpus = commands.add_parser("corpus").add_subparsers(dest="action", required=True)
    corpus.add_parser("verify").add_argument("--manifest", type=Path, default=MANIFEST)
    index = commands.add_parser("index").add_subparsers(dest="action", required=True)
    for action in ("build", "prepare", "embed"):
        command = index.add_parser(action)
        command.add_argument("--manifest", type=Path, default=MANIFEST)
        if action != "embed":
            command.add_argument("--with-embeddings", action="store_true")
            command.add_argument("--rebuild", action="store_true", help="discard reuse for this build")
    index.add_parser("activate").add_argument("generation")
    index.add_parser("rollback")
    index.add_parser("status")
    request = commands.add_parser("query", allow_abbrev=False)
    request.add_argument("--project", required=True)
    request.add_argument("--version")
    request.add_argument("--mode", choices=["evidence", "answer"], required=True)
    request.add_argument("--query", required=True)
    request.add_argument("--retrieval", choices=["lexical", "dense", "hybrid"], default="lexical")
    request.add_argument("--rrf-k", type=int, default=60)
    request.add_argument("--candidate-depth", type=int, default=20)
    comparison = commands.add_parser("compare", allow_abbrev=False)
    comparison.add_argument("--project", required=True)
    comparison.add_argument("--subject", required=True)
    comparison.add_argument("--version")
    comparison.add_argument("--from", dest="from_version")
    comparison.add_argument("--to", dest="to_version")
    comparison.add_argument("--kind", choices=["default", "template", "capability"])
    commands.add_parser("releases")
    commands.add_parser("health")
    commands.add_parser("ready")
    server = commands.add_parser("serve")
    server.add_argument("--host", choices=["127.0.0.1"], default="127.0.0.1")
    server.add_argument("--port", type=int, choices=range(1, 65536), metavar="PORT", default=8765)
    evaluation = commands.add_parser("eval").add_subparsers(dest="action", required=True)
    qualification = evaluation.add_parser("qualify")
    qualification.add_argument("--dataset", type=Path, required=True)
    qualification.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "corpus":
            result = {"status": "verified", "files": len(verified_files(args.manifest))}
        elif args.command == "index":
            if args.action == "status":
                result = metadata(args.root)
            elif args.action in ("activate", "rollback"):
                result = switch(args.root, generation=getattr(args, "generation", None),
                                rollback=args.action == "rollback")
            else:
                with_vectors = args.action == "embed" or args.with_embeddings or needs_vectors(args.root)
                result = prepare(args.manifest, args.root, adapter=BGE() if with_vectors else None,
                                 rebuild=getattr(args, "rebuild", False))
                if args.action != "prepare":
                    switch(args.root, generation=result["generation"])
                    result["status"] = "embeddings_built" if args.action == "embed" else "built"
        elif args.command == "eval":
            result = {"status": "generation_disabled", "reason": "qualification_no_go"}
        elif args.command == "compare":
            result = execute("comparison", root=args.root, project=args.project, subject=args.subject, version=args.version,
                             from_version=args.from_version, to_version=args.to_version, kind=args.kind)
        elif args.command == "serve":
            try:
                from .web import serve
            except ImportError:
                result = {"status": "application_unavailable", "reason": "install_requirements_app"}
            else:
                serve(args.host, args.port, root=args.root)
                return 0
        elif args.command == "releases":
            result = release_list()
        elif args.command == "health":
            result = {"status": "ok"}
        elif args.command == "ready":
            result = readiness(args.root)
        else:
            result = execute("query", root=args.root, project=args.project, version=args.version, question=args.query,
                             mode=args.mode, retrieval=args.retrieval, rank_constant=args.rrf_k,
                             depth=args.candidate_depth)
    except CorpusError as exc:
        result = {"status": "build_failed", "reason": str(exc)}
    except LifecycleError as exc:
        result = {"status": "build_failed", "reason": str(exc)}
    except EmbeddingError as exc:
        result = {"status": "embeddings_unavailable", "reason": str(exc)}
    except KeyboardInterrupt:
        result = {"status": "build_failed", "reason": "interrupted"}
    except (sqlite3.Error, OSError):
        result = {"status": "build_failed", "reason": "storage_failure"}
    print(json.dumps(result, ensure_ascii=True))
    if args.command == "eval":
        return int(result["status"] != "completed")
    return int(result.get("status") in {*FAULTS, "build_failed", "application_unavailable"})


if __name__ == "__main__":
    raise SystemExit(main())
