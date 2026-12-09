"""`opengonio --help` reads as a short menu: commands in groups by what you want to do, one line each."""
import pytest

from opengonio import cli


def commands():
    sub = next(a for a in cli.build_parser()._actions if a.dest == "cmd")
    return sub.choices


def test_every_command_sits_in_exactly_one_group():
    grouped = [c for _, names in cli.GROUPS for c in names]
    assert sorted(grouped) == sorted(commands())
    assert len(grouped) == len(set(grouped))


def test_every_command_says_what_it_does():
    for name, parser in commands().items():
        assert parser.description and len(parser.description) > 8, name


def test_help_lists_the_groups_in_order_and_starts_with_what_to_try(capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--help"])
    out = capsys.readouterr().out
    at = [out.index(f"\n{title}:\n") for title, _ in cli.GROUPS]
    assert at == sorted(at) and cli.GROUPS[0][0] == "Start here"
    assert "opengonio --sim mirror sim-demo" in out            # the first thing to type, no hardware
    assert "{twin,controller" not in out                       # no wall of names in the usage line
    for name in commands():
        assert f"\n  {name} " in out or f"\n  {name}\n" in out, name


def test_help_of_one_command_repeats_its_line(capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["home", "--help"])
    assert "home switch" in capsys.readouterr().out
