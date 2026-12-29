from .. import cinema


def test_cinema_publishes_well_known_kinds():
    assert {cinema.FILM, cinema.SHORT, cinema.TV_SERIES, cinema.TV_EPISODE} == {
        "film",
        "short",
        "tv series",
        "tv episode",
    }


def test_cinema_publishes_well_known_jobs():
    assert {
        cinema.ACTING,
        cinema.DIRECTING,
        cinema.WRITING,
        cinema.PRODUCING,
    } == {"acting", "directing", "writing", "producing"}
