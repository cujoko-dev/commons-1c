import sys
from pathlib import Path

from appdirs import site_data_dir
from cjk_commons.settings import get_path_attribute
from loguru import logger

from commons_1c.version import get_version_as_number, get_version_as_parts

logger.disable(__name__)


def _get_default_config_file_path() -> Path:
    try:
        data_dir = Path(site_data_dir("1CEStart", "1C"))
    except Exception as error:
        # pywin32 reports ERROR_PATH_NOT_FOUND; appdirs' ctypes backend instead
        # ignores that HRESULT and returns a relative path from an empty buffer.
        if sys.platform != "win32" or getattr(error, "hresult", None) != -2147024893:
            raise
    else:
        if sys.platform != "win32" or data_dir.is_absolute():
            return data_dir / "1CEStart.cfg"

    import winreg

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
    ) as key:
        common_data, _ = winreg.QueryValueEx(key, "Common AppData")
    common_data_path = Path(common_data)
    if not common_data_path.is_absolute() or not common_data_path.is_dir():
        raise FileNotFoundError(
            "Common AppData registry path is not an existing absolute directory"
        )
    return common_data_path / "1C" / "1CEStart" / "1CEStart.cfg"


def get_last_exe_file_fullpath(
    file_name: str, major_version: str | None = None, **kwargs
) -> Path | None:
    """Получить путь к exe-файлу из последней установленной платформы 1С

    Args:
        - file_name (str) -- Имя файла

    Raises:
        - FileExistsError -- Возникает, если файл не существует

    Returns:
        - Path -- Путь к exe-файлу
    """

    result = None

    config_file_path = get_path_attribute(
        kwargs,
        "config_file_path",
        default_path=(
            None if "config_file_path" in kwargs else _get_default_config_file_path()
        ),
        is_dir=False,
        check_if_exists=False,
    )

    if config_file_path.is_file():
        installed_location_paths = []

        with config_file_path.open(encoding="utf-16") as config_file:
            for line in config_file.readlines():
                key_and_value = line.split("=")
                if key_and_value[0] == "InstalledLocation":
                    value = "=".join(key_and_value[1:])
                    installed_location_paths.append(Path(value.rstrip("\n")))

        platform_versions = []
        major_version_parts = (
            get_version_as_parts(major_version)[:2] if major_version else None
        )

        for installed_location_path in installed_location_paths:
            if installed_location_path.is_dir():
                # todo
                for version_dir_path in installed_location_path.rglob("*"):
                    version_as_number = get_version_as_number(version_dir_path.name)
                    if version_as_number:
                        if major_version_parts:
                            version_dir_parts = get_version_as_parts(
                                version_dir_path.name
                            )
                            if version_dir_parts[:2] != major_version_parts:
                                continue

                        exe_file_path = Path(version_dir_path, "bin", file_name)
                        if exe_file_path.is_file():
                            platform_versions.append((version_as_number, exe_file_path))

        platform_versions_reversed = sorted(
            platform_versions, key=lambda x: x[0], reverse=True
        )

        if platform_versions_reversed:
            result = platform_versions_reversed[0][1]
    else:
        raise FileExistsError("1CEStart.cfg file does not exist")

    return result
