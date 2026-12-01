"""Check package licenses after running uv build --all-packages."""

import sys
import tarfile
import zipfile
from email.parser import BytesParser
from pathlib import Path

PACKAGES = Path(__file__).resolve().parent


def check_distribution_licenses(dist: Path, project: str) -> None:
    name = project.replace("-", "_")
    expected = (PACKAGES / project / "LICENSE").read_bytes()
    (sdist,) = dist.glob(f"{name}-*.tar.gz")
    (wheel,) = dist.glob(f"{name}-*.whl")

    with tarfile.open(sdist) as archive:
        license_file = archive.extractfile(f"{sdist.name.removesuffix('.tar.gz')}/LICENSE")
        assert license_file is not None and license_file.read() == expected, sdist.name

    with zipfile.ZipFile(wheel) as archive:
        (metadata_path,) = (
            path for path in archive.namelist() if path.endswith(".dist-info/METADATA")
        )
        metadata = BytesParser().parsebytes(archive.read(metadata_path))
        assert metadata["License-Expression"] == "Apache-2.0", wheel.name
        assert metadata.get_all("License-File") == ["LICENSE"], wheel.name
        license_path = metadata_path.removesuffix("METADATA") + "licenses/LICENSE"
        assert archive.read(license_path) == expected, wheel.name


if __name__ == "__main__":
    for package in ("zeish", "harbor-zeish"):
        check_distribution_licenses(Path(sys.argv[1]), package)
        print(f"{package}: sdist and wheel include the declared license")
