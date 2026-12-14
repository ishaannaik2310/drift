"""Extract bounded, source-addressable passages without rendering RST or executing Python."""

import ast
from collections import defaultdict
import re
from textwrap import dedent

from .corpus import ACTIVE, DOC, GLOBAL, RELEASE_NOTES, STORAGE, TEMPLATE, CorpusError, Occurrence, digest
from .literals import literal, literal_node


SETTING = re.compile(r"\.\. setting:: ([A-Z][A-Z_0-9]+)")
API = re.compile(r"( *)\.\. (class|data|method|attribute):: (\w+)(?:\([^)]*\))?")
SYMBOL = re.compile(r"(?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*")
QUOTED_SYMBOL = r"(?:\x60\x60[^\x60]+\x60\x60|:[a-z]+:\x60[^\x60]+\x60)"
REMOVED = re.compile(
    rf"\* The ({QUOTED_SYMBOL}(?:(?:, and | and |, ){QUOTED_SYMBOL})*)"
    r"(?: (?:settings?|classes?|functions?|methods?|attributes?))? (?:is|are) removed\."
)


class Source:
    def __init__(self, release, path, data):
        self.release = release
        self.path = path
        self.digest = digest(data)
        try:
            self.lines = data.decode("utf-8").split("\n")
        except UnicodeError as exc:
            raise CorpusError("invalid_source_encoding") from exc
        self.offsets = [0]
        for line in self.lines:
            self.offsets.append(self.offsets[-1] + len(line.encode()) + 1)

    def occurrence(self, start, end, heading, subject, surface, rule, event="", value=None):
        snippet = "\n".join(self.lines[start:end])
        return Occurrence(self.release, self.path, heading, start + 1, self.offsets[start],
                          self.offsets[end] - 1, snippet, surface, rule, self.release, self.digest,
                          subject=subject, event_release=event, literal_value=value)


def default_block(lines, line, stop):
    if lines[line + 1].strip():
        return None, line + 1
    end = line + 2
    while end < stop and (not lines[end].strip() or lines[end].startswith(" ")):
        end += 1
    while end > line + 2 and not lines[end - 1].strip():
        end -= 1
    return literal(dedent("\n".join(lines[line + 2:end]))), end


def settings(source):
    lines = source.lines
    if lines[:3] != ["========", "Settings", "========"]:
        raise CorpusError("invalid_setting_heading")
    markers = [(i, m[1]) for i, line in enumerate(lines) if (m := SETTING.fullmatch(line))]
    seen = set()
    for n, (i, subject) in enumerate(markers):
        if subject in seen:
            raise CorpusError("duplicate_setting")
        seen.add(subject)
        if i + 4 >= len(lines):
            raise CorpusError("invalid_setting_heading")
        # Nested database keys require per-backend applicability.
        if re.fullmatch(r"[~^]{3,}", lines[i + 3]):
            continue
        if lines[i + 1] != "" or lines[i + 2] != f"\x60\x60{subject}\x60\x60":
            raise CorpusError("invalid_setting_heading")
        if not re.fullmatch(r"-{3,}", lines[i + 3]):
            raise CorpusError("invalid_setting_heading")

        end = markers[n + 1][0] if n + 1 < len(markers) else len(lines)
        end = next((j for j in range(i + 5, end - 1)
                    if lines[j].strip() and not lines[j][0].isspace()
                    and re.fullmatch(r"[=~^]{3,}", lines[j + 1])), end)
        defaults = [j for j in range(i + 4, end)
                    if lines[j].startswith("Default: ") or lines[j] == "Default::"]
        if len(defaults) > 1:
            raise CorpusError("ambiguous_default_field")
        if not defaults:
            if any(".. include::" in x for x in lines[i + 4:i + 7]):
                raise CorpusError("unsupported_include")
            continue
        line = defaults[0]
        if any(lines[j].startswith(".. include::") for j in range(i + 4, line)):
            raise CorpusError("unsupported_include")
        if lines[line] == "Default::":
            value, field_end = default_block(lines, line, end)
            if value is None:
                continue
        else:
            field = re.fullmatch(r"Default: (?:\x60\x60([^\x60]+)\x60\x60(?: \([^()]*\))?|Not defined)",
                                 lines[line])
            if lines[line + 1].strip() or not field:
                continue
            value = literal(field[1]) if field[1] is not None else None
            field_end = line + 1
        parents = [lines[j - 1] for j in range(3, i) if re.fullmatch(r"={3,}", lines[j])]
        heading = f"Settings / {parents[-1]} / {subject}" if parents else f"Settings / {subject}"
        yield source.occurrence(line, field_end, heading, subject, "framework",
                                "setting-default-field", value=value)


def assignments(source, *, template):
    lines = source.lines
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError as exc:
        raise CorpusError("invalid_setting_source") from exc
    seen = set()
    headings = []
    for i, line in enumerate(lines):
        if not template:
            if re.fullmatch(r"# [A-Z][A-Z ]+#", line):
                headings.append((i, line.strip("# ")))
        elif re.fullmatch(r"#[ ]+[A-Z][A-Za-z ()/,-]+", line):
            headings.append((i, line[2:]))
    for node in tree.body:
        if (not isinstance(node, ast.Assign) or node.col_offset != 0 or len(node.targets) != 1
                or not isinstance(node.targets[0], ast.Name)):
            continue
        subject = node.targets[0].id
        if not re.fullmatch(r"[A-Z][A-Z_0-9]+", subject):
            continue
        if subject in seen:
            raise CorpusError("duplicate_assignment")
        seen.add(subject)
        end_line = lines[node.end_lineno - 1].encode()
        trailing = end_line[node.end_col_offset:].lstrip()
        if trailing and not trailing.startswith(b"#"):
            continue
        raw = "\n".join(lines[node.lineno - 1:node.end_lineno])
        value = literal_node(node.value, raw)
        if value is None or (template and "{{" in raw):
            continue
        heading = next((label for i, label in reversed(headings) if i < node.lineno - 1), "Settings")
        rule = "startproject-template-assignment" if template else "global-setting-assignment"
        yield source.occurrence(node.lineno - 1, node.end_lineno, heading, subject,
                                "template" if template else "framework", rule, value=value)


def paragraph(lines, start, stop):
    end = start
    while end < stop and lines[end].strip() and not lines[end].lstrip().startswith(".. "):
        end += 1
    return end


def storage(source):
    lines = source.lines
    owner = ""
    for i, line in enumerate(lines):
        m = API.fullmatch(line)
        if not m:
            continue
        indent, kind, subject = m.groups()
        if kind == "class":
            owner = subject
        heading = f"File storage API / {owner}.{subject}" if indent else f"File storage API / {subject}"
        j = i + 1
        event = ""
        event_line = None
        while j < len(lines):
            if not lines[j].strip():
                j += 1
            elif (added := re.fullmatch(r" +\.\. versionadded:: (\d+\.\d+(?:\.\d+)?)", lines[j])):
                event = added[1]
                event_line = j
                j += 1
            else:
                break
        if j == len(lines) or len(lines[j]) - len(lines[j].lstrip()) <= len(indent):
            continue
        end = paragraph(lines, j, len(lines))
        if end > j and (not event or version_tuple(event) <= version_tuple(source.release)):
            rule = "api-default" if any("Defaults to" in line for line in lines[j:end]) else "api-description"
            start = event_line if event_line is not None else j
            yield source.occurrence(start, end, heading, subject, "reference", rule, event)


def version_tuple(release):
    parts = tuple(map(int, release.split(".")))
    return parts + (0,) * (3 - len(parts))


def release_notes(source):
    # Only current feature summaries and explicitly scoped transition statements.
    lines = source.lines
    event = source.path.rsplit("/", 1)[1].removesuffix(".txt")
    if version_tuple(event) > version_tuple(source.release):
        return
    heading = ""
    removed = False
    for i, line in enumerate(lines[:-1]):
        if line.strip() and re.fullmatch(r"[=-]{3,}", lines[i + 1]):
            heading = line
            if lines[i + 1].startswith("="):
                removed = line == f"Features removed in {event}"
        if removed and line.startswith("* "):
            end = paragraph(lines, i, len(lines))
            text = " ".join(x.strip() for x in lines[i:end])
            if match := REMOVED.fullmatch(text):
                subjects = [s.lstrip("~").removesuffix("()") for s in re.findall(r"\x60+([^\x60]+)\x60+", match[1])]
                if subjects and all(SYMBOL.fullmatch(s) for s in subjects):
                    yield source.occurrence(i, end, heading, " ".join(subjects), "change", "release-removal", event)
            elif match := re.match(r"\* The default value of the \x60\x60(\w+)\x60\x60 setting is changed from ", text):
                yield source.occurrence(i, end, heading, match[1], "change", "release-default-change", event)
        elif event == source.release.rsplit(".", 1)[0] and line.startswith("The new :class:"):
            end = paragraph(lines, i, len(lines))
            match = re.match(r"The new :class:\x60~?([^ \x60]+)\x60", line)
            if match and SYMBOL.fullmatch(match[1]):
                yield source.occurrence(i, end, heading, match[1], "reference", "release-feature", event)


def parse_release(files, release):
    parsers = {DOC: settings, GLOBAL: lambda s: assignments(s, template=False),
               TEMPLATE: lambda s: assignments(s, template=True), STORAGE: storage}
    records = []
    for path in (DOC, GLOBAL, TEMPLATE, STORAGE, *RELEASE_NOTES[release]):
        source = Source(release, path, files[release, path])
        records.extend(parsers.get(path, release_notes)(source))
    # Detect contradictory defaults where both sources present a plain boolean.
    values = defaultdict(set)
    for item in records:
        if item.surface == "framework" and (m := re.fullmatch(
            r"(?:Default: \x60\x60|[A-Z_0-9]+ = )(True|False)(?:\x60\x60)?", item.snippet
        )):
            values[item.subject].add(m[1])
    if any(len(values) > 1 for values in values.values()):
        raise CorpusError("conflicting_framework_sources")
    return records


def parse_corpus(files):
    return [record for release in ACTIVE for record in parse_release(files, release)]
