from app.desktop.key_hold import held_long_enough, MIN_HOLD_MS

def test_quick_tap_is_ignored():
    assert held_long_enough(100.0, 100.05) is False   # 50ms tap

def test_real_hold_counts():
    assert held_long_enough(100.0, 100.3) is True      # 300ms hold

def test_right_at_the_threshold():
    assert held_long_enough(100.0, 100.0 + MIN_HOLD_MS / 1000.0) is True
