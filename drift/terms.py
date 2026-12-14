"""Bounded lexical planning shared by all indexed subjects."""

import re


TOKEN = re.compile(r"[A-Za-z0-9_]+")
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9]*_\w+|[A-Z][A-Z_0-9]+|[A-Z][a-z0-9]+(?:[A-Z][A-Za-z0-9]+)+")
STOPWORDS = set("""a an and any are as at be by can could did do does for from get has have how i if
in is it its me of on or our should so that the their there this to use was were what when where
which who will with would you your django setting settings option options value values default
defaults framework global itself fallback fall falls back omit omitted unset unconfigured entirely
specify specifying boolean configured configuration generated template startproject project new
method class api release version functionality called function allow allows """.split())
DEFAULT = {"default", "defaults", "fallback", "omit", "omitted", "unset", "unconfigured", "framework", "global"}
TEMPLATE = {"generated", "template", "startproject"}
REMOVAL = {"removed", "removal", "remove"}
CHANGE = {"changed", "change", "changes", "replaced", "replacement"}
REFERENCE = {"what", "how", "where", "which", "can", "does", "support", "supports", "available", "introduced"}


def terms(text):
    return TOKEN.findall(text)


def symbol_key(word):
    # Make exact identifier tokens insensitive to the prose stemmer.
    return "s" + word.lower().encode("ascii").hex() + "0"


def subject_terms(text):
    words = []
    for word in terms(text):
        words.append(word.lower())
        parts = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", word.replace("_", " ")).lower().split()
        if len(parts) > 1:
            words.extend(parts)
    return " ".join(dict.fromkeys(words))


def mode_for(question):
    words = {w.lower() for w in terms(question)}
    if not words:
        return None
    template = bool(words & TEMPLATE)
    default = bool(words & DEFAULT or {"fall", "back"} <= words or {"falls", "back"} <= words)
    framework = bool(words & {"framework", "global", "unconfigured", "unset"})
    if (template and framework) or (not framework and words & {"my", "our", "deployed", "deployment"}):
        return None
    if "project" in words and not (template or framework):
        return None
    if words & {"compare", "both"}:
        return None

    if template:
        mode = "template"
    elif words & REMOVAL:
        mode = "removal"
    elif words & CHANGE and not ("future" in words and default):
        mode = "change"
    elif default:
        if words & {"on", "with", "using", "under", "unless", "except"}:
            return None
        mode = "default"
    elif words & REFERENCE:
        mode = "reference"
    else:
        return None
    return mode


def plan(question):
    mode = mode_for(question)
    if mode is None:
        return None
    raw = terms(question)
    words = {w.lower() for w in raw}
    keys = list(dict.fromkeys(w.lower() for w in raw if IDENTIFIER.fullmatch(w) and w.lower() not in STOPWORDS))
    content = sorted(words - STOPWORDS - CHANGE - REMOVAL - REFERENCE)

    if keys:
        # Anchor to a declared symbol and keep owner/member requests in one passage.
        primary = " OR ".join(f'"{symbol_key(w)}"' for w in keys)
        scope = f"symbol : ({primary})"
        if len(keys) > 1:
            scope += " AND " + " AND ".join(f'"{w}"' for w in keys)
        if mode == "reference":
            content = [w for w in content if w not in keys]
            if content:
                scope += " AND " + " AND ".join(f'"{w}"' for w in content)
    else:
        # Bare free text must provide more than one discriminating term.
        if len(content) < 2:
            return None
        parts = " AND ".join(f'"{w}"' for w in content)
        scope = f"subject : ({parts})" if mode in ("default", "template", "removal", "change") else parts
    return mode, scope
