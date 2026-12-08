import json
from pathlib import Path

import pytest
from builders import make_problem

from smartcampus.config.model import (
    TRIGGER_NAMES,
    CampusConfig,
    ConfigError,
    apply_config,
    config_hash,
    load_config,
    preset,
)
from smartcampus.coordinator.approval import Trigger
from smartcampus.domain.problem import NoticeBand, ObjectiveOptions

V1_HASH = "179b0b113e745acb0385e7c2688b8725a73ba47034cf340250ce5b6dc7b8a041"


def test_the_v1_preset_is_the_default_configuration_with_every_option_off() -> None:
    v1 = preset("v1.0")
    assert v1 == CampusConfig(name="v1.0")
    assert not v1.objective.active
    assert load_config(None) == v1 == load_config("v1.0")


def test_the_v1_preset_hash_never_changes() -> None:
    """Plans made under v1.0 carry this hash; a change here breaks replaying them."""
    assert config_hash(preset("v1.0")) == V1_HASH


def test_trigger_names_match_the_approval_triggers() -> None:
    # exam_change has its own switch (ApprovalPolicy.exam_changes, ADR 0019)
    names = tuple(t.value for t in Trigger if t is not Trigger.EXAM_CHANGE)
    assert names == TRIGGER_NAMES


def test_toml_and_json_with_the_same_settings_hash_the_same(tmp_path: Path) -> None:
    toml = tmp_path / "campus.toml"
    toml.write_text(
        'name = "north"\n[objective]\nsame_room_per_person = 2\n'
        '[approval]\nenabled = ["safety_hold", "cancellation"]\n',
        encoding="utf-8",
    )
    as_json = tmp_path / "campus.json"
    as_json.write_text(
        json.dumps(
            {
                "name": "north",
                "objective": {"same_room_per_person": 2},
                "approval": {"enabled": ["cancellation", "safety_hold"]},
            }
        ),
        encoding="utf-8",
    )
    a, b = load_config(toml), load_config(as_json)
    assert a == b and config_hash(a) == config_hash(b) != V1_HASH
    assert a.objective.active


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("typo.toml", 'name = "x"\n[objective]\nsame_room = 1\n', "objective.same_room"),
        ("trigger.toml", 'name = "x"\n[approval]\nenabled = ["typo"]\n', "approval.enabled"),
        ("negative.toml", 'name = "x"\n[approval]\nmax_people_moved = -1\n', "max_people"),
        ("noname.toml", "schema_version = 1\n", "name"),
        ("version.toml", 'schema_version = 2\nname = "x"\n', "schema_version"),
        ("role.toml", 'name = "x"\n[notifications.routes]\n', "routes"),
        ("broken.toml", "name = ", "cannot parse"),
        ("broken.json", "{", "cannot parse"),
        ("config.yaml", "name: x", ".toml or .json"),
    ],
)
def test_a_bad_file_is_refused_naming_the_field(
    tmp_path: Path, name: str, text: str, message: str
) -> None:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match=message.replace(".", r"\.")):
        load_config(path)


def test_routes_must_cover_every_kind_and_roles_must_be_names(tmp_path: Path) -> None:
    path = tmp_path / "routes.json"
    routes = {"disruption": {"roles": ["officer"], "severity": "warning"}}
    path.write_text(json.dumps({"name": "x", "notifications": {"routes": routes}}))
    with pytest.raises(ConfigError, match="no route for"):
        load_config(path)
    bad_role = {
        "name": "x",
        "notifications": {
            "routes": {
                **preset("v1.0").notifications.model_dump()["routes"],
                "disruption": {"roles": ["rm -rf"], "severity": "warning"},
            }
        },
    }
    path.write_text(json.dumps(bad_role))
    with pytest.raises(ConfigError, match="roles"):
        load_config(path)


def test_missing_unknown_and_oversized_sources_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "missing.toml")
    with pytest.raises(ConfigError, match="unknown preset"):
        preset("v9")
    big = tmp_path / "big.toml"
    big.write_text("#" * 300_000)
    with pytest.raises(ConfigError, match="over the"):
        load_config(big)


def test_applying_the_v1_preset_leaves_the_problem_untouched() -> None:
    problem = make_problem()
    assert apply_config(problem, preset("v1.0")) is problem


def test_applying_options_sets_them_and_all_zero_options_count_as_off() -> None:
    problem = make_problem()
    on = CampusConfig(name="x", objective=ObjectiveOptions(same_room_per_person=1))
    assert apply_config(problem, on).objective == on.objective
    zero = CampusConfig(
        name="x",
        objective=ObjectiveOptions(notice_bands=(NoticeBand(within_min=60, per_person=0),)),
    )
    assert apply_config(problem, zero).objective is None
