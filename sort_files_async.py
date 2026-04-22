import argparse
import asyncio
import logging
import shutil
from pathlib import Path
from uuid import uuid4


LOGGER = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Asynchronously read files from source folder and copy them to "
            "output subfolders by file extension."
        )
    )
    parser.add_argument("source", type=Path, help="Path to source folder.")
    parser.add_argument("output", type=Path, help="Path to output folder.")
    return parser.parse_args()


def _collect_files(source: Path) -> list[Path]:
    return [path for path in source.rglob("*") if path.is_file()]


def _build_unique_path(target: Path, filename: str) -> Path:
    destination = target / filename
    if not destination.exists():
        return destination

    stem = Path(filename).stem
    suffix = Path(filename).suffix
    return target / f"{stem}_{uuid4().hex[:8]}{suffix}"


async def copy_file(file_path: Path, output: Path, semaphore: asyncio.Semaphore) -> None:
    async with semaphore:
        try:
            extension = file_path.suffix.lower().lstrip(".") or "no_extension"
            target_folder = output / extension

            await asyncio.to_thread(target_folder.mkdir, parents=True, exist_ok=True)
            destination = await asyncio.to_thread(
                _build_unique_path, target_folder, file_path.name
            )
            await asyncio.to_thread(shutil.copy2, file_path, destination)
        except Exception as error:  # noqa: BLE001
            LOGGER.exception("Failed to copy '%s': %s", file_path, error)


async def read_folder(source: Path, output: Path) -> None:
    try:
        files = await asyncio.to_thread(_collect_files, source)
    except Exception as error:  # noqa: BLE001
        LOGGER.exception("Failed to read source folder '%s': %s", source, error)
        return

    if not files:
        LOGGER.info("No files found in '%s'.", source)
        return

    semaphore = asyncio.Semaphore(100)
    tasks = [copy_file(file_path, output, semaphore) for file_path in files]
    await asyncio.gather(*tasks, return_exceptions=False)
    LOGGER.info("Processed files: %s", len(files))


async def async_main() -> None:
    args = parse_args()
    source = args.source.resolve()
    output = args.output.resolve()

    if not source.exists():
        LOGGER.error("Source folder does not exist: %s", source)
        return

    if not source.is_dir():
        LOGGER.error("Source path is not a directory: %s", source)
        return

    await read_folder(source, output)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    asyncio.run(async_main())


if __name__ == "__main__":
    main()
