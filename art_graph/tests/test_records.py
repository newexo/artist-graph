import pytest
from pydantic import ValidationError

from ..records import Credit, Job, Person, Work, merge_jobs


def test_a_person_has_a_source_id_a_name_and_an_optional_image():
    person = Person(id="12446", name="Peter Sellers")

    assert person.id == "12446"
    assert person.name == "Peter Sellers"
    assert person.image is None


def test_an_id_must_be_a_string():
    with pytest.raises(ValidationError):
        Person(id=12446, name="Peter Sellers")


def test_a_work_has_a_kind_and_optional_year_image_rating_and_votes():
    work = Work(id="935", title="Dr. Strangelove", kind="film", year=1964)

    assert work.kind == "film"
    assert work.year == 1964
    assert (work.image, work.rating, work.votes) == (None, None, None)


def test_a_job_has_a_name_and_optionally_a_position_and_characters():
    job = Job(name="directing")

    assert job.position is None
    assert job.characters == ()


def test_records_are_immutable():
    person = Person(id="1", name="A")

    with pytest.raises(ValidationError):
        person.name = "B"


def test_a_credit_joins_a_person_and_a_work_with_its_jobs():
    sellers = Person(id="12446", name="Peter Sellers")
    strangelove = Work(id="935", title="Dr. Strangelove", kind="film")
    acting = Job(name="acting", position=1, characters=("Dr. Strangelove",))

    credit = Credit[Work](person=sellers, work=strangelove, jobs=(acting,))

    assert credit.person == sellers
    assert credit.work == strangelove
    assert credit.jobs == (acting,)


def test_a_credit_is_generic_in_the_work_type():
    class Paper(Work):
        venue: str

    paper = Paper(id="p1", title="A Paper", kind="paper", venue="A Journal")
    author = Person(id="a1", name="An Author")

    credit = Credit[Paper](
        person=author, work=paper, jobs=(Job(name="writing", position=1),)
    )

    assert credit.work.venue == "A Journal"


def test_a_character_on_any_job_is_recorded_not_refused():
    job = Job(name="plumbing", characters=("Mario", "Luigi"))

    assert job.characters == ("Mario", "Luigi")


def test_merging_several_listings_of_one_job_keeps_one_job_with_every_character():
    jobs = merge_jobs(
        [
            Job(name="acting", position=1, characters=("Mandrake",)),
            Job(name="acting", position=2, characters=("Muffley",)),
            Job(name="acting", position=3, characters=("Strangelove",)),
        ]
    )

    assert jobs == (
        Job(
            name="acting",
            position=1,
            characters=("Mandrake", "Muffley", "Strangelove"),
        ),
    )


def test_merging_keeps_different_jobs_in_their_first_order():
    jobs = merge_jobs(
        [
            Job(name="directing", position=1),
            Job(name="writing", position=1),
            Job(name="producing", position=1),
        ]
    )

    assert [job.name for job in jobs] == ["directing", "writing", "producing"]


def test_merging_keeps_the_lowest_position_and_ignores_missing_ones():
    jobs = merge_jobs([Job(name="writing"), Job(name="writing", position=2)])

    assert jobs == (Job(name="writing", position=2),)


def test_merging_does_not_repeat_a_character():
    jobs = merge_jobs(
        [
            Job(name="acting", characters=("Mandrake",)),
            Job(name="acting", characters=("Mandrake",)),
        ]
    )

    assert jobs[0].characters == ("Mandrake",)
