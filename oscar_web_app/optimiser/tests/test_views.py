import datetime as dt
import math
from http import HTTPStatus

import pandas as pd
import pytest
from django.urls import reverse
from oscar_colony.breeding_scheme import Genotype
from oscar_colony.colony_management.pyrat.standardise import WildtypeSymbol
from oscar_colony.optimise.optimal_scheme_calculator import LineStatistics
from oscar_colony.optimise.optimal_scheme_calculator import calculate_optimal_scheme
from oscar_colony.optimise.surplus_summary import SexSplit
from pytest_django.asserts import assertRedirects
from pytest_django.asserts import assertTemplateUsed

from oscar_web_app.optimiser.colony_management import get_colony
from oscar_web_app.optimiser.forms import GenotypeFormSet
from oscar_web_app.optimiser.forms import LineForm
from oscar_web_app.optimiser.forms import LineStatisticsForm
from oscar_web_app.optimiser.forms import OptimisationSettingsForm
from tests.helpers import convert_html_to_df
from tests.helpers import create_formset_data


@pytest.fixture
def logged_in_client(client, django_user_model):
    user = django_user_model.objects.create_user(
        email="fake.email",
        password="fake-pass",  # noqa: S106
    )
    client.force_login(user)
    return client


@pytest.mark.parametrize(
    "path",
    [
        reverse("optimiser:select_line"),
        reverse("optimiser:select_genotypes", args=[1]),
        reverse("optimiser:line_stats"),
        reverse("optimiser:validation"),
        reverse("optimiser:rules"),
    ],
)
@pytest.mark.django_db
def test_access_page_not_logged_in(client, path):
    """
    Test that accessing a page when not logged in re-directs to the login page
    """

    response = client.get(path)
    assertRedirects(response, f"{reverse('account_login')}?next={path}")


def test_rules_page_lexicon(logged_in_client):
    """Test that the rules page includes the weaning lexicon terms."""

    response = logged_in_client.get(reverse("optimiser:rules"))

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(response=response, template_name="optimiser/rules.html")

    content = response.content.decode()
    assert "Litter size at weaning" in content
    assert "pre-weaning mortality" in content
    assert "Sex ratio / proportion male at weaning" in content


def test_select_line_get(logged_in_client):
    """Test the select line form is shown on GET"""

    response = logged_in_client.get(reverse("optimiser:select_line"))
    assert response.status_code == HTTPStatus.OK
    assert isinstance(response.context["form"], LineForm)
    assertTemplateUsed(
        response=response, template_name="optimiser/breeding_plan/breeding_plan.html"
    )


@pytest.mark.parametrize(
    ("line_id", "line_name"),
    [(1, "Line-A"), (2, "Line-AB"), (3, "Line-ABC")],
)
def test_select_line_post(logged_in_client, line_id, line_name):
    """Test POST with specific line ids, saves the correct line name"""

    assert line_id not in logged_in_client.session

    response = logged_in_client.post(
        reverse("optimiser:select_line"), {"line": line_id}
    )

    assert logged_in_client.session[str(line_id)] == line_name
    assertRedirects(response, reverse("optimiser:select_genotypes", args=[line_id]))


def test_select_line_post_empty_id(logged_in_client):
    """Selecting the empty line, ---, should render the placeholder template."""

    response = logged_in_client.post(reverse("optimiser:select_line"), {"line": ""})

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response,
        template_name="optimiser/breeding_plan/genotype_formset_placeholder.html",
    )
    assert "form" not in response.context


@pytest.mark.parametrize(
    ("line_id", "mutations"),
    [(1, ["Mut-A"]), (2, ["Mut-A", "Mut-B"]), (3, ["Mut-A", "Mut-B", "Mut-C"])],
)
def test_select_genotypes_get(logged_in_client, line_id, mutations):
    """Test select genotypes form is shown with correct mutations."""

    response = logged_in_client.get(
        reverse("optimiser:select_genotypes", args=[line_id])
    )

    assert response.status_code == HTTPStatus.OK
    assert isinstance(response.context["settings_form"], OptimisationSettingsForm)

    formset = response.context["formset"]
    assert isinstance(formset, GenotypeFormSet)
    assert len(formset) == 1
    assert sorted(formset[0].fields.keys()) == sorted(
        [
            "DELETE",
            *mutations,
            "count_type",
            "count_any_sex",
            "count_males",
            "count_females",
        ]
    )

    assertTemplateUsed(
        response=response, template_name="optimiser/breeding_plan/genotype_section.html"
    )


def test_select_line_with_no_mutations(logged_in_client, mocker):
    """Test that the absence of mutations triggers an error message."""

    mocker.patch(
        "oscar_web_app.optimiser.colony_management.ColonyDev.get_line_mutations",
        return_value=[],
    )

    response = logged_in_client.get(reverse("optimiser:select_genotypes", args=[1]))
    messages = [
        (message.level_tag, str(message)) for message in response.context["messages"]
    ]

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response, template_name="optimiser/breeding_plan/genotype_section.html"
    )
    assert "formset" not in response.context
    assert "settings_form" not in response.context
    assert messages == [("error", "No mutations found for chosen line")]


@pytest.mark.parametrize(
    (
        "line_id",
        "line_name",
        "formset_params",
        "settings_form_data",
        "required_n_per_genotype",
    ),
    [
        pytest.param(
            1,
            "Line-A",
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
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "",
            },
            {(Genotype.WT,): 5, (Genotype.HET,): 10},
            id="1 mutation (any sex)",
        ),
        pytest.param(
            1,
            "Line-A",
            [
                {
                    "Mut-A": "WT",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 20,
                    "count_females": 30,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 14,
                    "count_females": 32,
                },
            ],
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "2026-12-09",
            },
            {
                (Genotype.WT,): SexSplit(n_males=20, n_females=30),
                (Genotype.HET,): SexSplit(n_males=14, n_females=32),
            },
            id="1 mutation (specific sex)",
        ),
        pytest.param(
            1,
            "Line-A",
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 42,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HET",
                    "count_type": "specific_sex",
                    "count_any_sex": 1,
                    "count_males": 14,
                    "count_females": 32,
                },
            ],
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "",
            },
            {(Genotype.WT,): 42, (Genotype.HET,): SexSplit(n_males=14, n_females=32)},
            id="1 mutation (mixed sex)",
        ),
        pytest.param(
            2,
            "Line-AB",
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 15,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HOM",
                    "Mut-B": "HOM",
                    "count_type": "any_sex",
                    "count_any_sex": 35,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "",
            },
            {(Genotype.WT, Genotype.HET): 15, (Genotype.HOM, Genotype.HOM): 35},
            id="2 mutations (any sex)",
        ),
        pytest.param(
            3,
            "Line-ABC",
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "Mut-C": "HOM",
                    "count_type": "any_sex",
                    "count_any_sex": 23,
                    "count_males": 1,
                    "count_females": 1,
                },
                {
                    "Mut-A": "HOM",
                    "Mut-B": "WT",
                    "Mut-C": "HOM",
                    "count_type": "any_sex",
                    "count_any_sex": 56,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            {
                "wt_plus_or_minus": "",
                "target_age_days": 12,
                "target_date": "",
            },
            {
                (Genotype.WT, Genotype.HET, Genotype.HOM): 23,
                (Genotype.HOM, Genotype.WT, Genotype.HOM): 56,
            },
            id="3 mutations (any sex)",
        ),
        pytest.param(
            4,
            "Line-with-plus-minus",
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 15,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            {
                "wt_plus_or_minus": "PLUS",
                "target_age_days": 12,
                "target_date": "",
            },
            {(Genotype.WT, Genotype.HET): 15},
            id="2 mutations (+/+ is WT)",
        ),
        pytest.param(
            4,
            "Line-with-plus-minus",
            [
                {
                    "Mut-A": "WT",
                    "Mut-B": "HET",
                    "count_type": "any_sex",
                    "count_any_sex": 15,
                    "count_males": 1,
                    "count_females": 1,
                },
            ],
            {
                "wt_plus_or_minus": "MINUS",
                "target_age_days": 12,
                "target_date": "",
            },
            {(Genotype.WT, Genotype.HET): 15},
            id="2 mutations (-/- is WT)",
        ),
    ],
)
@pytest.mark.time_machine(dt.date(2001, 5, 22))
def test_select_genotypes_post(  # noqa: PLR0913, PLR0917
    logged_in_client,
    line_id,
    line_name,
    formset_params,
    settings_form_data,
    required_n_per_genotype,
):
    """
    Test submission of select genotypes form renders results page with
    correct context values.
    """

    formset_data = settings_form_data | create_formset_data(formset_params)
    settings_form = OptimisationSettingsForm(settings_form_data)
    settings_form.is_valid()
    response = logged_in_client.post(
        reverse("optimiser:select_genotypes", args=[line_id]),
        formset_data,
    )

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response,
        template_name="optimiser/breeding_plan/optimisation_result.html",
    )

    wt_plus_or_minus = settings_form_data["wt_plus_or_minus"]
    wt_symbol = WildtypeSymbol[wt_plus_or_minus] if wt_plus_or_minus != "" else None

    # Values should match those from the optimisation calculation
    line_stats = get_colony().get_line_stats(line_name, wt_plus_or_minus=wt_symbol)
    breeding_schemes, surplus = calculate_optimal_scheme(
        required_n_per_genotype, line_stats=line_stats, default_litter_size=6
    )
    start_date, end_date = get_colony().calculate_timeline(settings_form)

    # optimisation result context
    context = response.context
    assert isinstance(context["formset"], GenotypeFormSet)
    assert isinstance(context["settings_form"], OptimisationSettingsForm)
    assert context["total_n"] == round(surplus.total_n, 2)
    assert context["total_surplus"] == math.ceil(surplus.total_n_surplus)
    assert context["required_n"] == int(surplus.total_n - surplus.total_n_surplus)

    scheme_table = pd.DataFrame(
        breeding_schemes.items(),
        columns=("Scheme", "N matings"),
        dtype=str,
    )
    scheme_table["Start date"] = start_date.strftime("%d/%m/%Y")
    scheme_table["End date"] = end_date.strftime("%d/%m/%Y")

    pd.testing.assert_frame_equal(
        convert_html_to_df(context["scheme_table"]),
        scheme_table,
    )
    pd.testing.assert_frame_equal(
        convert_html_to_df(context["surplus_genotype_table"]),
        surplus.create_genotype_df(
            decimal_places=2, round_up_total_surplus=True
        ).astype(str),
    )


def test_select_genotypes_post_invalid_formset(logged_in_client):
    """
    Posting an invalid formset should re-render the form, with the
    appropriate errors.
    """

    # Invalid formset - all forms are marked for deletion
    formset_params = [
        {
            "Mut-A": "WT",
            "count_type": "any_sex",
            "count_any_sex": 1,
            "count_males": 1,
            "count_females": 1,
            "DELETE": "on",
        },
    ]
    settings_form_data = {
        "wt_plus_or_minus": "",
        "target_age_days": 12,
        "target_date": "",
    }
    formset_data = settings_form_data | create_formset_data(formset_params)

    response = logged_in_client.post(
        reverse("optimiser:select_genotypes", args=[1]),
        formset_data,
    )

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response, template_name="optimiser/breeding_plan/genotype_section.html"
    )
    assert isinstance(response.context["formset"], GenotypeFormSet)
    assert isinstance(response.context["settings_form"], OptimisationSettingsForm)
    assert response.context["formset"].non_form_errors() == [
        "Please provide at least one genotype"
    ]
    assert response["HX-Retarget"] == "#genotype-form-container"


@pytest.mark.parametrize(
    (
        "line_id",
        "settings_form_data",
        "formset_params",
        "mocked_line_stats",
        "expected_msg",
    ),
    [
        pytest.param(
            5,
            {"wt_plus_or_minus": "", "target_age_days": 12, "target_date": ""},
            [
                {
                    "Mut-D": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                }
            ],
            None,
            ("error", "No animals found for chosen line"),
            id="No animals found for line",
        ),
        pytest.param(
            1,
            {"wt_plus_or_minus": "", "target_age_days": 12, "target_date": ""},
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                }
            ],
            LineStatistics(line_name="Line-A", mutations=["Mut-A"]),
            ("error", "Optimisation failed for this line / genotypes combination."),
            id="Fails at optimisation step",
        ),
        pytest.param(
            1,
            {
                "wt_plus_or_minus": "",
                "target_age_days": 30,
                "target_date": dt.date(2001, 5, 23),
            },
            [
                {
                    "Mut-A": "WT",
                    "count_type": "any_sex",
                    "count_any_sex": 5,
                    "count_males": 1,
                    "count_females": 1,
                }
            ],
            None,
            (
                "warning",
                (
                    "Target date can't be achieved. Results are shown for the "
                    "earliest possible date."
                ),
            ),
            id="Timeline is infeasible",
        ),
    ],
)
@pytest.mark.time_machine(dt.date(2001, 5, 22))
def test_select_genotypes_post_processing_errors(  # noqa: PLR0913, PLR0917
    mocker,
    logged_in_client,
    line_id,
    settings_form_data,
    formset_params,
    mocked_line_stats,
    expected_msg,
):
    """
    Submitting a valid formset, which fails the optimisation calculations,
    should show the results page with appropriate messages.
    """

    if mocked_line_stats is not None:
        mocker.patch(
            "oscar_web_app.optimiser.colony_management.ColonyDev.get_line_stats",
            return_value=mocked_line_stats,
        )

    formset_data = settings_form_data | create_formset_data(formset_params)
    response = logged_in_client.post(
        reverse("optimiser:select_genotypes", args=[line_id]),
        formset_data,
    )
    messages = [
        (message.level_tag, str(message)) for message in response.context["messages"]
    ]

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response,
        template_name="optimiser/breeding_plan/optimisation_result.html",
    )
    assert isinstance(response.context["formset"], GenotypeFormSet)
    assert isinstance(response.context["settings_form"], OptimisationSettingsForm)
    assert messages == [expected_msg]


def test_line_stats_get(logged_in_client):
    """Test line statistics form is shown on GET."""

    response = logged_in_client.get(reverse("optimiser:line_stats"))

    assert response.status_code == HTTPStatus.OK
    assert isinstance(response.context["form"], LineStatisticsForm)
    assertTemplateUsed(
        response=response, template_name="optimiser/line_stats/line_stats.html"
    )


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
            id="1 mutation (no time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-AB",
                "start_date": "",
                "end_date": "",
                "wt_plus_or_minus": "",
            },
            id="2 mutations (no time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-ABC",
                "start_date": "",
                "end_date": "",
                "wt_plus_or_minus": "",
            },
            id="3 mutations (no time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "2025-11-10",
                "end_date": "",
                "wt_plus_or_minus": "",
            },
            id="1 mutation (start time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "",
                "end_date": "2025-11-10",
                "wt_plus_or_minus": "",
            },
            id="1 mutation (end time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-A",
                "start_date": "2025-11-10",
                "end_date": "2025-12-15",
                "wt_plus_or_minus": "",
            },
            id="1 mutation (start and end time restraint)",
        ),
        pytest.param(
            {
                "line": "Line-with-plus-minus",
                "start_date": "",
                "end_date": "",
                "wt_plus_or_minus": "PLUS",
            },
            id="2 mutation (+/+ is WT)",
        ),
        pytest.param(
            {
                "line": "Line-with-plus-minus",
                "start_date": "",
                "end_date": "",
                "wt_plus_or_minus": "MINUS",
            },
            id="2 mutation (-/- is WT)",
        ),
    ],
)
def test_line_stats_post(logged_in_client, form_data):
    """
    Test submission of line statistics form renders results page with
    correct context values.
    """

    response = logged_in_client.post(
        reverse("optimiser:line_stats"),
        form_data,
    )

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response,
        template_name="optimiser/line_stats/result.html",
    )

    # Values should match those in the given line stats
    start_date = (
        dt.date.fromisoformat(form_data["start_date"])
        if form_data["start_date"] != ""
        else None
    )
    end_date = (
        dt.date.fromisoformat(form_data["end_date"])
        if form_data["end_date"] != ""
        else None
    )
    wt_symbol = (
        WildtypeSymbol[form_data["wt_plus_or_minus"]]
        if form_data["wt_plus_or_minus"] != ""
        else None
    )

    line_stats = get_colony().get_line_stats(
        form_data["line"],
        start_date=start_date,
        end_date=end_date,
        wt_plus_or_minus=wt_symbol,
    )

    # Line stats context
    context = response.context
    assert isinstance(context["form"], LineStatisticsForm)
    assert context["stats_total_n"] == line_stats.total_n_offspring
    assert context["stats_genotyped_n"] == line_stats.total_n_genotyped_offspring
    assert context["stats_sexed_n"] == line_stats.total_n_sexed_offspring
    assert context["stats_matings_n"] == line_stats.total_n_successful_matings
    assert context["stats_litter_size"] == round(line_stats.average_litter_size, 2)
    assert context["stats_proportion_male"] == round(line_stats.proportion_male, 2)

    content = response.content.decode()
    assert "Average litter size at weaning:" in content
    assert "Proportion male offspring at weaning:" in content

    pd.testing.assert_frame_equal(
        convert_html_to_df(context["stats_genotype_table"]),
        line_stats.create_n_per_genotype_df().astype(str),
    )
    pd.testing.assert_frame_equal(
        convert_html_to_df(context["stats_scheme_summary_table"]),
        line_stats.create_scheme_summary_df(decimal_places=2).astype(str),
    )
    pd.testing.assert_frame_equal(
        convert_html_to_df(context["stats_scheme_number_table"], numeric_as_float=True),
        line_stats.create_scheme_number_df().astype(str),
    )
    pd.testing.assert_frame_equal(
        convert_html_to_df(context["stats_scheme_proportion_table"]),
        line_stats.create_scheme_proportion_df(decimal_places=2).astype(str),
    )


def test_line_stats_post_invalid_form(logged_in_client):
    """
    Posting an invalid form should re-render the form, with the
    appropriate errors.
    """

    # Invalid form - end_date is before start_date
    form_data = {
        "line": "Line-A",
        "start_date": "2022-08-30",
        "end_date": "2000-10-20",
        "wt_plus_or_minus": "",
    }

    response = logged_in_client.post(
        reverse("optimiser:line_stats"),
        form_data,
    )

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response, template_name="optimiser/line_stats/form_section.html"
    )
    assert "form" in response.context
    assert response.context["form"].non_field_errors() == [
        "End date cannot be before the start date."
    ]
    assert response["HX-Retarget"] == "#line-stats-form-container"


def test_line_stats_post_processing_errors(logged_in_client):
    """
    Submitting a valid form, which fails the line stats calculation,
    should show the results page with appropriate error messages.
    """

    # There are no animals in the dev data after 2030
    form_data = {
        "line": "Line-A",
        "start_date": "2030-05-20",
        "end_date": "",
        "wt_plus_or_minus": "",
    }

    response = logged_in_client.post(
        reverse("optimiser:line_stats"),
        form_data,
    )
    messages = [
        (message.level_tag, str(message)) for message in response.context["messages"]
    ]

    assert response.status_code == HTTPStatus.OK
    assertTemplateUsed(
        response=response, template_name="optimiser/line_stats/result.html"
    )
    assert isinstance(response.context["form"], LineStatisticsForm)
    assert messages == [("error", "No animals found for chosen line after 2030-05-20")]
