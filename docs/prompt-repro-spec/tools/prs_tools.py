#!/usr/bin/env python3
"""PRS 1:2026 (WD 1) reference tools.

  prs_tools.py check  manifest.json   -> highest conformance level met (Annex A, Clause 23)
  prs_tools.py digest BUNDLE_DIR      -> write BUNDLE.sha256 and print the bundle digest (Annex C)

Informative reference implementation. Structural validity is checked separately with the
JSON Schema (prm-manifest.schema.json); this tool checks level completeness only.
Run with:  python3 -I prs_tools.py ...
"""
import hashlib
import json
import os
import re
import sys

LEVELS = ["R0", "R1", "R2", "R3", "R4"]


def g(obj, path, default=None):
    """Get a dotted path; list indices not supported (rules iterate lists themselves)."""
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def present(v):
    return v is not None and v != "" and v != [] and v != {}


# Each rule: (min_level, rule_id, description, gap_field_prefixes, predicate(manifest) -> bool)
def rules():
    R = []

    def add(level, rid, desc, gap_fields, pred):
        R.append((level, rid, desc, gap_fields, pred))

    models = lambda m: g(m, "model.models", []) or []
    hosted = lambda m: g(m, "deployment_class") in ("hosted", "mixed")
    openw = lambda m: g(m, "deployment_class") in ("open-weight", "mixed")

    # ---- R0 (every level)
    add("R0", "PRS-7.2", "run and manifest timestamps present", ["temporal"],
        lambda m: all(present(g(m, f"temporal.{k}")) for k in ("run_started_utc", "run_ended_utc", "manifest_created_utc")))
    add("R0", "PRS-18.1", "every output has a digest", ["outputs"],
        lambda m: all(present(g(o, "content.digest")) for o in g(m, "outputs", [])))
    add("R0", "PRS-23.1", "disclosure_gaps array present", [],
        lambda m: isinstance(m.get("disclosure_gaps"), list))

    # ---- R1
    add("R1", "PRS-8.2", "exact model identifier and known provider for every model", ["model.models"],
        lambda m: all(present(x.get("identifier")) and not str(x.get("provider_or_hub", "")).startswith("unknown")
                      and "presumed" not in str(x.get("identifier", "")) for x in models(m)))
    add("R1", "PRS-8.4", "hosted: API version recorded, or request made by a versioned harness", ["model.models", "harness.name", "harness.version"],
        lambda m: (not hosted(m)) or all(present(x.get("api_version")) or present(g(m, "harness.version")) for x in models(m)))
    add("R1", "PRS-8.6", "open-weight: immutable hub revision", ["model.models"],
        lambda m: (not openw(m)) or all(present(x.get("revision")) for x in models(m) if x.get("provider_or_hub") == "huggingface"))
    add("R1", "PRS-8.9", "open-weight: quantization recorded", ["model.models"],
        lambda m: (not openw(m)) or all(present(x.get("quantization")) for x in models(m)))
    add("R1", "PRS-10.2", "whose defaults applied to unset parameters", ["inference.default_configuration.unset_parameters_are"],
        lambda m: present(g(m, "inference.default_configuration.unset_parameters_are")))
    add("R1", "PRS-10.3", "reasoning effort recorded (value or named default), not unknown", ["inference.default_configuration.reasoning"],
        lambda m: g(m, "inference.default_configuration.reasoning.effort_source") in ("explicit", "harness-default", "provider-default"))
    add("R1", "PRS-10.4", "fast / priority mode recorded", ["inference.default_configuration.fast_mode"],
        lambda m: isinstance(g(m, "inference.default_configuration.fast_mode"), bool))
    add("R1", "PRS-11.1", "system prompts listed", ["context.system_prompts"],
        lambda m: isinstance(g(m, "context.system_prompts"), list) and len(g(m, "context.system_prompts")) > 0)
    add("R1", "PRS-11.2", "product-injected context flag set", ["context.product_injected_context_known"],
        lambda m: isinstance(g(m, "context.product_injected_context_known"), bool))
    add("R1", "PRS-11.3", "instruction files listed or absence affirmed", ["context.instruction_files"],
        lambda m: isinstance(g(m, "context.instruction_files"), list))
    add("R1", "PRS-11.5", "tools offered listed with kind", ["context.tools_offered"],
        lambda m: all(present(t.get("kind")) for t in g(m, "context.tools_offered", [])) and
                  not any("inferred" in t.get("name", "") for t in g(m, "context.tools_offered", [])))
    add("R1", "PRS-11.6", "prompt caching recorded", ["context.prompt_caching"],
        lambda m: isinstance(g(m, "context.prompt_caching.enabled"), bool))
    add("R1", "PRS-12.1/12.2", "harness name, version, surface and invocation", ["harness.name", "harness.version", "harness.surface", "harness.invocation"],
        lambda m: all(present(g(m, f"harness.{k}")) for k in ("name", "version", "surface", "invocation")))
    add("R1", "PRS-12.3", "permission mode recorded", ["harness.permission_mode"],
        lambda m: present(g(m, "harness.permission_mode")))
    add("R1", "PRS-12.5", "orchestration mode recorded", ["harness.orchestration"],
        lambda m: present(g(m, "harness.orchestration.mode")))
    add("R1", "PRS-12.6", "stop condition recorded", ["harness.stop_condition"],
        lambda m: present(g(m, "harness.stop_condition")))
    add("R1", "PRS-13.1", "operating system recorded", ["environment.os"],
        lambda m: present(g(m, "environment.os")))
    add("R1", "PRS-13.4", "rendering stack recorded when a browser/renderer was available", ["environment.browser", "environment.graphics_renderer"],
        lambda m: (not present(g(m, "environment.browser"))) or present(g(m, "environment.graphics_renderer"))
                  and "not stated" not in str(g(m, "environment.graphics_renderer", "")).lower())
    add("R1", "PRS-13.5", "network policy recorded", ["environment.network_policy"],
        lambda m: present(g(m, "environment.network_policy")))
    add("R1", "PRS-14.1", "all human turns published, prior turns counted", ["interaction.session_prior_turns", "interaction.human_turn_count", "session"],
        lambda m: g(m, "interaction.transcript_completeness") in ("complete", "human-turns-only")
                  and isinstance(g(m, "interaction.session_prior_turns"), int))
    add("R1", "PRS-14.2", "interventions and approvals recorded", ["interaction.human_interventions", "interaction.permission_approvals"],
        lambda m: isinstance(g(m, "interaction.human_interventions"), list) and isinstance(g(m, "interaction.permission_approvals"), int))
    add("R1", "PRS-16.2", "selection method known", ["attempts.selection_method"],
        lambda m: g(m, "attempts.selection_method") not in (None, "unknown"))
    add("R1", "PRS-17.1", "human edits recorded", ["post_processing.human_edits"],
        lambda m: isinstance(g(m, "post_processing.human_edits"), bool))
    add("R1", "PRS-18.2", "readable source available for every output", ["outputs"],
        lambda m: all(o.get("readable_source_available") is True for o in g(m, "outputs", [])))
    add("R1", "PRS-19.1", "model calls, tokens and wall time recorded", ["accounting.model_calls", "accounting.input_tokens", "accounting.output_tokens", "accounting.wall_clock_seconds"],
        lambda m: all(isinstance(g(m, f"accounting.{k}"), (int, float)) for k in ("model_calls", "input_tokens", "output_tokens", "wall_clock_seconds")))
    add("R1", "PRS-19.2", "cost basis, currency and subsidy stated when a cost is given", ["accounting.cost"],
        lambda m: (not present(g(m, "accounting.cost"))) or all(present(g(m, f"accounting.cost.{k}")) or isinstance(g(m, f"accounting.cost.{k}"), bool)
                                                              for k in ("amount", "currency", "basis", "subsidised")))
    add("R1", "PRS-21", "operator affiliation, conflicts and access tier", ["operator"],
        lambda m: all(present(g(m, f"operator.{k}")) for k in ("affiliation", "conflict_of_interest", "access_tier")))

    # ---- R2
    add("R2", "PRS-14.3", "complete transcript with digest", ["interaction.transcript"],
        lambda m: g(m, "interaction.transcript_completeness") == "complete" and present(g(m, "interaction.transcript.digest")))
    add("R2", "PRS-15.1", "tool I/O recorded", ["tool_io"],
        lambda m: g(m, "tool_io.recorded") is True)
    add("R2", "PRS-8.5", "hosted: provider request IDs sampled", ["model.models"],
        lambda m: (not hosted(m)) or all(present(x.get("sample_request_ids")) for x in models(m)))
    add("R2", "PRS-13.2", "environment image digest or lockfiles", ["environment.container_image", "environment.packages_lockfiles"],
        lambda m: present(g(m, "environment.container_image.digest")) or present(g(m, "environment.packages_lockfiles")))
    add("R2", "PRS-13.3", "initial filesystem recorded", ["environment.initial_filesystem"],
        lambda m: present(g(m, "environment.initial_filesystem")))
    add("R2", "PRS-13.6", "locale and timezone recorded", ["environment.locale", "environment.timezone"],
        lambda m: present(g(m, "environment.locale")) and present(g(m, "environment.timezone")))
    add("R2", "PRS-6.4", "bundle digest recorded", ["signature"],
        lambda m: present(g(m, "signature.bundle_digest")))

    # ---- R3
    add("R3", "PRS-5.2", "hosted models capped at R2 without provider snapshot+determinism attestation", ["model"],
        lambda m: not hosted(m))
    add("R3", "PRS-8.7", "every loaded model file listed with digest", ["model"],
        lambda m: all(present(x.get("files")) for x in models(m)))
    add("R3", "PRS-8.8", "applied chat template recorded", ["model"],
        lambda m: all(present(g(x, "chat_template.digest")) for x in models(m)))
    add("R3", "PRS-8.11", "weights archive recorded", ["model"],
        lambda m: all(present(x.get("archive")) for x in models(m)))
    add("R3", "PRS-9.2", "engine version, commit, image digest and launch command", ["inference.engine"],
        lambda m: all(present(g(m, f"inference.engine.{k}")) for k in ("name", "version", "commit", "launch_command")) and present(g(m, "inference.engine.container_image.digest")))
    add("R3", "PRS-9.3", "accelerator, driver and CUDA/ROCm versions", ["inference.hardware"],
        lambda m: all(present(g(m, f"inference.hardware.{k}")) for k in ("accelerator", "count", "driver_version", "cuda_or_rocm_version")))
    add("R3", "PRS-16.4", "variance summary across attempts", ["attempts"],
        lambda m: present(g(m, "attempts.variance_summary")))

    # ---- R4
    add("R4", "PRS-9.4", "determinism controls declared", ["inference.engine"],
        lambda m: g(m, "inference.engine.batch_invariant") is True and present(g(m, "inference.engine.deterministic_flags")))
    add("R4", "PRS-16.4b", "at least three byte-identical re-executions", ["attempts"],
        lambda m: (g(m, "attempts.total_attempts", 0) or 0) >= 3 and "identical" in str(g(m, "attempts.variance_summary", "")).lower())
    return R


def _norm(field):
    # "environment (versions of Chrome)" -> "environment"; "harness.name/version" -> "harness.name"
    return re.split(r"[ (/]", str(field).strip(), maxsplit=1)[0]


def gap_hits(manifest, rule_fields):
    """A declared gap blocks a rule if it names the rule's field, a parent of it, or a child of it."""
    hits = []
    for gap in manifest.get("disclosure_gaps", []) or []:
        gf = _norm(gap.get("field", ""))
        for rf in rule_fields:
            if gf == rf or rf.startswith(gf + ".") or gf.startswith(rf + "."):
                hits.append(gap.get("field"))
                break
    return hits


def check(path):
    m = json.load(open(path, encoding="utf-8"))
    failures = {lv: [] for lv in LEVELS}
    for level, rid, desc, gap_fields, pred in rules():
        ok = False
        try:
            ok = bool(pred(m))
        except Exception as e:  # malformed manifest content
            ok, desc = False, f"{desc} (error: {e})"
        hits = gap_hits(m, gap_fields) if level != "R0" else []
        if not ok:
            failures[level].append(f"{rid}: {desc}")
        elif hits:
            failures[level].append(f"{rid}: {desc} (declared gap: {hits[0]})")
    achieved = None
    for lv in LEVELS:
        if failures[lv]:
            break
        achieved = lv
    claimed = m.get("claimed_level")
    print(f"{os.path.basename(path)}")
    print(f"  claimed: {claimed}   achieved: {achieved or 'none (fails R0)'}")
    nxt = LEVELS[LEVELS.index(achieved) + 1] if achieved and achieved != "R4" else ("R0" if not achieved else None)
    if nxt:
        print(f"  blocking {nxt}: {len(failures[nxt])} requirement(s)")
        for f in failures[nxt]:
            print(f"    - {f}")
    if claimed and achieved and LEVELS.index(claimed) > LEVELS.index(achieved):
        print("  RESULT: OVERCLAIM (claimed level not met)")
        return 2
    print("  RESULT: claim consistent")
    return 0


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj):
    # RFC 8785-compatible for strings, integers, booleans, null, objects and arrays.
    # Non-integer numbers use Python repr, which matches ECMAScript for common values but not all; avoid
    # exotic floats in manifests or use a full JCS library.
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest(bundle):
    lines = []
    skip = {"BUNDLE.sha256"}
    for root, _, files in os.walk(bundle):
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, bundle).replace(os.sep, "/")
            if rel in skip or rel.endswith(".sig") or rel.endswith(".sigstore.json"):
                continue
            if rel == "manifest.json":
                m = json.load(open(full, encoding="utf-8"))
                m.pop("signature", None)
                d = hashlib.sha256(canonical_json(m)).hexdigest()
            else:
                d = sha256_file(full)
            lines.append((rel.encode("utf-8"), d))
    lines.sort(key=lambda x: x[0])
    body = "".join(f"{d}  {rel.decode('utf-8')}\n" for rel, d in lines).encode("utf-8")
    with open(os.path.join(bundle, "BUNDLE.sha256"), "wb") as f:
        f.write(body)
    bd = hashlib.sha256(body).hexdigest()
    print(f"sha256:{bd}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("check", "digest"):
        print(__doc__)
        sys.exit(64)
    if sys.argv[1] == "check":
        rc = 0
        for p in sys.argv[2:]:
            rc = max(rc, check(p))
        sys.exit(rc)
    sys.exit(digest(sys.argv[2]))
