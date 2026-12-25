"""SkillHub v1 envelope. Both repositories keep this trusted validator locally."""

import hashlib
import json
import re

ID = r"(development|runtime)/([a-z0-9]+(?:-[a-z0-9]+)*)"
LIMIT = 256 * 1024
RULE = "sorted-json-utf8-v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate key")
    return result


def parse(data):
    return json.loads(data, object_pairs_hook=unique)


def encode(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def split(sid):
    match = re.fullmatch(ID, sid)
    require(match and len(match[2]) <= 64, f"invalid skill id {sid}")
    return match.groups()


def validate(sid, files):
    """Archive is the canonical path -> exact UTF-8 text map. All modes fixed 100644."""
    kind, name = split(sid)
    require(len(files) <= 32 and len(encode(files)) <= LIMIT, "package limit")
    permitted = {"SKILL.md", "manifest.yaml", "evals/cases.json"}
    if kind == "development":
        permitted.add("agents/openai.yaml")
    for path, content in files.items():
        require(
            path in permitted or re.fullmatch(r"(references|assets)/[a-z0-9_-]+\.(md|txt)", path),
            f"invalid path {path}",
        )
        require(
            "\0" not in content and not content.startswith("#!") and "\r" not in content,
            "require LF text only",
        )
        if path == "agents/openai.yaml":
            require(
                re.fullmatch(
                    r'interface:\n  display_name: "[^"\n]+"\n  short_description: "[^"\n]+"\n'
                    r'  default_prompt: "[^"\n]+"\n?',
                    content,
                )
                and f"${name}" in content,
                "use interface strings only, no assistant dependencies",
            )
        if path.endswith(".md"):
            for target in re.findall(r"\]\(([^)]*)\)", content):
                require(target in files and "/" not in path, f"invalid link {target}")
            require(
                not re.search(r"(?im)^\s*\[[^\]]+\]:|<\s*(?:a|img|script)\b", content),
                "use relative inline links",
            )
    text = files["SKILL.md"]
    meta = re.fullmatch(r"---\nname: ([\w-]+)\ndescription: ([^\n]+)\n---\n(.+)", text, re.DOTALL)
    require(
        meta and meta[1] == name and 0 < len(meta[2].strip()) <= 1024 and meta[3].strip(),
        "check name/description/body",
    )
    m = parse(files["manifest.yaml"])
    require(
        set(m)
        == {
            "schema_version",
            "skill_id",
            "version",
            "kind",
            "owner",
            "tags",
            "requires",
            "tools",
            "data_class",
            "evals",
        },
        "check manifest fields/dependencies",
    )
    require(
        type(m["schema_version"]) is int
        and m["schema_version"] == 1
        and m["skill_id"] == sid
        and m["kind"] == kind,
        "check id/kind/schema",
    )
    require(
        re.fullmatch(r"\d+\.\d+\.\d+", m["version"])
        and re.fullmatch("[a-z][a-z0-9-]*", m["owner"]),
        "check version/owner",
    )
    req = m["requires"]
    require(
        set(req) == {"host", "host_contract", "tool_contract", "capabilities"}
        and all(
            isinstance(req[k], str) and req[k] for k in ("host", "host_contract", "tool_contract")
        ),
        "check host contract/dependencies",
    )
    for values in (m["tags"], m["tools"], req["capabilities"]):
        require(
            isinstance(values, list)
            and len(set(values)) == len(values)
            and all(re.fullmatch("[a-z][a-z0-9_-]*", v) for v in values),
            "check tags/tools/capabilities",
        )
    require(
        req["capabilities"] and m["data_class"] == "synthetic" and m["evals"] == "evals/cases.json",
        "check capabilities/data/evals",
    )
    cases = parse(files[m["evals"]])
    require(
        isinstance(cases, list) and {c["select"] for c in cases} == {True, False},
        "need positive and negative cases",
    )
    require(
        all(
            type(c["select"]) is bool
            and all(isinstance(c[k], str) and c[k].strip() for k in ("input", "expect"))
            for c in cases
        ),
        "check eval fields",
    )
    return {
        **m,
        "description": meta[2],
        "example": next(c["input"] for c in cases if c["select"]),
        "artifact_sha256": digest(encode(files)),
    }


def catalog(packages):
    rows = []
    names = set()
    for sid, files in sorted(packages.items()):
        try:
            name = split(sid)[1]
            require(name not in names, "duplicate name")
            names.add(name)
            rows.append(validate(sid, files))
        except (ValueError, KeyError, TypeError, IndexError) as e:
            raise ValueError(f"{sid} package: {e}. Check manifest, paths and evals") from e
    require(rows, "empty catalog")
    return rows


def immutable(old, new):
    prior = {(r["skill_id"], r["version"]): r["artifact_sha256"] for r in old}
    for row in new:
        key = row["skill_id"], row["version"]
        require(
            prior.get(key, row["artifact_sha256"]) == row["artifact_sha256"],
            f"{key} changed contents: bump version",
        )
