"""Prepare the legal documents embedded in release packages."""
from __future__ import annotations

from pathlib import Path


def _plain_text_to_rtf(text: str) -> str:
    """Create a WiX-compatible RTF document from the upstream plain text."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    parts: list[str] = []
    for char in normalized:
        if char == "\\":
            parts.append(r"\\")
        elif char == "{":
            parts.append(r"\{")
        elif char == "}":
            parts.append(r"\}")
        elif char == "\n":
            parts.append("\\par\n")
        elif ord(char) > 127:
            codepoint = ord(char)
            if codepoint > 32767:
                codepoint -= 65536
            parts.append(f"\\u{codepoint}?")
        else:
            parts.append(char)
    return "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Consolas;}}\\fs18\n" + "".join(parts) + "\n}"


def prepare_legal_files(plugin_dir: Path) -> tuple[Path, Path]:
    """Copy the authoritative upstream licence and generate its RTF form."""
    license_txt = plugin_dir / "LICENSE.txt"
    upstream_candidates = (
        plugin_dir.parent / "CorridorKey2.0" / "LICENSE",
        plugin_dir / "CorridorKey2.0" / "LICENSE",
    )

    source = next((path for path in upstream_candidates if path.is_file()), None)
    if source is not None:
        text = source.read_text(encoding="utf-8")
        license_txt.write_text(text, encoding="utf-8", newline="\n")
    elif license_txt.is_file():
        text = license_txt.read_text(encoding="utf-8")
    else:
        raise FileNotFoundError(
            "The authoritative CorridorKey LICENSE was not found. "
            "Refusing to build a package without its licence terms."
        )

    license_rtf = plugin_dir / "LICENSE.rtf"
    license_rtf.write_text(_plain_text_to_rtf(text), encoding="ascii", errors="strict")
    return license_txt, license_rtf
