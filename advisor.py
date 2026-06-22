"""
Tasks 5 & 6 - AI CEO Agent: prioritized, evidence-based recommendations + briefing.

Consumes data/intelligence.json (Task 4 findings), has the local LLM synthesize
PRIORITIZED strategic recommendations -- each grounded by referencing the finding
ids it is based on, whose evidence we then pull through as supporting evidence --
and writes an executive CEO briefing.

Outputs:
  data/recommendations.json   (dashboard Section 6)
  data/briefing.json          (dashboard Section 7)

Run:  python advisor.py        (run engine.py first)
"""

import json
import config
from llm import chat_json

# --------------------------------------------------------------------------- #
def load_intel():
    with open("data/intelligence.json") as f:
        return json.load(f)

def index_findings(intel):
    """Flatten findings into {id: finding} and a numbered text block for the prompt."""
    prefix = {"opportunities": "O", "risks": "R", "trends": "T"}
    findings, lines = {}, []
    for theme, items in intel.items():
        p = prefix.get(theme, theme[0].upper())
        for i, it in enumerate(items, 1):
            fid = f"{p}{i}"
            findings[fid] = {"theme": theme, **it}
            level = it.get("impact") or it.get("severity") or it.get("direction") or ""
            lines.append(f"{fid} [{theme[:-1]}, {level}] {it.get('title','')}: "
                         f"{it.get('description', it.get('rationale',''))}")
    return findings, "\n".join(lines)

def recommend(findings, finding_text, n=5):
    system = ("You are the strategic advisor to Tesla's CEO. Based ONLY on the "
              "findings provided, produce prioritized strategic recommendations. "
              "Each recommendation MUST reference the finding ids it is based on.")
    schema = ('{"recommendations": [{"recommendation": str, '
              '"priority": "High"|"Medium"|"Low", '
              '"expected_impact": str (50-80 words detailing revenue, market, competitive and operational impact), '
              '"risk_level": "High"|"Medium"|"Low", '
              '"based_on": [finding ids such as "R1","O2"]}]}')
    user = (f"Findings:\n{finding_text}\n\n"
            f"Produce the {n} highest-priority recommendations for management. "
            f"Respond ONLY with JSON {schema}.")
    res = chat_json(system, user, max_tokens=1600)
    recs = res.get("recommendations", res if isinstance(res, list) else [])

    # pull supporting evidence through from each cited finding
    for r in recs:
        ev, seen = [], set()
        for fid in r.get("based_on", []):
            f = findings.get(str(fid))
            if not f:
                continue
            for e in f.get("evidence", []):
                key = e.get("url") or e.get("title")
                if key not in seen:
                    seen.add(key); ev.append(e)
        r["supporting_evidence"] = ev
    return recs

def make_briefing(intel, recs):
    top_opps  = [f"{o['title']}: {o.get('description', o.get('rationale',''))}" for o in intel.get("opportunities", [])[:3]]
    top_risks = [f"{r['title']}: {r.get('description', r.get('rationale',''))}" for r in intel.get("risks", [])[:3]]
    top_trends = [f"{t['title']} ({t.get('direction','')}): {t.get('description', t.get('rationale',''))}" for t in intel.get("trends", [])[:3]]
    top_recs  = [r["recommendation"] for r in recs[:3]]
    system = ("You are the strategic advisor to Tesla's CEO. Write a thorough, "
              "decisive executive briefing for the board. Use specific facts, "
              "figures and company names from the findings. Write in complete "
              "paragraphs, not bullet points.")
    schema = ('{"what_happened": str (150-200 words: comprehensive paragraph covering key recent '
              'developments across opportunities, risks and market shifts with specific details), '
              '"why_it_matters": str (150-200 words: paragraph explaining strategic implications '
              'for Tesla\'s market position, revenue, competitive standing and long-term trajectory), '
              '"what_to_do_next": str (150-200 words: paragraph of concrete, prioritized actions '
              'management should take immediately, with expected outcomes)}')
    user = (f"Top opportunities:\n{chr(10).join(top_opps)}\n\n"
            f"Top risks:\n{chr(10).join(top_risks)}\n\n"
            f"Key trends:\n{chr(10).join(top_trends)}\n\n"
            f"Top recommendations: {top_recs}\n\n"
            f"Write the CEO briefing as JSON {schema}.")
    return chat_json(system, user, max_tokens=2000)

# --------------------------------------------------------------------------- #
def run():
    intel = load_intel()
    findings, finding_text = index_findings(intel)

    print("Generating recommendations ...")
    recs = recommend(findings, finding_text)
    with open("data/recommendations.json", "w") as f:
        json.dump(recs, f, indent=2)
    print(f"  -> {len(recs)} recommendations")

    print("Generating CEO briefing ...")
    brief = make_briefing(intel, recs)
    with open("data/briefing.json", "w") as f:
        json.dump(brief, f, indent=2)

    print("\n=== RECOMMENDATIONS ===")
    for r in recs:
        print(f"  [{r.get('priority','?'):6s}] {r.get('recommendation','')}")
        print(f"          impact: {r.get('expected_impact','')} | "
              f"risk: {r.get('risk_level','')} | "
              f"{len(r.get('supporting_evidence', []))} evidence")
    print("\n=== CEO BRIEFING ===")
    for k in ("what_happened", "why_it_matters", "what_to_do_next"):
        print(f"\n{k.replace('_', ' ').title()}:\n  {brief.get(k, '')}")

if __name__ == "__main__":
    run()
