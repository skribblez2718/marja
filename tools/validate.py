"""Read-only validation for Marja and standalone copies of its corpus."""

import argparse
from collections import Counter
from collections.abc import Iterator
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from urllib.parse import unquote, urlsplit

CORPUS_PATH = Path("docs/agents/security")
SOURCE_INVENTORY = Path(__file__).resolve().with_name("corpus.sha256")
SKILL_PATH = Path(".agents/skills/setup/SKILL.md")
CLAUDE_WRAPPER = Path(".claude/skills/setup/SKILL.md")
CLAUDE_WRAPPER_ROUTE = (
    "- [Canonical setup skill](../../../.agents/skills/setup/SKILL.md): "
    "MUST READ FOR every setup invocation — read it in full and carry out its "
    "instructions with the original user arguments unchanged."
)
ROOT_BUDGET = (60, 4_096)
PAGE_BUDGET = (250, 16_384)
SKILL_DESCRIPTION_LIMIT = 1_024  # Agent Skills frontmatter limit.
REQUIRED_SECTIONS = (
    "Inputs",
    "Analyze and propose",
    "Recommended layout",
    "Integrate with an existing system",
    "Apply, verify and recover",
)
CORPUS_INDEX = "AGENTS.md"
ROUTE = re.compile(
    r"- \[[^\[\]]+\]\(([^()\s]+)\): (?:MUST READ FOR|READ WHEN|CONSULT WHEN) "
    r"\S.*? — \S.*"
)
H1 = re.compile(r"# \S.*")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", re.M)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
DEST = r"(?:<([^<>\n]+)>|((?:[^\s()<>]|\([^()\n]*\))+))"
INLINE = re.compile(r"(?<!\\)\]\(\s*" + DEST + r"(?:\s+[\"'][^\n]*?[\"'])?\s*\)")
DEFINITION = re.compile(r"^ {0,3}\[([^\[\]\n]+)\]:[ \t]*" + DEST, re.M)
REFERENCE = re.compile(r"(?<!\\)\[([^\[\]]+)\]\[([^\[\]\n]*)\]")
HTML_LINK = re.compile(r"<(?:a|img)\b[^>]*?\b(?:href|src)=[\"']([^\"']+)[\"']", re.I)
ANCHOR = re.compile(r"<[a-z][^>]*?\b(?:id|name)=[\"']([^\"']+)[\"']", re.I)
WEB_URL = re.compile(r"https?://[^\s<>`\"']+", re.I)
PRIVATE_PATH = re.compile(
    r"(?i)(?:/(?:home|users)/[^\s`/]+/|(?<!\w)[A-Z]:[\\/](?=[\w .])|file://|\\\\[^\s\\]+\\)"
)
# Check obvious doc/repo path spellings outside Markdown link syntax, not protocol examples.
PROSE_PATH = re.compile(
    r"(?<![\w./-])(?:(?:\.\.?/|~/|/)(?:[\w.-]+/)*[\w.-]+/?|"
    r"(?:\$\{?PROJECT_ROOT\}?|docs|\.pi|\.agents|\.claude)/[\w./-]+|"
    r"(?:apps|scripts|packages)/(?:[\w.-]+/)*(?:[\w.-]+\.\w+|[\w.-]+/)|"
    r"(?:[\w.-]+/)*[\w.-]+\.(?:mdx|md)\b)"
)
HISTORY_PAIR = re.compile(
    r"^  - `(docs/agents/security/[^`]+\.md)` → `(docs/agents/security/[^`]+\.md)`$"
)

SHA256 = re.compile(r"[0-9a-f]{64}")
NONPORTABLE = re.compile(r'[<>:"\\|?*\x00-\x1f]|[ .]$')


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def corpus_path(value: str) -> str:
    if any(not part or NONPORTABLE.search(part) for part in value.split("/")):
        raise ValueError(f"invalid corpus-relative path: {value!r}")
    return value


def load_inventory(data: bytes) -> dict[str, str]:
    inventory: dict[str, str] = {}
    text = data.decode("utf-8")
    if not text.endswith("\n"):
        raise ValueError("source inventory must end with LF")
    for line in text[:-1].split("\n"):
        digest, separator, path = line.partition("  ")
        if not separator or not SHA256.fullmatch(digest) or corpus_path(path) in inventory:
            raise ValueError(f"invalid or duplicate inventory entry: {line!r}")
        inventory[path] = digest
    if CORPUS_INDEX not in inventory:
        raise ValueError("source inventory is missing the corpus index")
    if list(inventory) != sorted(inventory):
        raise ValueError("source inventory must be sorted by path")
    return inventory


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate adaptation key: {key!r}")
        result[key] = value
    return result


def adapted_inventory(source: bytes, expected: dict[str, str], plan: Path) -> dict[str, str]:
    data = json.loads(plan.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {"source_inventory_sha256", "changes"}:
        raise ValueError("expected source_inventory_sha256 and changes in adaptation record")
    if data["source_inventory_sha256"] != hashlib.sha256(source).hexdigest():
        raise ValueError("adaptation record names a different source inventory")
    changes = data["changes"]
    if not isinstance(changes, dict) or not changes or not changes.keys() <= expected.keys():
        raise ValueError("expected nonempty changes keyed by pinned source paths")
    result: dict[str, str] = {}
    for path, source_digest in expected.items():
        destination, digest = path, source_digest
        if path in changes:
            row = changes[path]
            if (
                not isinstance(row, dict)
                or set(row) != {"destination", "sha256", "delta"}
                or not all(isinstance(value, str) for value in row.values())
            ):
                raise ValueError(f"invalid adaptation row: {path!r}")
            destination, digest = corpus_path(row["destination"]), row["sha256"]
            if not SHA256.fullmatch(digest) or not row["delta"].strip():
                raise ValueError(f"missing destination digest or delta: {path!r}")
            if (destination, digest) == (path, source_digest):
                raise ValueError(f"unchanged path in adaptation record: {path!r}")
        if destination in result:
            raise ValueError(f"adaptation destination collision: {destination!r}")
        result[destination] = digest
    return result


def markdown_body(text: str, *, keep_code: bool = False) -> str:
    """Exclude fenced examples while retaining Markdown heading and link syntax."""
    fence = ""
    lines = []
    for line in text.splitlines():
        marker = FENCE.fullmatch(line)
        if fence:
            if (
                marker
                and marker[1][0] == fence[0]
                and len(marker[1]) >= len(fence)
                and not marker[2].strip()
            ):
                fence = ""
            lines.append("")
        elif marker:
            fence = marker[1]
            lines.append("")
        else:
            # Preserve backquoted prose separately for the path audit.
            lines.append(line if keep_code else re.sub(r"(`+)(.*?)\1", "", line))
    return "\n".join(lines)


def route_target(line: str) -> str | None:
    match = ROUTE.fullmatch(line)
    return match[1] if match and line.count("](") == 1 else None


def skill_body(text: str) -> str | None:
    header = re.match(r"\A---\nname: setup\ndescription: ([^\n]+)\n---\n", text)
    if (
        not header
        or not header[1].strip()
        or len(header[1]) > SKILL_DESCRIPTION_LIMIT
        or re.search(r"[:#]\s|[\x00-\x1f]|^[!&*{}\[\]>,|%@`'\"-]", header[1])
    ):
        return None
    return text[header.end():]


def link_destinations(text: str) -> Iterator[str]:
    for m in INLINE.finditer(text):
        yield m[1] or m[2]
    for m in DEFINITION.finditer(text):
        yield m[2] or m[3]
    yield from HTML_LINK.findall(text)


def anchors(text: str) -> set[str]:
    explicit = set(ANCHOR.findall(text))
    headings: set[str] = set()
    for title in HEADING.findall(text):
        title = INLINE.sub("]", title).replace("&amp;", "&")
        slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        candidate = slug
        suffix = 1
        while candidate in headings:
            candidate = f"{slug}-{suffix}"
            suffix += 1
        headings.add(candidate)
    return explicit | headings


def raise_walk_error(error: OSError) -> None:
    raise error


class Validator:
    def __init__(self, root: Path, corpus_only: bool, expected: dict[str, str]) -> None:
        self.root = root
        self.corpus_only = corpus_only
        self.corpus = root if corpus_only else root / CORPUS_PATH
        self.expected = expected
        self.errors: list[str] = []
        self.files: set[Path] = set()
        self.pages: dict[Path, str] = {}
        self.link_count = 0
        self.prose_count = 0

    def error(self, path: Path, message: str) -> None:
        self.errors.append(f"{path.relative_to(self.root)}: {message}")

    def inventory(self) -> None:
        for parent, dirs, files in os.walk(self.root, onerror=raise_walk_error):
            directory = Path(parent)
            dirs[:] = sorted(
                d for d in dirs
                if directory.is_relative_to(self.corpus) or d not in {".git", "__pycache__"}
            )
            names = sorted(dirs + files)
            folded = Counter(name.casefold() for name in names)
            for name in names:
                path = directory / name
                mode = path.lstat().st_mode
                if folded[name.casefold()] > 1 or NONPORTABLE.search(name):
                    self.error(path, "nonportable or case-colliding filename")
                if stat.S_ISLNK(mode):
                    if name in dirs:
                        dirs.remove(name)
                    self.error(path, "unexpected symlink (not followed)")
                elif stat.S_ISREG(mode):
                    self.files.add(path)
                elif not stat.S_ISDIR(mode):
                    self.error(path, "not a regular file or directory")

    def corpus_files(self) -> dict[str, Path]:
        return {
            path.relative_to(self.corpus).as_posix(): path
            for path in self.files if path.is_relative_to(self.corpus)
        }

    def check_inventory(self) -> None:
        actual = self.corpus_files()
        for name in sorted(self.expected.keys() - actual.keys()):
            self.error(self.corpus / name, "missing inventory file")
        for name in sorted(actual.keys() - self.expected.keys()):
            self.error(actual[name], "unexpected inventory file")
        for name in sorted(actual.keys() & self.expected.keys()):
            if file_digest(actual[name]) != self.expected[name]:
                self.error(actual[name], "SHA-256 mismatch against inventory")

    def read(self, path: Path, limit: int) -> str | None:
        if path not in self.files:
            self.error(path, "missing regular file")
            return None
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
        if not data or len(data) > limit:
            self.error(path, f"expected 1–{limit} bytes")
            return None
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            self.error(path, "expected UTF-8")
            return None

    def collect_pages(self) -> None:
        for path in sorted(self.files):
            if path.suffix.lower() != ".md":
                continue
            max_lines, max_bytes = (
                ROOT_BUDGET
                if not self.corpus_only and path == self.root / "AGENTS.md"
                else PAGE_BUDGET
            )
            text = self.read(path, max_bytes)
            if text is None:
                continue
            if len(text.splitlines()) > max_lines:
                self.error(path, f"exceeds {max_lines}-line budget")
            if "\x00" in text:
                self.error(path, "NUL in Markdown")
            self.pages[path] = text

    def local_path(self, source: Path, base: Path, target: str) -> Path | None:
        boundary = self.corpus if source.is_relative_to(self.corpus) else self.root
        parts = PurePosixPath(target).parts
        if (
            target.startswith(("/", "~"))
            or "\\" in target
            or ":" in target
            or any(ord(char) < 32 for char in target)
        ):
            self.error(source, f"nonportable local path: {target!r}")
            return None
        path = base
        for part in parts:
            path = path.parent if part == ".." else path / part
            if not path.is_relative_to(boundary):
                area = "corpus" if boundary == self.corpus else "project"
                self.error(source, f"reference escapes {area}: {target!r}")
                return None
            if path.is_symlink():
                self.error(source, f"reference traverses symlink: {target!r}")
                return None
        return path

    def check_links(self) -> None:
        bodies = {path: markdown_body(text) for path, text in self.pages.items()}
        page_anchors = {
            path: anchors(markdown_body(text, keep_code=True))
            for path, text in self.pages.items()
        }
        for path, text in bodies.items():
            refs = {" ".join(m[1].lower().split()) for m in DEFINITION.finditer(text)}
            for m in REFERENCE.finditer(text):
                label = " ".join((m[2] or m[1]).lower().split())
                if label not in refs:
                    self.error(path, f"undefined link reference: {label!r}")
            for dest in link_destinations(text):
                self.link_count += 1
                try:
                    url = urlsplit(dest)
                except ValueError:
                    self.error(path, f"invalid link: {dest!r}")
                    continue
                if url.scheme.lower() in {"https", "http"} and url.hostname:
                    continue
                if url.scheme or url.netloc:
                    self.error(path, f"unsupported or nonportable link: {dest!r}")
                    continue
                decoded = unquote(url.path)
                target = (
                    self.local_path(path, path.parent, decoded) if decoded else path
                )
                if target is None:
                    continue
                if target not in self.files:
                    self.error(path, f"missing local link target: {dest!r}")
                elif url.fragment and unquote(url.fragment) not in page_anchors.get(
                    target, set()
                ):
                    self.error(path, f"missing fragment: {dest!r}")

    def check_prose(self) -> None:
        history = self.corpus / "assurance/acceptance/module-acceptance-records.md"
        for path, text in self.pages.items():
            if PRIVATE_PATH.search(WEB_URL.sub("", text)):
                self.error(path, "nonportable filesystem path in prose or example")
            if not path.is_relative_to(self.corpus):
                continue
            record_history = False
            for number, line in enumerate(text.splitlines(), 1):
                if path == history:
                    if line.startswith(
                        "- **Second-stage path history (packet membership unchanged):**"
                    ):
                        record_history = True
                    elif not line.startswith("  - "):
                        record_history = False
                previous = HISTORY_PAIR.fullmatch(line) if record_history else None
                # URLs and link destinations are checked separately. Audit bare paths and code spans.
                bare = WEB_URL.sub(
                    "", HTML_LINK.sub("", DEFINITION.sub("", INLINE.sub("]", line)))
                )
                for match in PROSE_PATH.finditer(bare):
                    target = match[0].rstrip(".")
                    if previous and target == previous[1]:
                        continue  # Only the old operand of a marked historical pair may be absent.
                    if target.startswith(CORPUS_PATH.as_posix() + "/"):
                        target = target.removeprefix(CORPUS_PATH.as_posix() + "/")
                        base = self.corpus
                    elif target.startswith(("../", "./")) or target.endswith(
                        (".md", ".mdx")
                    ):
                        base = path.parent
                    elif re.match(
                        r"(?:\$|docs/|apps/|scripts/|packages/|\.pi/|\.agents/|\.claude/)",
                        target,
                    ):
                        self.error(
                            path, f"line {number}: out-of-corpus prose path: {target!r}"
                        )
                        continue
                    else:
                        continue  # Non-document absolute paths are often target-system examples.
                    self.prose_count += 1
                    resolved = self.local_path(path, base, target)
                    if (
                        resolved is not None
                        and resolved not in self.files
                        and not (target.endswith("/") and resolved.is_dir())
                    ):
                        self.error(
                            path, f"line {number}: missing prose path: {match[0]!r}"
                        )

    def check_routes(self) -> None:
        tree = self.corpus if self.corpus_only else self.root / "docs/agents"
        expected: dict[Path, set[str]] = {}
        for page in self.pages:
            if not page.is_relative_to(tree):
                continue
            directory = page.parent
            children = expected.setdefault(directory / "AGENTS.md", set())
            if page.name != "AGENTS.md":
                children.add(page.name)
            while directory != tree:
                child = directory
                directory = directory.parent
                expected.setdefault(directory / "AGENTS.md", set()).add(
                    f"{child.name}/AGENTS.md"
                )
        for index, children in sorted(expected.items()):
            lines = [
                line for line in self.pages.get(index, "").splitlines() if line.strip()
            ]
            if not lines or not H1.fullmatch(lines[0]):
                self.error(index, "index must start with one H1")
            actual = []
            for line in lines[1:]:
                target = route_target(line)
                if target:
                    actual.append(target)
                else:
                    self.error(index, f"invalid one-line route: {line[:100]!r}")
            for name in sorted(children - set(actual)):
                self.error(index, f"missing direct-child route: {name}")
            for name in sorted(set(actual) - children):
                self.error(index, f"not a direct-child route: {name}")
            for name, count in Counter(actual).items():
                if count > 1:
                    self.error(index, f"duplicate route: {name}")
        if not self.corpus_only:
            root = self.root / "AGENTS.md"
            text = self.pages.get(root, "")
            lines = text.splitlines()
            if (
                not lines
                or not H1.fullmatch(lines[0])
                or sum(bool(H1.fullmatch(line)) for line in lines) != 1
            ):
                self.error(root, "bootstrap must start with exactly one H1")
            index_target = "docs/agents/AGENTS.md"
            visible = re.sub(r"<!--.*?(?:-->|\Z)", "", text, flags=re.S)
            routes = [
                target for line in markdown_body(visible, keep_code=True).splitlines()
                if (target := route_target(line)) is not None
            ]
            links = list(link_destinations(markdown_body(text)))
            if routes != [index_target] or links != [index_target]:
                self.error(
                    root, "bootstrap must have one triggered route to the next-level agent index and no other links"
                )
            for page in self.pages:
                if (
                    page.name == "AGENTS.md"
                    and page != root
                    and not page.is_relative_to(tree)
                ):
                    self.error(page, "AGENTS.md outside the agent routing tree")

    def check_setup(self) -> None:
        shim = self.root / "CLAUDE.md"
        text = self.pages.get(shim, "")
        lines = [line for line in text.splitlines() if line.strip()]
        if (
            len(lines) != 2
            or "<!--" in text
            or not H1.fullmatch(lines[0])
            or route_target(lines[1]) != "AGENTS.md"
            or list(link_destinations(markdown_body("\n".join(lines)))) != ["AGENTS.md"]
        ):
            self.error(shim, "expected one H1 and one triggered Markdown route to AGENTS.md")

        wrapper = self.root / CLAUDE_WRAPPER
        if wrapper not in self.files or set(wrapper.parent.iterdir()) != {wrapper}:
            self.error(
                wrapper.parent, "expected a real setup directory containing only regular SKILL.md"
            )

        skill = self.root / SKILL_PATH
        for path in (skill, wrapper):
            text = self.pages.get(path, "")
            body = skill_body(text)
            if body is None:
                self.error(
                    path, "expected portable name/description frontmatter with plain-text description"
                )
            if re.search(r"\$(?:ARGUMENTS\b|\d)", text):
                self.error(path, "harness-specific argument substitution")
            if path == wrapper and body is not None and body.strip("\n") != CLAUDE_WRAPPER_ROUTE:
                self.error(
                    path, "expected only the triggered canonical setup route with unchanged argument forwarding"
                )
        text = self.pages.get(skill, "")
        for section in REQUIRED_SECTIONS:
            if f"## {section}" not in text.splitlines():
                self.error(skill, f"missing setup section: {section}")
        for mode in ("recommended", "integrate"):
            if f"`{mode} <target>`" not in text:
                self.error(skill, f"missing invocation form: {mode} <target>")

    def run(self, *, inventory_candidate: bool = False) -> bool:
        if self.root.is_symlink() or not self.root.is_dir():
            self.error(self.root, "expected a directory")
            return False
        self.inventory()
        if not inventory_candidate:
            self.check_inventory()
        self.collect_pages()
        required = [self.corpus / CORPUS_INDEX]
        if not self.corpus_only:
            required.extend(
                self.root / name
                for name in (
                    "README.md",
                    "docs/agents/AGENTS.md",
                    "docs/agents/project.md",
                    "docs/humans/index.md",
                    "docs/humans/setup.md",
                )
            )
        for path in required:
            if path not in self.files:
                self.error(path, "missing required file")
        self.check_routes()
        self.check_links()
        self.check_prose()
        if not self.corpus_only:
            self.check_setup()
        return not self.errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus",
        type=Path,
        help="validate an exact copy of the pinned corpus, including renamed roots",
    )
    parser.add_argument(
        "--adaptation", type=Path,
        help="verify --corpus against a separately approved adaptation record",
    )
    parser.add_argument(
        "--inventory-candidate", action="store_true",
        help="maintainer only: structurally check local Marja and print a candidate inventory",
    )
    args = parser.parse_args()
    if args.adaptation and not args.corpus:
        parser.error("--adaptation requires --corpus")
    if args.inventory_candidate and args.corpus:
        parser.error("--inventory-candidate only operates on local Marja")
    try:
        if args.corpus and args.corpus.is_symlink():
            raise ValueError("--corpus must name a directory, not a symlink")
        root = (
            args.corpus.resolve(strict=True)
            if args.corpus
            else Path(__file__).resolve().parents[1]
        )
        expected = {}
        if not args.inventory_candidate:
            if SOURCE_INVENTORY.is_symlink() or not SOURCE_INVENTORY.is_file():
                raise ValueError("trusted Marja inventory must be a regular file")
            source = SOURCE_INVENTORY.read_bytes()
            expected = load_inventory(source)
            if args.adaptation:
                expected = adapted_inventory(source, expected, args.adaptation)
        validator = Validator(root, args.corpus is not None, expected)
        if validator.run(inventory_candidate=args.inventory_candidate):
            if args.inventory_candidate:
                candidate = "".join(
                    f"{file_digest(path)}  {corpus_path(name)}\n"
                    for name, path in sorted(validator.corpus_files().items())
                )
                print(candidate, end="")
                return 0
            identity = (
                "adapted corpus matches supplied record (not an exact copy)"
                if args.adaptation else "exact match to Marja inventory"
            )
            print(
                f"OK: {len(expected)} corpus files, {identity}; "
                f"{len(validator.pages)} Markdown files, {validator.link_count} link destinations, "
                f"{validator.prose_count} corpus prose path references"
            )
            return 0
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"validation could not complete: {error}\n")
    parser.exit(1, "\n".join(validator.errors) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
