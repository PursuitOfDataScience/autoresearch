#!/usr/bin/env python3
"""
verify_ground_truths.py
=======================
Executes tool calls from BENCHMARK_PROMPTS and reports which are broken.
Optionally writes GROUND_TRUTHS back into the target file.

Usage:
    python3 verify_ground_truths.py [TARGET_FILE] [--write-back]

Output: JSON to stdout. Exit 1 if any tools are broken.
"""

import sys, os, re, json, types, argparse

TARGET_DEFAULT = "/home/youzhi/daily-learning/2026-03-10.py"


def load_target_ns(target_file):
    """Exec tool definitions from target_file without loading sglang/torch."""
    stub = types.ModuleType("sglang")
    stub.Engine = None
    sys.modules.setdefault("sglang", stub)
    if "torch" not in sys.modules:
        torch_stub = types.ModuleType("torch")
        torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
        sys.modules["torch"] = torch_stub
    # Stub transformers so AutoTokenizer import doesn't fail
    if "transformers" not in sys.modules:
        tf_stub = types.ModuleType("transformers")
        tf_stub.AutoTokenizer = None
        sys.modules["transformers"] = tf_stub
    source = open(target_file).read()
    lines = source.splitlines()
    main_start = next(
        (i for i, l in enumerate(lines) if l.startswith("def main()")), len(lines))
    ns = {}
    exec(compile("\n".join(lines[:main_start]), target_file, "exec"), ns)
    return ns


def extract_scalar(result_json):
    """Pull the most meaningful scalar value from a tool result JSON string."""
    try:
        obj = json.loads(result_json)
        if isinstance(obj, dict):
            for key in ("hash", "base64", "decoded", "output", "result",
                        "total_days", "volume", "base10", "decimal"):
                if key in obj:
                    v = obj[key]
                    return str(v) if not isinstance(v, (list, dict)) else json.dumps(v)
            return result_json
        return str(obj)
    except Exception:
        return result_json.strip()


def _write_back(target_file, ground_truths):
    content = open(target_file).read()
    lines = ["GROUND_TRUTHS = {"]
    for i, gt in sorted(ground_truths.items()):
        lines.append(f"    {i!r}: {gt!r},")
    lines.append("}")
    gt_block = "\n".join(lines)
    content = re.sub(r'\n\nGROUND_TRUTHS\s*=\s*\{.*?\n\}', '', content, flags=re.DOTALL)
    m = re.search(r'(BENCHMARK_PROMPTS\s*=\s*\[.*?\n\])', content, re.DOTALL)
    if m:
        content = content[:m.end()] + "\n\n" + gt_block + content[m.end():]
    open(target_file, "w").write(content)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target_file", nargs="?", default=TARGET_DEFAULT)
    ap.add_argument("--write-back", action="store_true")
    args = ap.parse_args()

    ns = load_target_ns(args.target_file)
    prompts = ns.get("BENCHMARK_PROMPTS", [])
    TOOL_REGISTRY = ns.get("TOOL_REGISTRY", {})

    results = []
    ground_truths = {}
    n_computed = n_dynamic = n_broken = 0

    for i, entry in enumerate(prompts):
        if len(entry) == 5:
            cat, prompt_text, why, tool_name, tool_args = entry
        else:
            cat, prompt_text, why = entry[0], entry[1], entry[2]
            tool_name, tool_args = None, {}

        rec = {"index": i, "category": cat, "tool_name": tool_name,
               "tool_args": tool_args, "ground_truth": None,
               "dynamic": tool_name is None, "broken": False, "error": ""}

        if tool_name is None:
            n_dynamic += 1
        else:
            fn = TOOL_REGISTRY.get(tool_name)
            if fn is None:
                rec["broken"] = True
                rec["error"] = f"Tool '{tool_name}' not in TOOL_REGISTRY"
                n_broken += 1
            else:
                try:
                    raw = fn(**tool_args)
                    gt = extract_scalar(raw)
                    rec["ground_truth"] = gt
                    ground_truths[i] = gt
                    n_computed += 1
                except Exception as e:
                    rec["broken"] = True
                    rec["error"] = f"Tool error: {e}"
                    n_broken += 1

        results.append(rec)

    summary = {
        "total": len(prompts),
        "computed": n_computed,
        "dynamic": n_dynamic,
        "broken": n_broken,
        "score": f"{n_computed}/{len(prompts)}",
    }

    if args.write_back:
        if n_broken == 0:
            _write_back(args.target_file, ground_truths)
            print(f"Wrote GROUND_TRUTHS back to {args.target_file}", file=sys.stderr)
        else:
            print(f"WARNING: {n_broken} broken tools — NOT writing back", file=sys.stderr)

    print(json.dumps({"summary": summary, "ground_truths": ground_truths,
                      "results": results}, indent=2))

    if n_broken > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
