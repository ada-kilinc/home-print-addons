"""Add-on state in /data/state.json."""

from home_print_cups.state import QueueRecord, State, load_state, save_state


def test_state_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    state = State(
        queues={
            "usb:Z5": QueueRecord(
                queue="Samsung_SCX", driver="drv:///splix", chosen_by="auto"
            ),
            "uri:usb://x": QueueRecord(
                queue="X", driver="", chosen_by="auto", error="no_driver"
            ),
        },
        ignored={"usb:OLD"},
    )
    save_state(path, state)
    assert load_state(path) == state


def test_missing_state_is_empty(tmp_path):
    assert load_state(tmp_path / "state.json") == State(queues={}, ignored=set())


def test_corrupt_state_is_backed_up_and_empty(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{not json")
    assert load_state(path) == State(queues={}, ignored=set())
    assert (tmp_path / "state.json.bad").read_text() == "{not json"
    assert not path.exists()


def test_save_leaves_no_temp_file(tmp_path):
    save_state(tmp_path / "state.json", State(queues={}, ignored=set()))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["state.json"]
