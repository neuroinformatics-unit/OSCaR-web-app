import datetime as dt
import re

import pandas as pd
import pytest
from oscar_colony.colony_management.pyrat.standardise import WildtypeSymbol
from oscar_colony.historical_stats import Genotype
from oscar_colony.historical_stats import LineStatistics

from oscar_web_app.optimiser.colony_management import ColonyDev
from oscar_web_app.optimiser.colony_management import ColonyPyRAT
from oscar_web_app.optimiser.colony_management import ProcessingError
from oscar_web_app.optimiser.colony_management import get_colony
from oscar_web_app.optimiser.forms import GenotypeFormSet
from oscar_web_app.optimiser.forms import OptimisationSettingsForm
from tests.helpers import assert_dataclass_equal
from tests.helpers import create_formset_data
from tests.pooch_test_data import pooch_data_path


@pytest.mark.parametrize(
    ("colony_software", "expected_colony"), [("DEV", ColonyDev), ("PYRAT", ColonyPyRAT)]
)
def test_get_valid_colony(colony_software, expected_colony, settings):
    settings.COLONY_SOFTWARE = colony_software
    colony = get_colony()

    assert isinstance(colony, expected_colony)


def test_get_invalid_colony(settings):
    """Test invalid colony names raise NotImplementedError."""

    settings.COLONY_SOFTWARE = "FAKE-COLONY"

    error_msg = re.escape("COLONY_SOFTWARE should be set to one of ['DEV', 'PYRAT']")
    with pytest.raises(NotImplementedError, match=error_msg):
        get_colony()


def test_optimise_invalid_scheme():
    """
    Test failed optimisations raise a ProcessingError with an
    appropriate message.
    """

    line_name = "Line-A"
    mutation_names = ["Mut-A"]

    # line statistics with default, empty values
    line_stats = LineStatistics(line_name=line_name, mutations=mutation_names)

    # formset asking for 5 WT of any sex
    formset_data = create_formset_data(
        [
            {
                "Mut-A": "WT",
                "count_type": "any_sex",
                "count_any_sex": 5,
                "count_males": 1,
                "count_females": 1,
            }
        ]
    )
    formset = GenotypeFormSet(
        formset_data,
        form_kwargs={"mutation_names": mutation_names},
    )
    formset.is_valid()

    error_msg = "Optimisation failed for this line / genotypes combination"
    with pytest.raises(ProcessingError, match=error_msg):
        get_colony().optimise_schemes(line_stats, formset)


@pytest.mark.parametrize(
    ("settings_form_data", "expected_start_date", "expected_end_date"),
    [
        pytest.param(
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "",
            },
            dt.date(2001, 5, 22),
            dt.date(2001, 6, 23),
            id="No target date",
        ),
        pytest.param(
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": dt.date(2001, 5, 23),
            },
            dt.date(2001, 5, 22),
            dt.date(2001, 6, 23),
            id="Unachievable target date",
        ),
        pytest.param(
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": dt.date(2001, 9, 30),
            },
            dt.date(2001, 8, 29),
            dt.date(2001, 9, 30),
            id="Achievable target date",
        ),
    ],
)
@pytest.mark.time_machine(dt.date(2001, 5, 22))
def test_calculate_timeline(settings_form_data, expected_start_date, expected_end_date):

    settings_form = OptimisationSettingsForm(settings_form_data)
    assert settings_form.is_valid()

    start_date, end_date = get_colony().calculate_timeline(settings_form)

    assert start_date == expected_start_date
    assert end_date == expected_end_date


@pytest.mark.usefixtures("colony_software_pyrat")
def test_pyrat_colony_lines(mocker):
    """
    Check this wrapper calls get_pyrat_lines once, and returns the value
    un-changed.

    We mock to avoid having to fetch data from a real PyRAT server.
    """
    mocked_lines = [pd.DataFrame({"name": ["Line-P1", "Line-P2"], "id": [5, 6]})]
    mocked_func = mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_lines",
        return_value=mocked_lines,
    )

    lines = list(get_colony().get_lines())

    assert mocked_func.call_count == 1
    assert len(lines) == 1
    pd.testing.assert_frame_equal(lines[0], mocked_lines[0])


@pytest.mark.usefixtures("colony_software_pyrat")
def test_pyrat_colony_name(mocker):
    """
    Check this wrapper calls get_pyrat_line_name once, and returns the
    value un-changed.

    We mock to avoid having to fetch data from a real PyRAT server.
    """

    line_id = 5
    mocked_name = "Line-P1"
    mocked_func = mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_line_name",
        return_value=mocked_name,
    )

    line_name = get_colony().get_line_name(line_id=line_id)

    # Check it called the PyRAT function once, with the right line id,
    # and returned the value unchanged
    assert mocked_func.call_count == 1
    assert mocked_func.call_args == ((line_id,),)
    assert line_name == mocked_name


@pytest.mark.usefixtures("colony_software_pyrat")
def test_pyrat_colony_mutations(mocker):
    """
    Check this wrapper calls get_pyrat_line_mutations once, and returns the
    value un-changed.

    We mock to avoid having to fetch data from a real PyRAT server.
    """

    line_id = 5
    mocked_mutations = ["Mut-X", "Mut-Y"]
    mocked_func = mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_line_mutations",
        return_value=mocked_mutations,
    )

    line_mutations = get_colony().get_line_mutations(line_id=line_id)

    # Check it called the PyRAT function once, with the right line id,
    # and returned the value unchanged
    assert mocked_func.call_count == 1
    assert mocked_func.call_args == ((line_id,),)
    assert line_mutations == mocked_mutations


@pytest.mark.parametrize(
    ("start_date", "end_date", "expected_msg"),
    [
        pytest.param(
            None,
            None,
            "No animals found for chosen line",
            id="No date limits",
        ),
        pytest.param(
            dt.date(2022, 8, 15),
            None,
            "No animals found for chosen line after 2022-08-15",
            id="Only start date limit",
        ),
        pytest.param(
            None,
            dt.date(2022, 9, 12),
            "No animals found for chosen line before 2022-09-12",
            id="Only end date limit",
        ),
        pytest.param(
            dt.date(2000, 8, 5),
            dt.date(2022, 9, 12),
            "No animals found for chosen line between 2000-08-05 and 2022-09-12",
            id="Start and end date limit",
        ),
    ],
)
@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats_no_animals(mocker, start_date, end_date, expected_msg):
    """Test a line with no animals triggers a ProcessingError."""

    mocked_func = mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[pd.DataFrame()],
    )

    with pytest.raises(ProcessingError, match=expected_msg):
        get_colony().get_line_stats(
            "TEST-LINE", start_date=start_date, end_date=end_date
        )

    # Check it called get_pyrat_data once with the right arguments
    mocked_func.assert_called_once_with(
        species_name="Mouse",
        line_name="TEST-LINE",
        birth_date_from=start_date,
        birth_date_to=end_date,
    )


@pytest.mark.parametrize(
    ("wt_plus_or_minus", "expected_n", "expected_n_wt_hom", "expected_n_hom_wt"),
    [
        pytest.param(
            None,
            10,
            0,
            0,
            id="Filter all +/+ and -/-",
        ),
        pytest.param(
            WildtypeSymbol.PLUS,
            14,
            2,
            0,
            id="+/+ is wt",
        ),
        pytest.param(
            WildtypeSymbol.MINUS,
            14,
            0,
            2,
            id="-/- is wt",
        ),
    ],
)
@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats_wt_plus_minus(
    mocker, wt_plus_or_minus, expected_n, expected_n_wt_hom, expected_n_hom_wt
):
    """Check the wt_plus_or_minus option is being submitted correctly."""

    # This test data has 4 rows containing +/+ or -/- (either in offspring or parents).
    # Two of the offspring are assigned as: +/+, -/-
    animal_data = pd.read_csv(pooch_data_path("pyrat-data-forbidden-genotypes.csv"))
    mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[animal_data],
    )

    line_stats = get_colony().get_line_stats(
        "Line-AB", wt_plus_or_minus=wt_plus_or_minus
    )
    wt_hom = (Genotype.WT, Genotype.HOM)
    hom_wt = (Genotype.HOM, Genotype.WT)

    assert line_stats.total_n_offspring == expected_n
    for genotype, n in zip(
        [wt_hom, hom_wt], [expected_n_wt_hom, expected_n_hom_wt], strict=True
    ):
        if n == 0:
            assert genotype not in line_stats.total_n_offspring_per_genotype
        else:
            assert line_stats.total_n_offspring_per_genotype[genotype] == n


@pytest.mark.parametrize(
    ("pyrat_csv_name", "line_name", "expected_stats"),
    [
        pytest.param(
            "pyrat-data-1-mutation.csv",
            "Line-A",
            "expected_stats_1_mutation",
            id="1 mutation",
        ),
        pytest.param(
            "pyrat-data-2-mutations.csv",
            "Line-AB",
            "expected_stats_2_mutations",
            id="2 mutations",
        ),
        pytest.param(
            "pyrat-data-3-mutations.csv",
            "Line-ABC",
            "expected_stats_3_mutations",
            id="3 mutations",
        ),
    ],
)
@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats(pyrat_csv_name, line_name, expected_stats, request, mocker):
    """
    Test the correct line stats are returned when using mocked animal data with
    one, two or three mutations.
    """

    animal_data = pd.read_csv(pooch_data_path(pyrat_csv_name))
    mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[animal_data],
    )

    # Run pyrat get_line_stats, taking the mocked animal data above through
    # the whole processing pipeline to calculate historical stats
    line_stats = get_colony().get_line_stats(line_name)

    assert_dataclass_equal(line_stats, request.getfixturevalue(expected_stats))


@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats_all_filtered(mocker):
    """Test that ProcessingError is raised when no rows remain after standardisation"""

    animal_data = pd.read_csv(pooch_data_path("pyrat-data-all-forbidden.csv"))
    mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[animal_data],
    )

    error_msg = "No animals remain for chosen line after standardisation"
    with pytest.raises(ProcessingError, match=error_msg):
        get_colony().get_line_stats("Line-AB")
