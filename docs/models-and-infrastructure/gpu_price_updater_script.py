#!/usr/bin/env python3
"""
Secure GPU Cloud Matrix — Automated Price Updater
=================================================
Fetches live on-demand GPU pricing where public APIs/pages are accessible
(such as RunPod's unauthenticated GraphQL API), validates all rates against
sanity bounds, recalculates RunPod Secure baseline deltas, and updates
`index.html` in-place.

Designed with zero third-party dependencies (Python 3.9+ stdlib only) so it
runs in ~2 seconds inside a GitHub Action without `pip install`.

Usage:
    python3 update_prices.py --html index.html
    python3 update_prices.py --html index.html --dry-run
"""

import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# =============================================================================
# 1. BASELINE SEED CATALOG (FALLBACK WHEN A PROVIDER BLOCKS AUTOMATED FETCH)
# =============================================================================
SEED_OFFERINGS: List[Dict[str, Any]] = [
    # --- RunPod Secure Cloud ---
    {"id": "rp-a5000", "provider": "runpod", "gpu": "RTX A5000", "family": "entry", "vram": 24, "price": 0.27, "arch": "Ampere"},
    {"id": "rp-3090", "provider": "runpod", "gpu": "RTX 3090", "family": "entry", "vram": 24, "price": 0.50, "arch": "Ampere"},
    {"id": "rp-a40", "provider": "runpod", "gpu": "A40", "family": "RTX A6000", "vram": 48, "price": 0.59, "arch": "Ampere"},
    {"id": "rp-a6000", "provider": "runpod", "gpu": "RTX A6000", "family": "RTX A6000", "vram": 48, "price": 0.69, "arch": "Ampere"},
    {"id": "rp-l4", "provider": "runpod", "gpu": "L4", "family": "entry", "vram": 24, "price": 0.69, "arch": "Ada"},
    {"id": "rp-l40", "provider": "runpod", "gpu": "L40", "family": "L40", "vram": 48, "price": 0.82, "arch": "Ada"},
    {"id": "rp-4090", "provider": "runpod", "gpu": "RTX 4090", "family": "entry", "vram": 24, "price": 0.89, "arch": "Ada"},
    {"id": "rp-l40s", "provider": "runpod", "gpu": "L40S", "family": "L40", "vram": 48, "price": 1.09, "arch": "Ada"},
    {"id": "rp-6000ada", "provider": "runpod", "gpu": "RTX 6000 Ada", "family": "RTX 6000 Ada", "vram": 48, "price": 1.09, "arch": "Ada"},
    {"id": "rp-a100-pcie", "provider": "runpod", "gpu": "A100 PCIe 80GB", "family": "A100", "vram": 80, "price": 2.09, "arch": "Ampere"},
    {"id": "rp-a100-sxm", "provider": "runpod", "gpu": "A100 SXM 80GB", "family": "A100", "vram": 80, "price": 2.19, "arch": "Ampere"},
    {"id": "rp-pro6000", "provider": "runpod", "gpu": "RTX PRO 6000", "family": "RTX PRO 6000", "vram": 96, "price": 2.69, "arch": "Blackwell"},
    {"id": "rp-h100-pcie", "provider": "runpod", "gpu": "H100 PCIe", "family": "H100", "vram": 80, "price": 2.89, "arch": "Hopper"},
    {"id": "rp-h100-sxm", "provider": "runpod", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 4.39, "arch": "Hopper"},
    {"id": "rp-h200", "provider": "runpod", "gpu": "H200", "family": "H200", "vram": 141, "price": 5.29, "arch": "Hopper"},

    # --- Verda (DataCrunch) ---
    {"id": "vd-v100", "provider": "verda", "gpu": "Tesla V100", "family": "entry", "vram": 16, "price": 0.25, "arch": "Volta"},
    {"id": "vd-a6000", "provider": "verda", "gpu": "RTX A6000", "family": "RTX A6000", "vram": 48, "price": 0.46, "arch": "Ampere"},
    {"id": "vd-6000ada", "provider": "verda", "gpu": "RTX 6000 Ada", "family": "RTX 6000 Ada", "vram": 48, "price": 0.84, "arch": "Ada"},
    {"id": "vd-a100-40", "provider": "verda", "gpu": "A100 40GB", "family": "A100", "vram": 40, "price": 0.87, "arch": "Ampere"},
    {"id": "vd-l40s", "provider": "verda", "gpu": "L40S", "family": "L40", "vram": 48, "price": 1.04, "arch": "Ada"},
    {"id": "vd-a100-80", "provider": "verda", "gpu": "A100 80GB", "family": "A100", "vram": 80, "price": 1.22, "arch": "Ampere"},
    {"id": "vd-pro6000", "provider": "verda", "gpu": "RTX PRO 6000", "family": "RTX PRO 6000", "vram": 96, "price": 1.48, "arch": "Blackwell"},
    {"id": "vd-pro6000-cc", "provider": "verda", "gpu": "RTX PRO 6000 CC (TEE)", "family": "RTX PRO 6000", "vram": 96, "price": 1.51, "arch": "Blackwell TEE"},
    {"id": "vd-h100", "provider": "verda", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 2.89, "arch": "Hopper"},
    {"id": "vd-h200", "provider": "verda", "gpu": "H200", "family": "H200", "vram": 141, "price": 4.59, "arch": "Hopper"},

    # --- Thunder Compute ---
    {"id": "tc-a6000", "provider": "thunder", "gpu": "RTX A6000", "family": "RTX A6000", "vram": 48, "price": 0.35, "arch": "Ampere"},
    {"id": "tc-l40", "provider": "thunder", "gpu": "L40", "family": "L40", "vram": 48, "price": 0.79, "arch": "Ada"},
    {"id": "tc-a100-80", "provider": "thunder", "gpu": "A100 80GB", "family": "A100", "vram": 80, "price": 1.09, "arch": "Ampere"},
    {"id": "tc-h100", "provider": "thunder", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 3.20, "arch": "Hopper"},

    # --- Hyperstack ---
    {"id": "hs-a4000", "provider": "hyperstack", "gpu": "RTX A4000", "family": "entry", "vram": 16, "price": 0.15, "arch": "Ampere"},
    {"id": "hs-a6000", "provider": "hyperstack", "gpu": "RTX A6000", "family": "RTX A6000", "vram": 48, "price": 0.50, "arch": "Ampere"},
    {"id": "hs-l40", "provider": "hyperstack", "gpu": "L40", "family": "L40", "vram": 48, "price": 1.00, "arch": "Ada"},
    {"id": "hs-a100-pcie", "provider": "hyperstack", "gpu": "A100 PCIe 80GB", "family": "A100", "vram": 80, "price": 1.35, "arch": "Ampere"},
    {"id": "hs-a100-sxm", "provider": "hyperstack", "gpu": "A100 SXM 80GB", "family": "A100", "vram": 80, "price": 1.60, "arch": "Ampere"},
    {"id": "hs-pro6000", "provider": "hyperstack", "gpu": "RTX PRO 6000", "family": "RTX PRO 6000", "vram": 96, "price": 1.85, "arch": "Blackwell"},
    {"id": "hs-h100-pcie", "provider": "hyperstack", "gpu": "H100 PCIe", "family": "H100", "vram": 80, "price": 2.50, "arch": "Hopper"},
    {"id": "hs-h100-sxm", "provider": "hyperstack", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 3.20, "arch": "Hopper"},
    {"id": "hs-h200", "provider": "hyperstack", "gpu": "H200 SXM", "family": "H200", "vram": 141, "price": 3.99, "arch": "Hopper"},

    # --- Modal (Serverless) ---
    {"id": "md-t4", "provider": "modal", "gpu": "Tesla T4", "family": "entry", "vram": 16, "price": 0.59, "arch": "Turing"},
    {"id": "md-l4", "provider": "modal", "gpu": "L4", "family": "entry", "vram": 24, "price": 0.80, "arch": "Ada"},
    {"id": "md-a10", "provider": "modal", "gpu": "A10", "family": "entry", "vram": 24, "price": 1.10, "arch": "Ampere"},
    {"id": "md-l40s", "provider": "modal", "gpu": "L40S", "family": "L40", "vram": 48, "price": 1.95, "arch": "Ada"},
    {"id": "md-a100-40", "provider": "modal", "gpu": "A100 40GB", "family": "A100", "vram": 40, "price": 2.10, "arch": "Ampere"},
    {"id": "md-a100-80", "provider": "modal", "gpu": "A100 80GB", "family": "A100", "vram": 80, "price": 2.50, "arch": "Ampere"},
    {"id": "md-pro6000", "provider": "modal", "gpu": "RTX PRO 6000", "family": "RTX PRO 6000", "vram": 96, "price": 3.03, "arch": "Blackwell"},
    {"id": "md-h100", "provider": "modal", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 3.95, "arch": "Hopper"},
    {"id": "md-h200", "provider": "modal", "gpu": "H200 SXM", "family": "H200", "vram": 141, "price": 4.54, "arch": "Hopper"},

    # --- DigitalOcean ---
    {"id": "do-4000ada", "provider": "digitalocean", "gpu": "RTX 4000 Ada", "family": "entry", "vram": 20, "price": 0.76, "arch": "Ada"},
    {"id": "do-6000ada", "provider": "digitalocean", "gpu": "RTX 6000 Ada", "family": "RTX 6000 Ada", "vram": 48, "price": 1.57, "arch": "Ada"},
    {"id": "do-l40s", "provider": "digitalocean", "gpu": "L40S", "family": "L40", "vram": 48, "price": 1.57, "arch": "Ada"},
    {"id": "do-h100", "provider": "digitalocean", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 4.41, "arch": "Hopper"},
    {"id": "do-h200", "provider": "digitalocean", "gpu": "H200", "family": "H200", "vram": 141, "price": 4.47, "arch": "Hopper"},

    # --- Lightning AI ---
    {"id": "la-t4", "provider": "lightning", "gpu": "Tesla T4", "family": "entry", "vram": 16, "price": 0.55, "arch": "Turing"},
    {"id": "la-l4", "provider": "lightning", "gpu": "L4", "family": "entry", "vram": 24, "price": 0.79, "arch": "Ada"},
    {"id": "la-a100-40", "provider": "lightning", "gpu": "A100 40GB", "family": "A100", "vram": 40, "price": 2.19, "arch": "Ampere"},
    {"id": "la-l40s", "provider": "lightning", "gpu": "L40S", "family": "L40", "vram": 48, "price": 3.54, "arch": "Ada"},
    {"id": "la-h200", "provider": "lightning", "gpu": "H200", "family": "H200", "vram": 141, "price": 4.50, "arch": "Hopper"},
    {"id": "la-pro6000", "provider": "lightning", "gpu": "RTX PRO 6000", "family": "RTX PRO 6000", "vram": 96, "price": 4.64, "arch": "Blackwell"},
    {"id": "la-h100", "provider": "lightning", "gpu": "H100 SXM", "family": "H100", "vram": 80, "price": 5.45, "arch": "Hopper"},
]


# =============================================================================
# 2. HTTP & SANITY GUARDRAIL HELPERS
# =============================================================================
USER_AGENT = "Mozilla/5.0 (compatible; SecureGPUMatrixBot/1.0; +https://github.com)"


def is_valid_price(val: Any) -> bool:
    """Ensure scraped/API prices are realistic hourly USD rates ($0.05 - $25.00)."""
    try:
        num = float(val)
        return 0.05 <= num <= 25.00
    except (TypeError, ValueError):
        return False


def http_post_json(url: str, payload: Dict[str, Any], timeout: int = 15) -> Optional[Dict[str, Any]]:
    """Send a JSON POST request using standard library urllib."""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[WARN] POST failed for {url}: {exc}", file=sys.stderr)
        return None


def http_get_text(url: str, timeout: int = 15) -> Optional[str]:
    """Fetch raw HTML/text from a public pricing page."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"[WARN] GET failed for {url}: {exc}", file=sys.stderr)
        return None


# =============================================================================
# 3. LIVE PROVIDER FETCHERS
# =============================================================================
def fetch_runpod_secure_prices() -> Dict[str, float]:
    """
    Query RunPod's public GraphQL API for Secure Cloud on-demand GPU prices.
    Returns a mapping of offering `id` -> updated `price`.
    """
    query = """
    query GpuTypes {
      gpuTypes {
        id
        displayName
        memoryInGb
        secureCloud
        securePrice
      }
    }
    """
    data = http_post_json("https://api.runpod.io/graphql", {"query": query})
    if not data or "data" not in data or not data["data"].get("gpuTypes"):
        print("[INFO] RunPod GraphQL unreachable; keeping seed prices.")
        return {}

    # Map RunPod GraphQL displayName / id keywords to our internal offering IDs
    name_to_id = {
        "RTX A5000": "rp-a5000",
        "RTX 3090": "rp-3090",
        "A40": "rp-a40",
        "RTX A6000": "rp-a6000",
        "L4": "rp-l4",
        "L40": "rp-l40",
        "RTX 4090": "rp-4090",
        "L40S": "rp-l40s",
        "RTX 6000 Ada": "rp-6000ada",
        "A100 PCIe": "rp-a100-pcie",
        "A100 SXM": "rp-a100-sxm",
        "RTX PRO 6000": "rp-pro6000",
        "H100 PCIe": "rp-h100-pcie",
        "H100 SXM": "rp-h100-sxm",
        "H200": "rp-h200",
    }

    updates: Dict[str, float] = {}
    for gpu in data["data"]["gpuTypes"]:
        if not gpu.get("secureCloud"):
            continue
        display = (gpu.get("displayName") or "").strip()
        price = gpu.get("securePrice")
        if not is_valid_price(price):
            continue

        # Exact or prefix match against displayName
        for label, offering_id in name_to_id.items():
            if display.lower() == label.lower() or display.lower().startswith(label.lower()):
                updates[offering_id] = round(float(price), 2)
                break

    print(f"[OK] RunPod Secure GraphQL returned {len(updates)} verified prices.")
    return updates


def fetch_modal_prices() -> Dict[str, float]:
    """
    Attempt lightweight regex extraction from Modal's public pricing page.
    Falls back cleanly if page structure changes.
    """
    html = http_get_text("https://modal.com/pricing")
    if not html:
        return {}

    patterns = {
        "md-t4": r"T4[^$]{0,120}\$([0-9]+\.[0-9]{2})",
        "md-l4": r"\bL4\b[^$]{0,120}\$([0-9]+\.[0-9]{2})",
        "md-a10": r"A10G?[^$]{0,120}\$([0-9]+\.[0-9]{2})",
        "md-l40s": r"L40S[^$]{0,120}\$([0-9]+\.[0-9]{2})",
        "md-h100": r"H100[^$]{0,120}\$([0-9]+\.[0-9]{2})",
        "md-h200": r"H200[^$]{0,120}\$([0-9]+\.[0-9]{2})",
    }
    updates: Dict[str, float] = {}
    for offering_id, pat in patterns.items():
        match = re.search(pat, html, re.IGNORECASE)
        if match and is_valid_price(match.group(1)):
            updates[offering_id] = round(float(match.group(1)), 2)

    if updates:
        print(f"[OK] Modal pricing page extracted {len(updates)} rates.")
    return updates


def load_manual_overrides(override_path: Path) -> Dict[str, float]:
    """Optional `overrides.json` (e.g. `{"tc-a6000": 0.35}`) for manual tweaks."""
    if not override_path.exists():
        return {}
    try:
        raw = json.loads(override_path.read_text(encoding="utf-8"))
        valid = {k: round(float(v), 2) for k, v in raw.items() if is_valid_price(v)}
        print(f"[OK] Applied {len(valid)} manual overrides from {override_path}.")
        return valid
    except Exception as exc:
        print(f"[WARN] Could not parse {override_path}: {exc}", file=sys.stderr)
        return {}


# =============================================================================
# 4. BASELINE RECALCULATION & HTML INJECTION
# =============================================================================
def build_runpod_baselines(offerings: List[Dict[str, Any]]) -> Dict[str, float]:
    """Compute RUNPOD_BASELINE_PRICES dynamically from current RunPod entries."""
    rp_by_gpu = {o["gpu"]: o["price"] for o in offerings if o["provider"] == "runpod"}

    a6000 = rp_by_gpu.get("RTX A6000", 0.69)
    a40 = rp_by_gpu.get("A40", 0.59)
    l40 = rp_by_gpu.get("L40", 0.82)
    l40s = rp_by_gpu.get("L40S", 1.09)
    ada6000 = rp_by_gpu.get("RTX 6000 Ada", 1.09)
    a100_pcie = rp_by_gpu.get("A100 PCIe 80GB", 2.09)
    a100_sxm = rp_by_gpu.get("A100 SXM 80GB", 2.19)
    pro6000 = rp_by_gpu.get("RTX PRO 6000", 2.69)
    h100_pcie = rp_by_gpu.get("H100 PCIe", 2.89)
    h100_sxm = rp_by_gpu.get("H100 SXM", 4.39)
    h200 = rp_by_gpu.get("H200", 5.29)
    l4 = rp_by_gpu.get("L4", 0.69)
    a5000 = rp_by_gpu.get("RTX A5000", 0.27)
    rtx3090 = rp_by_gpu.get("RTX 3090", 0.50)
    rtx4090 = rp_by_gpu.get("RTX 4090", 0.89)

    return {
        "RTX A6000": a6000,
        "A40": a40,
        "L40": l40,
        "L40S": l40s,
        "RTX 6000 Ada": ada6000,
        "A100 40GB": a100_pcie,
        "A100 PCIe 80GB": a100_pcie,
        "A100 80GB": a100_pcie,
        "A100 SXM 80GB": a100_sxm,
        "RTX PRO 6000": pro6000,
        "RTX PRO 6000 CC (TEE)": pro6000,
        "H100 PCIe": h100_pcie,
        "H100 SXM": h100_sxm,
        "H200": h200,
        "H200 SXM": h200,
        "L4": l4,
        "Tesla T4": rtx3090,
        "Tesla V100": rtx3090,
        "RTX A4000": a5000,
        "RTX A5000": a5000,
        "RTX 3090": rtx3090,
        "RTX 4090": rtx4090,
        "RTX 4000 Ada": l4,
        "A10": l4,
    }


def replace_js_declaration(html: str, var_name: str, new_literal: str) -> str:
    """
    Safely replace `const <var_name> = [ ... ];` or `{ ... };` in index.html
    using string-aware balanced bracket matching.
    """
    pattern = re.compile(rf"(const\s+{re.escape(var_name)}\s*=\s*)([\[\{{])")
    match = pattern.search(html)
    if not match:
        raise ValueError(f"Could not find `const {var_name} =` in HTML file.")

    start_idx = match.start(2)
    open_char = match.group(2)
    close_char = "]" if open_char == "[" else "}"

    depth = 0
    in_string = False
    string_char = ""
    escape = False
    end_idx = -1

    for idx in range(start_idx, len(html)):
        ch = html[idx]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == string_char:
                in_string = False
            continue

        if ch in ("'", '"', "`"):
            in_string = True
            string_char = ch
        elif ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                end_idx = idx + 1
                break

    if end_idx == -1:
        raise ValueError(f"Unbalanced brackets while parsing `{var_name}`.")

    return html[:start_idx] + new_literal + html[end_idx:]


def format_offerings_js(offerings: List[Dict[str, Any]]) -> str:
    """Format offerings cleanly as one compact JS object per line."""
    lines = ["["]
    for idx, item in enumerate(offerings):
        comma = "," if idx < len(offerings) - 1 else ""
        lines.append(f"      {json.dumps(item)}{comma}")
    lines.append("    ]")
    return "\n".join(lines)


# =============================================================================
# 5. MAIN ENTRYPOINT
# =============================================================================
def main() -> int:
    parser = argparse.ArgumentParser(description="Update GPU pricing in index.html")
    parser.add_argument("--html", type=Path, default=Path("index.html"), help="Path to index.html")
    parser.add_argument("--json", type=Path, default=None, help="Optional path to export gpu_prices.json")
    parser.add_argument("--overrides", type=Path, default=Path("overrides.json"), help="Optional manual overrides JSON")
    parser.add_argument("--dry-run", action="store_true", help="Print price changes without writing files")
    args = parser.parse_args()

    # Start with verified seed offerings
    offerings = [dict(item) for item in SEED_OFFERINGS]
    old_prices = {item["id"]: item["price"] for item in offerings}

    # Merge live fetches + optional manual overrides
    live_updates: Dict[str, float] = {}
    live_updates.update(fetch_runpod_secure_prices())
    live_updates.update(fetch_modal_prices())
    live_updates.update(load_manual_overrides(args.overrides))

    changes: List[Tuple[str, str, float, float]] = []
    for item in offerings:
        oid = item["id"]
        if oid in live_updates and live_updates[oid] != item["price"]:
            changes.append((item["provider"], item["gpu"], item["price"], live_updates[oid]))
            item["price"] = live_updates[oid]

    baselines = build_runpod_baselines(offerings)
    synced_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if changes:
        print("\nDetected price updates:")
        for prov, gpu, old_p, new_p in changes:
            print(f"  - {prov:12s} | {gpu:22s} | ${old_p:.2f}/hr -> ${new_p:.2f}/hr")
    else:
        print("\nNo price changes detected compared to baseline catalog.")

    if args.dry_run:
        print("\n[DRY-RUN] Skipping file writes.")
        return 0

    if not args.html.exists():
        print(f"[ERROR] HTML file not found: {args.html}", file=sys.stderr)
        return 1

    html_content = args.html.read_text(encoding="utf-8")
    html_content = replace_js_declaration(html_content, "GPU_OFFERINGS", format_offerings_js(offerings))
    html_content = replace_js_declaration(
        html_content,
        "RUNPOD_BASELINE_PRICES",
        json.dumps(baselines, indent=6),
    )

    # Update or insert the sync timestamp comment in HTML
    sync_tag = f"<!-- LAST_PRICE_SYNC: {synced_at} -->"
    if "<!-- LAST_PRICE_SYNC:" in html_content:
        html_content = re.sub(r"<!-- LAST_PRICE_SYNC:.*?-->", sync_tag, html_content)
    else:
        html_content = html_content.replace("</body>", f"  {sync_tag}\n</body>")

    args.html.write_text(html_content, encoding="utf-8")
    print(f"[OK] Updated {args.html} ({synced_at}).")

    if args.json:
        payload = {
            "synced_at": synced_at,
            "offerings": offerings,
            "runpod_baselines": baselines,
        }
        args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Exported JSON feed to {args.json}.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())