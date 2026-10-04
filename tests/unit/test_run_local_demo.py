import sys

from scripts.run_local_demo import main


def test_new_synthetic_demo_file_refuses_overwrite(tmp_path, monkeypatch, capsys):
    database = tmp_path / "demo.db"
    monkeypatch.setattr(sys, "argv", ["run_local_demo", "--database", str(database)])
    assert main() == 0
    assert database.is_file()
    assert "Pending proposal IDs" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["run_local_demo", "--database", str(database)])
    try:
        main()
    except SystemExit as error:
        assert error.code == 2
    else:
        raise AssertionError("An existing demo database must be refused")
