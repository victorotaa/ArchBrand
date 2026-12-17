#!/usr/bin/env python3
"""Triagem local e validação de um manifesto. Não executa Git nem publica."""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from hashlib import sha256

POLICY = json.loads(Path(__file__).resolve().parents[1].joinpath("policy.json").read_text(encoding="utf-8"))
HOT = set(POLICY["journals"])
BLOCKED = {int(k): v for k, v in POLICY["blocked"].items()}
SHA = re.compile(r"[0-9a-f]{40}")


def extract(raw):
    if isinstance(raw, list):
        return raw
    if raw.get("errors"):
        raise ValueError("GraphQL retornou erros")
    if raw["data"]["repository"].get("nameWithOwner") != POLICY["repository"]:
        raise ValueError("origem diferente da política")
    conn = raw["data"]["repository"]["pullRequests"]
    rows = conn["nodes"]
    if conn.get("pageInfo", {}).get("hasNextPage") or conn["totalCount"] != len(rows):
        raise ValueError("fila paginada: reunir todas as páginas")
    return rows


def lane(paths, title):
    if any(f.startswith((".github/workflows/", "supabase/migrations/", "infra/")) for f in paths):
        return "infra"
    if all(f.startswith(("tests/", "test/")) for f in paths):
        return "testes"
    if all(f.endswith(".md") for f in paths):
        return "docs"
    if any(f.startswith((".agents/", ".claude/")) for f in paths):
        return "agentes"
    return "codigo-dados"


def classify(raw, plan=None):
    rows = {}
    heads = defaultdict(list)
    fingerprint = []
    files = defaultdict(set)
    flags = defaultdict(list)
    lanes = defaultdict(list)
    for p in extract(raw):
        n = p["number"]
        if type(n) is not int or n <= 0 or n in rows:
            raise ValueError(f"PR inválido ou duplicado: {n}")
        rows[n] = p
        heads[p["headRefName"]].append(n)
        f = p["files"]
        nodes = f["nodes"] if isinstance(f, dict) else f
        paths = {item["path"] for item in nodes}
        total = p.get("changedFiles", f.get("totalCount") if isinstance(f, dict) else None)
        if isinstance(f, dict) and (f.get("pageInfo", {}).get("hasNextPage")
                                   or f.get("totalCount", total) != total):
            flags[n].append("arquivos-paginados")
        if not paths or type(total) is not int or total != len(paths) or len(paths) != len(nodes):
            flags[n].append("arquivos-incompletos")
        if not all(isinstance(path, str) and path for path in paths):
            raise ValueError(f"caminho inválido em #{n}")
        fingerprint.append([n, p["baseRefName"], p.get("baseRefOid"), p["headRefName"],
                            p.get("headRefOid"), p.get("state"), p.get("isDraft"),
                            p.get("mergeable"), p["title"], p.get("isCrossRepository"), total, sorted(paths)])
        for path in paths:
            files[path].add(n)
        lanes[lane(paths, p["title"])].append(n)
        if p.get("isCrossRepository") is not False:
            flags[n].append("fork-ou-origem-incerta")
        if p.get("state") != "OPEN":
            flags[n].append("estado-nao-aberto")
        if p.get("isDraft") is not False:
            flags[n].append("draft-ou-indefinido")
        if p.get("mergeable") != "MERGEABLE":
            flags[n].append("merge:" + str(p.get("mergeable", "UNKNOWN")))
        if n in BLOCKED:
            flags[n].append(BLOCKED[n])
        if not all(SHA.fullmatch(p.get(k) or "") for k in ("baseRefOid", "headRefOid")):
            flags[n].append("sha-incompleto")
    parents = {}
    for n, p in rows.items():
        base = p["baseRefName"]
        if base != "main":
            matches = heads[base]
            if len(matches) != 1:
                flags[n].append("base-ausente-ou-ambigua")
            else:
                parent = parents[n] = matches[0]
                if p.get("baseRefOid") != rows[parent].get("headRefOid"):
                    flags[n].append("base-desatualizada")
    for n in sorted(rows):
        seen = {n}
        cur = n
        while cur in parents:
            cur = parents[cur]
            if cur in seen:
                flags[n].append("ciclo-de-bases")
                break
            seen.add(cur)
            if any(not v.startswith("base-bloqueada:") for v in flags.get(cur, [])):
                flags[n].append(f"base-bloqueada:{cur}")
                break
    neighbors = defaultdict(set)
    overlaps = {}
    for path, ids in sorted(files.items()):
        if len(ids) > 1 and path not in HOT:
            overlaps[path] = sorted(ids)
            for n in ids:
                neighbors[n].update(ids - {n})
    out = {
        "snapshot": sha256(json.dumps([POLICY, sorted(fingerprint)], sort_keys=True).encode()).hexdigest(),
        "repository": POLICY["repository"],
        "total": len(rows), "draft": sum(p.get("isDraft") is True for p in rows.values()),
        "mergeability": dict(Counter(p.get("mergeable", "UNKNOWN") for p in rows.values())),
        "conflicting": sum(p.get("mergeable") == "CONFLICTING" for p in rows.values()),
        "lanes": {k: sorted(v) for k, v in lanes.items()},
        "hot_files": sorted(((f, len(ns)) for f, ns in files.items()), key=lambda x: (-x[1], x[0]))[:12],
        "stacked": [{"n": n, "base": p["baseRefName"], "parent": parents.get(n)}
                    for n, p in sorted(rows.items()) if p["baseRefName"] != "main"],
        "overlaps": overlaps, "blocked": {n: v for n, v in flags.items() if v},
        "most_coupled": sorted(((n, len(neighbors[n])) for n in rows), key=lambda x: (-x[1], x[0]))[:20],
        "review_only": sorted(n for n in rows if not flags.get(n)),
        "status": "INVENTORY_ONLY",
    }
    if plan is None:
        return out
    if not isinstance(plan, dict):
        raise ValueError("manifesto inválido")
    errors = []
    if not isinstance(raw, dict):
        errors.append("lista avulsa serve apenas para inventário, exigir envelope GraphQL completo")
    if plan.get("repository") != POLICY["repository"]:
        errors.append("repositório divergente")
    if any("arquivos-" in reason for reasons in flags.values() for reason in reasons):
        errors.append("inventário de arquivos incompleto")
    if plan.get("snapshot") != out["snapshot"]:
        errors.append("inventário divergente do manifesto")
    selected = plan["prs"]
    if not isinstance(selected, list) or not all(type(i["number"]) is int for i in selected):
        raise ValueError("lista de PRs inválida")
    ids = [item["number"] for item in selected]
    if not 1 <= len(ids) <= 12 or len(set(ids)) != len(ids):
        errors.append("lote vazio, repetido ou acima de 12 PRs")
    if not SHA.fullmatch(plan.get("main") or "") or plan.get("total") != len(rows):
        errors.append("main ou total da fila inválido")
    done = set()
    for item in selected:
        n = item["number"]
        if n not in rows:
            errors.append(f"#{n} ausente")
            continue
        p = rows[n]
        if flags.get(n):
            errors.append(f"#{n} bloqueado: {flags[n]}")
        if not isinstance(item.get("evidence"), str) or not item["evidence"].strip():
            errors.append(f"#{n} sem referência da autorização")
        deps = item.get("requires", [])
        if not isinstance(deps, list) or any(type(d) is not int for d in deps):
            raise ValueError("dependências inválidas")
        if item.get("authorized") is not True or item.get("head") != p.get("headRefOid"):
            errors.append(f"#{n} sem autorização explícita para o SHA")
        if p["baseRefName"] == "main" and p.get("baseRefOid") != plan.get("main"):
            errors.append(f"#{n} base main divergente")
        if n in parents and parents[n] not in done:
            errors.append(f"#{n} requer #{parents[n]} antes")
        for dep in item.get("requires", []):
            if dep not in done:
                errors.append(f"#{n} requer #{dep} antes")
        done.add(n)
    for path, ns in overlaps.items():
        shared = sorted(set(ns) & done)
        if len(shared) < 2:
            continue
        if path in POLICY["exclusive"]:
            errors.append(f"{path}: consolidar em uma única alteração antes do lote {shared}")
        elif not isinstance(plan.get("resolutions", {}).get(path), str) or not plan["resolutions"][path].strip():
            errors.append(f"{path}: falta resolução para {shared}")
    out.update(status="BLOCKED" if errors else "REVIEW_REQUIRED", errors=errors, order=ids)
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--plan", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    try:
        if args.out and args.out.resolve() in {p.resolve() for p in (args.input, args.plan) if p}:
            raise ValueError("saída não pode sobrescrever entrada")
        plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else None
        if args.plan and not isinstance(plan, dict):
            raise ValueError("manifesto inválido")
        data = classify(json.loads(args.input.read_text(encoding="utf-8")), plan)
        payload = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
        if args.out:
            args.out.write_text(payload + "\n", encoding="utf-8")
        else:
            print(payload)
        return 2 if data["status"] == "BLOCKED" else 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
