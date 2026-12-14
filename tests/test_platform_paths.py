import pytest

from commons_1c import platform_


class ShellPathError(Exception):
    hresult = -2147024893


def shell_failure(*args):
    raise ShellPathError("Shell folder unavailable")


def make_config(tmp_path):
    root = tmp_path / "platforms"
    for version in ("8.3.20.1", "8.3.27.2", "8.5.1.1"):
        exe = root / version / "bin" / "1cv8.exe"
        exe.parent.mkdir(parents=True)
        exe.touch()
    config = tmp_path / "1CEStart.cfg"
    config.write_text(f"InstalledLocation={root}\n", encoding="utf-16")
    return config, root


def test_explicit_config_does_not_resolve_shell_folder(tmp_path, monkeypatch):
    config, root = make_config(tmp_path)
    monkeypatch.setattr(platform_, "site_data_dir", shell_failure)
    assert (
        platform_.get_last_exe_file_fullpath("1cv8.exe", "8.3", config_file_path=config)
        == root / "8.3.27.2" / "bin" / "1cv8.exe"
    )
    assert (
        platform_.get_last_exe_file_fullpath("1cv8.exe", config_file_path=config)
        == root / "8.5.1.1" / "bin" / "1cv8.exe"
    )


def test_normal_shell_path_is_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(platform_, "site_data_dir", lambda *args: str(tmp_path))
    assert platform_._get_default_config_file_path() == tmp_path / "1CEStart.cfg"


@pytest.mark.skipif(platform_.sys.platform != "win32", reason="Windows registry")
@pytest.mark.parametrize("invalid", [False, True])
@pytest.mark.parametrize("relative", [False, True])
def test_shell_path_not_found_uses_valid_machine_path(
    tmp_path, monkeypatch, invalid, relative
):
    import winreg

    monkeypatch.setattr(platform_, "site_data_dir", shell_failure)
    if relative:
        monkeypatch.setattr(platform_, "site_data_dir", lambda *args: "1C/1CEStart")
    root = tmp_path / "missing" if invalid else tmp_path
    monkeypatch.setattr(
        winreg, "QueryValueEx", lambda *args: (str(root), winreg.REG_SZ)
    )
    if invalid:
        with pytest.raises(FileNotFoundError):
            platform_._get_default_config_file_path()
    else:
        assert platform_._get_default_config_file_path() == (
            tmp_path / "1C" / "1CEStart" / "1CEStart.cfg"
        )


def test_unrelated_shell_error_is_not_suppressed(monkeypatch):
    def denied(*args):
        raise PermissionError("denied")

    monkeypatch.setattr(platform_, "site_data_dir", denied)
    with pytest.raises(PermissionError):
        platform_._get_default_config_file_path()
