from ..positions import positions


def test_positions_count_from_one_in_listing_order():
    assert positions(["scott", "hayden", "wynn"]) == {
        "scott": 1,
        "hayden": 2,
        "wynn": 3,
    }


def test_a_person_listed_several_times_counts_once_at_their_first_listing():
    listing = ["sellers", "sellers", "sellers", "scott", "hayden"]

    assert positions(listing) == {"sellers": 1, "scott": 2, "hayden": 3}


def test_an_empty_listing_has_no_positions():
    assert positions([]) == {}
