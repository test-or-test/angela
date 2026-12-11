# -*- coding: utf-8 -*-
from pathlib import Path

from angela_public.config import Config
from angela_public.cli import main


def test_toml_and_env(tmp_path, monkeypatch):
    cfg_path = tmp_path / "angela.toml"
    cfg_path.write_text(
        'base_url = "http://file/v1"\nmodel = "file-model"\npersona = "blank"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("ANGELA_MODEL", "env-model")
    cfg = Config.from_env(cfg_path)
    assert cfg.base_url == "http://file/v1"
    assert cfg.model == "env-model"
    assert cfg.persona == "blank"


def test_init_writes_config(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["init", "--model", "m", "--persona", "default"]) == 0
    assert (tmp_path / "angela.toml").exists()
    assert "model" in capsys.readouterr().out
