from app.tools.spotify import _pick_track

def tr(name, artist, pop, album="x"):
    return {"name": name, "artists": [{"name": artist}], "popularity": pop, "album": {"name": album}}

def test_prefers_real_recording_over_karaoke():
    items = [tr("Starboy (made popular by The Weeknd) [karaoke]", "Party Tyme", 60), tr("Starboy", "The Weeknd", 90)]
    assert _pick_track(items, "Starboy by The Weeknd")["artists"][0]["name"] == "The Weeknd"

def test_bare_title_does_not_pick_artist_with_same_name():
    items = [tr("Fake Love", "StarBoy", 70), tr("Starboy", "The Weeknd", 90)]
    assert _pick_track(items, "Starboy")["name"] == "Starboy"
