import mongomock
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import get_settings
from backend.app.core.database import ensure_indexes, set_database
from backend.main import app
from scripts.evaluate_agent import (
    EvaluationRunner,
    build_additional_scenarios,
    build_dataset_scenarios,
    load_supplied_intents,
)
from scripts.import_dataset import load_json, load_restaurants, upsert_records, validate_dishes


@pytest.fixture
def evaluation_runtime():
    mongo_client = mongomock.MongoClient()
    database = mongo_client["twiggy_genie_m7_tests"]
    ensure_indexes(database)
    restaurants = load_restaurants()
    dishes = validate_dishes(load_json("dishes.json"))
    intents = load_supplied_intents()
    upsert_records(database, "restaurants", restaurants)
    upsert_records(database, "dishes", dishes)
    upsert_records(database, "intents", intents)
    set_database(database)
    get_settings.cache_clear()
    with TestClient(app) as client:
        yield EvaluationRunner(client, database, restaurants)
    set_database(None)
    mongo_client.close()


def test_evaluation_catalog_uses_all_intents_and_at_least_25_scenarios() -> None:
    intents = load_supplied_intents()
    restaurants = load_restaurants()
    dataset_scenarios = build_dataset_scenarios(intents)
    additional_scenarios = build_additional_scenarios(restaurants)

    assert len(intents) == 40
    assert len(dataset_scenarios) + len(additional_scenarios) >= 25
    assert {scenario.scenario_id for scenario in dataset_scenarios} == {
        f"dataset-intent-{intent_id:02d}" for intent_id in range(1, 41)
    }
    categories = {scenario.category.lower() for scenario in additional_scenarios}
    assert any("hinglish" in category for category in categories)
    assert any("jain" in category for category in categories)
    assert any("eggetarian" in category for category in categories)
    assert any("prompt injection" in category for category in categories)
    assert any("tracking" in category for category in categories)


def test_evaluator_calls_real_agent_and_shared_mcp_gateway(evaluation_runtime) -> None:
    scenario = next(
        scenario
        for scenario in build_additional_scenarios(evaluation_runtime.restaurants)
        if scenario.scenario_id == "m7-restaurant-discovery"
    )

    result = evaluation_runtime.run_scenario(scenario)

    assert result["success"]
    assert result["agent_requests"] == 1
    assert result["mcp_tool_calls"] > 0
    assert any(
        trace["tool"] == "search_restaurants"
        for turn in result["turns"]
        for trace in turn["tool_calls"]
    )
