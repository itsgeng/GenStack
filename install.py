"""Install the GenStack user skill and set the Codex per-session agent limit."""
import argparse
import codecs
from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

if sys.version_info < (3, 11):
    raise SystemExit("GenStack installation requires Python 3.11 or newer.")
import tomllib

SOURCE = Path(__file__).resolve().parent / "genstack"
LIMIT = "max_concurrent_threads_per_session"
LEGACY = "max_threads"
SETTING = f"{LIMIT} = 100"
AGENTS = r"""["']?agents["']?"""


def candidates(text, key, remove=False):
    """Propose local edits. Only a semantically verified result can be written."""
    if key:
        assignment = rf"""({AGENTS}[ \t]*\.[ \t]*)?["']?{key}["']?([ \t]*=[ \t]*)[+-]?[\w.]+"""
        for match in re.finditer(assignment, text):
            replacement = "" if remove else (match[1] or "") + LIMIT + match[2] + "100"
            yield text[:match.start()] + replacement + text[match.end():]
        return

    nl = "\r\n" if "\r\n" in text else "\n"
    for header in re.finditer(rf"(?m)^[ \t]*\[[ \t]*{AGENTS}[ \t]*\][^\r\n]*", text):
        yield text[:header.end()] + nl + SETTING + text[header.end():]
    for inline in re.finditer(rf"(?m)^[ \t]*{AGENTS}[ \t]*=[ \t]*\{{[ \t]*", text):
        rest = text[inline.end():]
        yield text[:inline.end()] + SETTING + ("" if rest.startswith("}") else ", ") + rest
    gap = "" if not text or text.endswith(nl + nl) else nl if text.endswith(nl) else nl + nl
    yield text + gap + "[agents]" + nl + SETTING + nl
    yield "agents." + SETTING + nl + text


def verified(text, expected, key, remove=False):
    # A spelling match inside a string, profile or nested agent must never win.
    for proposal in candidates(text, key, remove):
        try:
            if tomllib.loads(proposal) == expected:
                return proposal
        except tomllib.TOMLDecodeError:
            continue
    raise ValueError("Cannot safely edit this TOML layout. Set [agents] " + SETTING + " manually.")


def configure(data):
    text = data.decode("utf-8-sig")
    expected = tomllib.loads(text)
    agents = expected.setdefault("agents", {})
    if not isinstance(agents, dict):
        raise ValueError("Expected an [agents] table in config.toml.")
    if LEGACY in agents and LIMIT in agents:
        del agents[LEGACY]
        text = verified(text, expected, LEGACY, remove=True)
    if type(agents.get(LIMIT)) is not int or agents[LIMIT] != 100:
        key = LEGACY if LEGACY in agents else LIMIT if LIMIT in agents else None
        agents.pop(LEGACY, None)
        agents[LIMIT] = 100
        text = verified(text, expected, key)
    return text.encode("utf-8-sig" if data.startswith(codecs.BOM_UTF8) else "utf-8")


def check_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode) or (os.name == "nt" and
                                    info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"Refusing to install through a link or junction: {path}")


def check_path(path):
    trusted = Path.home().parents
    for part in (*reversed(path.parents), path):
        if part not in trusted:
            check_link(part)


def skill_files(root):
    check_link(root)
    files = {}
    for child in root.iterdir():
        check_link(child)
        if child.name == "__pycache__" or child.suffix in (".pyc", ".pyo"):
            continue
        if child.is_dir():
            files[child.name] = skill_files(child)
        elif child.is_file():
            files[child.name] = child.read_bytes()
        else:
            raise ValueError(f"Unexpected entry in skill: {child}")
    return files


def write_skill(root, files):
    root.mkdir()
    for name, content in files.items():
        if isinstance(content, dict):
            write_skill(root / name, content)
        else:
            (root / name).write_bytes(content)


@contextmanager
def replace_skill(skill, source, previous, backup):
    if source == previous:
        yield
        return
    skill.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=skill.parent.parent) as tmp:
        staged = Path(tmp) / "genstack"
        write_skill(staged, source)
        if previous is not None:
            backup.parent.mkdir(parents=True)
            print(f"Skill backup: {backup}")
            skill.rename(backup)
        try:
            staged.rename(skill)
            yield
        except BaseException:
            if not staged.exists():
                skill.rename(staged)
            if previous is not None:
                backup.rename(skill)
            raise


def write_config(config, before, after, stamp):
    check_path(config)
    config.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=config.parent) as tmp:
        staged = Path(tmp) / "config.toml"
        staged.touch(mode=0o600)
        staged.write_bytes(after)
        if (config.read_bytes() if config.exists() else None) != before:
            raise ValueError("config.toml changed during installation. Retry.")
        if before is not None:
            backup = config.with_name(f"config.toml.genstack-{stamp}.bak")
            with open(backup, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as out:
                out.write(before)
            print(f"Config backup: {backup}")
        staged.replace(config)


def install(dry_run):
    home = Path.home()
    base = home / ".agents"
    skill = base / "skills" / "genstack"
    config = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser().absolute() / "config.toml"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = base / "genstack-backups" / stamp / "genstack"
    for path in (skill, config):
        check_path(path)
    if config.is_relative_to(skill) or ".." in config.parts:
        raise ValueError(f"Use a separate Codex home without '..': {config.parent}")
    if config.exists() and not config.is_file():
        raise ValueError(f"Expected a file: {config}")

    before = config.read_bytes() if config.exists() else None
    after = configure(before or b"")
    source = skill_files(SOURCE)
    if "SKILL.md" not in source:
        raise ValueError(f"Missing skill in {SOURCE}")
    previous = skill_files(skill) if skill.exists() else None
    if previous is not None and previous != source:
        check_path(backup)
    print(f"Skill: {skill} ({'unchanged' if previous == source else 'install'})")
    print(f"Config: {config} ({'unchanged' if before == after else 'update'})")
    print("[agents] " + SETTING)
    if dry_run:
        if previous is not None and previous != source:
            print(f"Planned skill backup: {backup}")
        if before is not None and before != after:
            print(f"Planned config backup: {config}.genstack-{stamp}.bak")
        print("Dry run. No files changed.")
        return

    with replace_skill(skill, source, previous, backup):
        if before != after:
            write_config(config, before, after, stamp)
    print("GenStack is ready. Existing Orchestrators with auto-reload check on their next wake, "
          "resumption or work cycle. Ask older threads to reload GenStack in place once.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--dry-run", action="store_true", help="show planned changes without writing files")
    try:
        install(parser.parse_args().dry_run)
    except (OSError, ValueError) as error:
        sys.exit(f"GenStack installation failed: {error}")
