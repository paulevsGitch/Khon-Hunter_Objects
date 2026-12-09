import re
import zipfile
from pathlib import Path

ignore = {
    ".vscode",
    "builds",
    "README.md",
    "khon_hunter_logo.png",
    ".gitignore",
    "LICENSE",
    ".git"
}

root = Path.cwd()
ini_path = root / "mod.ini"

if not ini_path.is_file():
    raise SystemExit("Ошибка: в корне рабочей папки не найден mod.ini")

# Reading the name and version of the mod from mod.ini
values = {}
for line in ini_path.read_text(encoding="utf-8-sig").splitlines():
    line = line.strip()

    if not line or line.startswith((";", "#", "[")):
        continue

    match = re.match(r"^(name|version)\s*=\s*(.*?)\s*$", line, re.IGNORECASE)
    if match:
        values[match.group(1).lower()] = (
            match.group(2).strip().strip('"').strip("'")
        )

if not values.get("name") or not values.get("version"):
    raise SystemExit("Ошибка: в mod.ini должны быть заданы name и version")

# Forming a safe name for the ZIP archive
mod_name = values["name"]
version = values["version"]

archive_base = re.sub(r"\s+", "_", mod_name.strip())
archive_base = re.sub(
    r'[<>:"/\\|?*\x00-\x1f]',
    "_",
    archive_base,
).strip("._ ")

if not archive_base:
    raise SystemExit("Ошибка: некорректное значение name в mod.ini")

# Create builds if folder doesn't exist
builds_dir = root / "builds"
builds_dir.mkdir(parents=True, exist_ok=True)

archive_path = builds_dir / f"{archive_base}_v{version}.zip"
textures_dir = root.parent / "textures"

# Pack mod file and textures
with zipfile.ZipFile(
    archive_path,
    "w",
    compression=zipfile.ZIP_DEFLATED,
) as archive:
    # Everething inside working dir, except .vscode и builds.
    for path in root.rglob("*"):
        relative = path.relative_to(root)

        if relative.parts[0] in ignore:
            continue

        archive_name = (Path(root.name) / relative).as_posix()

        if path.is_dir():
            archive.write(path, archive_name.rstrip("/") + "/")
        elif path.is_file():
            archive.write(path, archive_name)

    # Add files from the textures folder with the KHO_ prefix
    # if textures_dir.is_dir():
    #     for path in textures_dir.rglob("*"):
    #         if path.is_file() and path.name.startswith("KHO_"):
    #             relative = path.relative_to(textures_dir)
    #             archive_name = (Path("textures") / relative).as_posix()
    #             archive.write(path, archive_name)

print(f"Archive packed: {archive_path}")
