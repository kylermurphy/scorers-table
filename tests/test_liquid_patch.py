"""The one Jekyll plugin, `_plugins/liquid_assign_score.rb` (docs/stage-6-spec.md, section 2)."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from test_jekyll import jekyll  # noqa: F401  (the fixture: skips without Ruby, fails in CI)

pytestmark = pytest.mark.jekyll

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "_plugins" / "liquid_assign_score.rb"


def ruby(jekyll, code: str) -> subprocess.CompletedProcess:
    """Run Ruby with the Gemfile's gems; ARGV[0] is the plugin."""
    command = [*jekyll[:-1], "ruby", "-e", code, str(PLUGIN)]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def test_the_locked_liquid_is_patched(jekyll):
    proc = ruby(jekyll, """
        require "liquid"
        load ARGV[0]
        value = {"a" => ["long text"] * 50, "b" => {"c" => "d" * 1000}}
        template = Liquid::Template.parse('{% assign x = value %}{{ x.b.c.size }} {{ x.a | size }}')
        print template.render!({"value" => value}), " ", template.resource_limits.assign_score
    """)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "1000 50 1"       # same output; the value counts 1 instead of being walked
    assert proc.stderr == ""


def test_another_major_version_stops_the_build(jekyll):
    proc = ruby(jekyll, """
        require "liquid"
        load ARGV[0]
        ScorersTable.patch_liquid_assign("5.0.0", Liquid::Assign)
    """)
    assert proc.returncode != 0
    assert "_plugins/liquid_assign_score.rb: written for Liquid 4, but this build uses Liquid 5.0.0" in proc.stderr
    assert "allow 5.x in this file's version check" in proc.stderr


def test_liquid_4_without_the_method_stops_the_build(jekyll):
    proc = ruby(jekyll, """
        require "liquid"
        load ARGV[0]
        ScorersTable.patch_liquid_assign("4.9.9", Class.new)
    """)
    assert proc.returncode != 0
    assert "_plugins/liquid_assign_score.rb: Liquid 4.9.9 has no private Assign#assign_score_of" in proc.stderr
    assert "update the plugin or delete it" in proc.stderr


def test_jekyll_loads_the_plugin(jekyll, tmp_path):
    """A plain `jekyll build` (not safe mode) of a site with the plugin has `assign` patched."""
    plugins = tmp_path / "src" / "_plugins"
    plugins.mkdir(parents=True)
    (plugins / PLUGIN.name).write_text(PLUGIN.read_text(encoding="utf-8"), encoding="utf-8")
    (plugins / "zz_probe.rb").write_text(
        'Jekyll::Hooks.register(:site, :post_write) do\n'
        '  puts "patched=#{Liquid::Assign.include?(ScorersTable::CheapAssignScore)}"\n'
        'end\n', encoding="utf-8")
    proc = subprocess.run([*jekyll, "build", "--source", str(tmp_path / "src"), "--destination",
                           str(tmp_path / "out")], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "patched=true" in proc.stdout


def test_jekyll_build_stops_on_another_liquid(jekyll, tmp_path):
    """The guard stops a real `jekyll build` (non-zero exit, the file named), not only a direct call."""
    plugins = tmp_path / "src" / "_plugins"
    plugins.mkdir(parents=True)
    (plugins / "aa_fake_liquid.rb").write_text(            # loaded first: pretend the Gemfile moved to Liquid 5
        'Liquid.send(:remove_const, :VERSION)\nLiquid::VERSION = "5.0.0"\n', encoding="utf-8")
    (plugins / PLUGIN.name).write_text(PLUGIN.read_text(encoding="utf-8"), encoding="utf-8")
    proc = subprocess.run([*jekyll, "build", "--source", str(tmp_path / "src"), "--destination",
                           str(tmp_path / "out")], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode != 0
    assert "_plugins/liquid_assign_score.rb: written for Liquid 4, but this build uses Liquid 5.0.0" in (
        proc.stdout + proc.stderr)
    assert not (tmp_path / "out" / "index.html").exists()
