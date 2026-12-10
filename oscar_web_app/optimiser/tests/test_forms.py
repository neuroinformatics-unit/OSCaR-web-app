from datetime import date

import pytest
from oscar_colony.colony_management.pyrat.standardise import WildtypeSymbol
from pytest_django.asserts import assertFormError
from pytest_django.asserts import assertFormSetError

from oscar_web_app.optimiser.forms import GenotypeForm
from oscar_web_app.optimiser.forms import GenotypeFormSet
from oscar_web_app.optimiser.forms import LineForm
from oscar_web_app.optimiser.forms import LineStatisticsForm
from oscar_web_app.optimiser.forms import OptimisationSettingsForm
from tests.helpers import create_formset_data


@pytest.fixture
def mocked_today(mocker):
    """Mock the value of django.utils.timezone.localdate"""

    mocked_today = date(2001, 5, 22)
    mocker.patch(
        "django.utils.timezone.localdate",
        return_value=mocked_today,
    )
    return mocked_today


def test_line_form():
    """Test line form correctly populates choices from the colony software."""

    line_form = LineForm()
    choices = dict(line_form.fields["line"].choices)  # type: ignore[attr-defined]

    assert choices == {
        "": "--------",
        1: "Line-A",
        2: "Line-AB",
        3: "Line-ABC",
        4: "Line-with-plus-minus",
        5: "Line-no-animals",
    }


@pytest.mark.parametrize(
    "form_data",
    [
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "",
                "end_date": "",
                "wt_plus_or_minus": "",
            },
            id="No date limits",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "2000-08-20",
                "end_date": "",
                "wt_plus_or_minus": "PLUS",
            },
            id="Only start date limit",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "",
                "end_date": "2000-08-20",
                "wt_plus_or_minus": "MINUS",
            },
            id="Only end date limit",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "1999-09-10",
                "end_date": "2000-08-20",
                "wt_plus_or_minus": "",
            },
            id="Start and end date limit",
        ),
    ],
)
def test_valid_line_stats_forms(mocked_today, form_data):
    """
    Test different form_data combinations pass validation, and populate
    choices / date limits correctly.
    """

    line_stats_form = LineStatisticsForm(form_data)
    line_choices = dict(line_stats_form.fields["line"].choices)  # type: ignore[attr-defined]

    assert line_stats_form.is_valid()
    assert line_choices == {
        "": "--------",
        "Line-A": "Line-A",
        "Line-AB": "Line-AB",
        "Line-ABC": "Line-ABC",
        "Line-with-plus-minus": "Line-with-plus-minus",
        "Line-no-animals": "Line-no-animals",
    }
    assert sorted(line_stats_form.fields.keys()) == [
        "end_date",
        "line",
        "start_date",
        "wt_plus_or_minus",
    ]

    # Check max date is set to expected date
    for field in ["start_date", "end_date"]:
        assert line_stats_form.fields[field].widget.attrs["max"] == mocked_today


def test_invalid_line_stats_form():
    """Check a form with end_date before start_date fails validation."""

    form_data = {
        "line": "Line-A",
        "start_date": "2022-08-30",
        "end_date": "2000-10-20",
        "wt_plus_or_minus": "",
    }

    form = LineStatisticsForm(form_data)
    assertFormError(
        form, field=None, errors=["End date cannot be before the start date."]
    )


@pytest.mark.parametrize(
    ("form_data", "expected_wt_value"),
    [
        pytest.param(
            {"wt_plus_or_minus": "", "target_age_days": 1, "target_date": ""},
            None,
            id="Filter",
        ),
        pytest.param(
            {
                "wt_plus_or_minus": "PLUS",
                "target_age_days": 6,
                "target_date": "2019-12-10",
            },
            WildtypeSymbol.PLUS,
            id="+/+",
        ),
        pytest.param(
            {
                "wt_plus_or_minus": "MINUS",
                "target_age_days": 2,
                "target_date": "2021-12-08",
            },
            WildtypeSymbol.MINUS,
            id="-/-",
        ),
    ],
)
def test_optimisation_settings_form(mocked_today, form_data, expected_wt_value):
    """
    Test different form_data combinations pass validation, and populate
    choices / date limits correctly.
    """

    settings_form = OptimisationSettingsForm(form_data)
    wt_choices = dict(settings_form.fields["wt_plus_or_minus"].choices)  # type: ignore[attr-defined]

    assert sorted(settings_form.fields.keys()) == [
        "target_age_days",
        "target_date",
        "wt_plus_or_minus",
    ]
    assert settings_form.fields["target_date"].widget.attrs["min"] == mocked_today
    assert wt_choices == {"": "filter all", "PLUS": "+/+ is WT", "MINUS": "-/- is WT"}
    assert settings_form.is_valid()
    assert settings_form.cleaned_data["wt_plus_or_minus"] == expected_wt_value


@pytest.mark.parametrize(
    ("formset_params", "mutation_names"),
    [
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 10,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A"],
            id="1 mutation (any sex)",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 10,
                    "count_females": 20,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 10,
                    "count_females": 20,
                },
            ],
            ["Mut-A"],
            id="1 mutation (specific sex)",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 0,
                    "count_females": 20,
                },
            ],
            ["Mut-A"],
            id="1 mutation (specific sex) - males zero",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 20,
                    "count_females": 0,
                },
            ],
            ["Mut-A"],
            id="1 mutation (specific sex) - females zero",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 1,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A"],
            id="1 mutation (mixed sex)",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 20,
                    "count_males": 1,
                    "count_females": 1,
                    "DELETE": "on",
                },
            ],
            ["Mut-A"],
            id="1 mutation - duplicate genotypes marked for deletion",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 10,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A", "Mut-B"],
            id="2 mutations",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 10,
                    "count_males": 1,
                    "count_females": 1,
                    "DELETE": "on",
                },
            ],
            ["Mut-A", "Mut-B"],
            id="2 mutations - duplicate genotypes marked for deletion",
        ),
    ],
)
def test_valid_genotype_formsets(formset_params, mutation_names):

    formset_data = create_formset_data(formset_params)
    formset = GenotypeFormSet(
        formset_data,
        form_kwargs={"mutation_names": mutation_names},
    )
    assert formset.is_valid()

    for form in formset:
        assert sorted(form.fields.keys()) == sorted(
            [
                "DELETE",
                "count_type",
                "count_any_sex",
                "count_females",
                "count_males",
                *mutation_names,
            ]
        )
        assert form.mutation_names == mutation_names


@pytest.mark.parametrize(
    ("formset_params", "mutation_names", "expected_msg"),
    [
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 1,
                    "count_males": 1,
                    "count_females": 1,
                    "DELETE": "on",
                },
            ],
            ["Mut-A"],
            "Please submit at least 1 form.",
            id="All forms marked deleted",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 20,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A"],
            "All genotypes must be unique",
            id="1 mutation (any sex) - duplicate genotypes",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 20,
                    "count_females": 30,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 20,
                    "count_females": 30,
                },
            ],
            ["Mut-A"],
            "All genotypes must be unique",
            id="1 mutation (specific sex) - duplicate genotypes",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 1,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A"],
            "All genotypes must be unique",
            id="1 mutation (mixed sex) - duplicate genotypes",
        ),
        pytest.param(
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 10,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            ["Mut-A", "Mut-B"],
            "All genotypes must be unique",
            id="2 mutations (any sex) - duplicate genotypes",
        ),
    ],
)
def test_invalid_genotype_formsets(formset_params, mutation_names, expected_msg):
    """Check formset.non_form_errors are populated correctly."""

    formset_data = create_formset_data(formset_params)
    formset = GenotypeFormSet(
        formset_data,
        form_kwargs={"mutation_names": mutation_names},
    )

    assertFormSetError(formset, form_index=None, field=None, errors=[expected_msg])


def test_invalid_genotype_forms():
    """Check errors on individual forms are populated correctly."""

    form_data = {
        "Mut-A": "WT",
        "count_type": "specific_sex",
        "count_any_sex": 1,
        "count_males": 0,
        "count_females": 0,
    }

    form = GenotypeForm(form_data, mutation_names=["Mut-A"])
    assertFormError(
        form, field=None, errors=["Must request at least one animal per row"]
    )
