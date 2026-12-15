"""The weight of filament: the one constant and the conversions of the spools context."""

from app.spools.domain.filament import MM_TO_GRAMS, describe_print_spool, grams_of_job, grams_of_length


def test_a_metre_of_filament_weighs_about_three_grams():
    assert grams_of_length(1000) == 2.98


def test_the_weight_is_rounded_to_two_decimals():
    assert grams_of_length(1234.5) == round(1234.5 * MM_TO_GRAMS, 2)


def test_a_job_weighs_what_the_printer_says_it_fed():
    assert grams_of_job({"filament_used": 1000}) == 2.98


def test_a_job_without_a_filament_length_weighs_nothing():
    assert grams_of_job({}) == 0
    assert grams_of_job({"filament_used": None}) == 0


def test_a_spool_next_to_a_print_shows_its_look_and_not_its_price():
    row = {"spool_id": 3, "brand": "eSUN", "material": "PLA", "color": "Black", "color_hex": "#000", "cost_per_gram": 1}
    assert describe_print_spool(row) == {
        "id": 3,
        "brand": "eSUN",
        "material": "PLA",
        "color": "Black",
        "color_hex": "#000",
    }
