import re
from datetime import date

import pandas as pd
import pytest
from django.http import Http404
from oscar_colony.historical_stats import LineStatistics

from oscar_web_app.optimiser.colony_management import ColonyDev
from oscar_web_app.optimiser.colony_management import ColonyPyRAT
from oscar_web_app.optimiser.colony_management import ProcessingError
from oscar_web_app.optimiser.colony_management import get_colony
from oscar_web_app.optimiser.forms import GenotypeFormSet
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
    Test failed optimisations raise a 404 exception with an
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

    line_name = get_colony().get_line_mutations(line_id=line_id)

    # Check it called the PyRAT function once, with the right line id,
    # and returned the value unchanged
    assert mocked_func.call_count == 1
    assert mocked_func.call_args == ((line_id,),)
    assert line_name == mocked_mutations


@pytest.mark.parametrize(
    ("start_date", "end_date", "expected_msg"),
    [
        pytest.param(
            "",
            "",
            "No animals found for chosen line",
            id="No date limits",
        ),
        pytest.param(
            date(2022, 8, 15),
            "",
            "No animals found for chosen line after 2022-08-15",
            id="Only start date limit",
        ),
        pytest.param(
            "",
            date(2022, 9, 12),
            "No animals found for chosen line before 2022-09-12",
            id="Only end date limit",
        ),
        pytest.param(
            date(2000, 8, 5),
            date(2022, 9, 12),
            "No animals found for chosen line between 2000-08-05 and 2022-09-12",
            id="Start and end date limit",
        ),
    ],
)
@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats_no_animals(mocker, start_date, end_date, expected_msg):
    """Test a line with no animals triggers a ProcessingError."""

    mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[pd.DataFrame()],
    )

    with pytest.raises(ProcessingError, match=expected_msg):
        get_colony().get_line_stats(
            "TEST-LINE", start_date=start_date, end_date=end_date
        )


@pytest.mark.parametrize(
    ("pyrat_csv_name", "line_name"),
    [
        pytest.param(
            "pyrat-data-1-mutation.csv",
            "Line-A",
            id="1 mutation",
        ),
        pytest.param(
            "pyrat-data-2-mutations.csv",
            "Line-AB",
            id="2 mutations",
        ),
        pytest.param(
            "pyrat-data-3-mutations.csv",
            "Line-ABC",
            id="3 mutations",
        ),
    ],
)
@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats(pyrat_csv_name, line_name, mocker):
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

    # Expected stats are the same as used in the dev data
    expected_stats = ColonyDev().get_line_stats(line_name)

    assert_dataclass_equal(line_stats, expected_stats)


@pytest.mark.usefixtures("colony_software_pyrat")
def test_line_stats_all_filtered(mocker):
    """Test that 404 is raised when no rows remain after standardisation"""

    animal_data = pd.read_csv(pooch_data_path("pyrat-data-all-forbidden.csv"))
    mocker.patch(
        "oscar_web_app.optimiser.colony_management.get_pyrat_data",
        return_value=[animal_data],
    )

    error_msg = "No animals remain for chosen line after standardisation"
    with pytest.raises(Http404, match=error_msg):
        get_colony().get_line_stats("Line-AB")
