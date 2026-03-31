"""Prompt loading utilities for the chatbot (002 foundation + 003 agent)."""

from pathlib import Path

PROMPT_FILE: Path = Path(__file__).parent / "system_prompt.txt"
SKILLS_DIR: Path = Path(__file__).parent.parent.parent / ".claude" / "skills"


def load_system_prompt() -> str:
    """Load and return the system prompt from system_prompt.txt."""
    if not PROMPT_FILE.exists():
        raise FileNotFoundError(f"System prompt file not found: {PROMPT_FILE}")
    return PROMPT_FILE.read_text(encoding="utf-8")


def load_skill(name: str) -> str:
    """Load a single skill's SKILL.md.

    Raises:
        FileNotFoundError: If the skill SKILL.md does not exist.
    """
    skill_file = SKILLS_DIR / name / "SKILL.md"
    if skill_file.exists():
        return skill_file.read_text(encoding="utf-8")
    raise FileNotFoundError(f"Skill not found: {skill_file}")


def build_full_system_prompt(skills: list[str] | None = None) -> str:
    """Build the full agent system prompt: base prompt + all listed skills.

    Args:
        skills: List of skill names (folder names under .claude/skills/).
                Each skill's SKILL.md is appended to the system prompt.
                If None or empty, only the base system prompt is returned.
    """
    parts = [load_system_prompt()]
    for name in skills or []:
        parts.append(load_skill(name))
    return "\n\n---\n\n".join(parts)
