from backend.models.inference import model_card
from backend.replay import OUTLETS, ReplayFeed


def test_replay_uses_only_heldout_days():
    split = model_card()["split"]["split_day"]
    feed = ReplayFeed()
    for outlet_id in OUTLETS:
        assert feed.series[outlet_id], outlet_id
        assert all(r["source_day"] >= split for r in feed.series[outlet_id])


def test_injection_is_marked_and_has_no_lab_truth():
    feed = ReplayFeed()
    feed.schedule_injection("OUTLET_A", readings=1)
    readings = dict(feed.next())
    assert readings["OUTLET_A"]["injected"] is True
    assert readings["OUTLET_A"]["lab_cod_mgL"] is None
    assert readings["OUTLET_B"]["injected"] is False
