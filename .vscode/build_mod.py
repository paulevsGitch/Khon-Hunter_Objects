import json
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
json_path = root / "mod.json"

if not json_path.is_file():
	raise SystemExit("Ошибка: в корне рабочей папки не найден mod.json")

try:
	data = json.loads(json_path.read_text(encoding="utf-8-sig"))
except json.JSONDecodeError as e:
	raise SystemExit(f"Ошибка разбора mod.json: {e}")

if not isinstance(data, dict):
	raise SystemExit("Ошибка: корневой элемент mod.json должен быть JSON-объектом")

mod_name = str(data.get("name", "")).strip()
version = str(data.get("version", "")).strip()

if not mod_name or not version:
	raise SystemExit("Ошибка: в mod.json должны быть заданы name и version")

archive_base = re.sub(r"\s+", "_", mod_name)
archive_base = re.sub(
	r'[<>:"/\\|?*\x00-\x1f]',
	"_",
	archive_base,
).strip("._ ")

if not archive_base:
	raise SystemExit("Ошибка: некорректное значение name в mod.json")

builds_dir = root / "builds"
builds_dir.mkdir(parents=True, exist_ok=True)

archive_path = builds_dir / f"{archive_base}_v{version}.zip"
textures_dir = root.parent / "textures"

with zipfile.ZipFile(
	archive_path,
	"w",
	compression=zipfile.ZIP_DEFLATED,
) as archive:
	for path in root.rglob("*"):
		relative = path.relative_to(root)

		if relative.parts[0] in ignore:
			continue

		archive_name = (Path(root.name) / relative).as_posix()

		if path.is_dir():
			archive.write(path, archive_name.rstrip("/") + "/")
		elif path.is_file():
			archive.write(path, archive_name)

print(f"Archive packed: {archive_path}")