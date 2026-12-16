"""Select whole, human-reviewed utterances and keep critical meaning guards."""

from ai.dialect import analyze
from ai.integrity import verify
from ai.language import POLARITY, norm
from ai.quantities import quantities

from .schema import key, visible

CRITICAL = {"negation", "number", "money", "person", "place", "time", "question"}


def conflicting(source, meaning):
    if key(source) == key(meaning):
        return set()
    flags = set(verify(source, meaning)["flags"]) & CRITICAL
    if len(POLARITY.findall(norm(source))) != len(POLARITY.findall(norm(meaning))):
        flags.add("negation")
    if quantities(source) != quantities(meaning):
        flags.add("number")
    return flags


def translate(library, request):
    if not request.confirmed:
        return {"status": "confirmation_required"}
    text = request.text
    if not visible(text) or not key(text):
        return {"status": "clarify", "flags": ["ambiguity"]}
    wanted = key(text)
    analysis = analyze(text)
    rows = library.active()
    if not rows:
        return {"status": "library_empty"}
    candidates = []
    conflicts = set()
    needs_context = False
    for row, entry in rows:
        if request.context and entry.category not in {request.context, "general"}:
            continue
        direct = key(entry.meaning) == wanted
        aliases = [a for a in entry.aliases if key(a.text) == wanted]
        needs_context |= any(a.context and not request.context for a in aliases)
        if not direct and not any(a.context is None or a.context == request.context for a in aliases):
            continue
        if flags := conflicting(text, entry.meaning):
            conflicts.update(flags)
            continue
        if library.file(row, verify_bytes=True):
            candidates.append((row, entry))
    meanings = {(entry.phrase_id, key(entry.meaning)) for _, entry in candidates}
    if len(meanings) > 1 or (needs_context and not request.context):
        return {"status": "clarify", "flags": ["ambiguity"]}
    if candidates:
        variants = [
            {
                "id": row["id"],
                "variant": entry.variant,
                "label": entry.label,
                "download": entry.rights.download,
            }
            for row, entry in sorted(candidates, key=lambda v: (v[1].variant, v[0]["id"]))
        ]
        return {"status": "matched", "meaning": candidates[0][1].meaning, "variants": variants}
    if conflicts:
        return {"status": "clarify", "flags": sorted(conflicts)}
    flags = [flag for flag in analysis.get("flags", ()) if flag in CRITICAL or flag == "ambiguity"]
    return {"status": "unsupported", "flags": flags}
