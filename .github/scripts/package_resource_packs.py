# to run this script locally:
# tmp_dir="$(mktemp -d)"
# RUNNER_TEMP="$tmp_dir" GITHUB_OUTPUT="$tmp_dir/github-output" \
#   python3 .github/scripts/package_resource_packs.py

import json
import os
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile


def load_publishing_settings(pack: Path) -> tuple[str, str]:
    publishing_file = pack / "publishing.json"
    try:
        settings = json.loads(publishing_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON in {publishing_file}: {error}") from error

    if not isinstance(settings, dict) or not all(
        isinstance(settings.get(platform), str)
        for platform in ("modrinth", "curseforge")
    ):
        raise SystemExit(
            f"{publishing_file} must contain string IDs for modrinth and curseforge."
        )

    summary = settings.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise SystemExit(f"{publishing_file} must contain a non-empty summary.")

    return settings["modrinth"].strip(), summary.strip()


def create_pack_archive(pack: Path, output: Path, archive_name: str) -> Path:
    archive_path = output / archive_name
    publishing_file = pack / "publishing.json"

    with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
        for file in sorted(pack.rglob("*")):
            if file.is_file() and file not in (
                publishing_file, pack / "README.md",
                pack / "modrinth.png", pack / "modrinth.gif"
            ):
                archive.write(file, file.relative_to(pack))

    return archive_path


def main() -> None:
    temp = Path(os.environ["RUNNER_TEMP"])
    output = temp / "resource-packs"
    output.mkdir()
    github_output_dir = temp / "github-release-assets"
    github_output_dir.mkdir()

    packs = sorted(
        path for path in Path("src").iterdir()
        if path.is_dir() and (path / "pack.mcmeta").is_file()
    )
    if not packs:
        raise SystemExit("No resource packs found in src/.")

    # An empty Modrinth ID disables publishing there; CurseForge is not published yet.
    missing_configs = [
        pack.name for pack in packs
        if not (pack / "publishing.json").is_file()
    ]
    if missing_configs:
        raise SystemExit(
            f"Missing publishing.json for: {', '.join(missing_configs)}"
        )

    matrix = []
    for pack in packs:
        project_id, summary = load_publishing_settings(pack)
        readme = pack / "README.md"
        if not readme.is_file() or not readme.read_text(encoding="utf-8").strip():
            raise SystemExit(f"Missing or empty description: {readme}")

        icons = [
            pack / f"modrinth.{extension}"
            for extension in ("png", "gif")
            if (pack / f"modrinth.{extension}").exists()
        ]
        if len(icons) > 1:
            raise SystemExit(f"Use only one Modrinth icon in {pack}: PNG or GIF.")
        icon = icons[0] if icons else None
        if icon is not None:
            if not icon.is_file():
                raise SystemExit(f"Modrinth icon is not a file: {icon}")
            if icon.stat().st_size > 256 * 1024:
                raise SystemExit(f"Modrinth icon exceeds 256 KiB: {icon}")
            with icon.open("rb") as image:
                signature = image.read(8)
            if icon.suffix == ".png" and signature != b"\x89PNG\r\n\x1a\n":
                raise SystemExit(f"Modrinth icon is not a PNG: {icon}")
            if icon.suffix == ".gif" and signature[:6] not in (b"GIF87a", b"GIF89a"):
                raise SystemExit(f"Modrinth icon is not a GIF: {icon}")

        modrinth_archive_name = f"§l{pack.name}§r§8.zip"
        archive_path = create_pack_archive(pack, output, modrinth_archive_name)
        github_archive_name = f"{pack.name.replace(' ', '_')}.zip"
        copyfile(archive_path, github_output_dir / github_archive_name)

        if project_id:
            matrix.append(
                {
                    "name": pack.name,
                    "id": project_id,
                    "file": modrinth_archive_name,
                    "summary": summary,
                    "icon": icon.suffix[1:] if icon is not None else "",
                }
            )
        print(
            f"Packaged {pack.name} as {modrinth_archive_name} for Modrinth "
            f"and {github_archive_name} for GitHub"
        )

    with open(
        os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8"
    ) as github_output_file:
        print(
            "matrix=" + json.dumps(matrix, ensure_ascii=False),
            file=github_output_file,
        )


if __name__ == "__main__":
    main()
