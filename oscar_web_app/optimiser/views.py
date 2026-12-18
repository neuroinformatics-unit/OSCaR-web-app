import math
from typing import TYPE_CHECKING
from typing import Any

import pandas as pd
from django.contrib import messages
from django.shortcuts import render
from django.views.decorators.http import require_POST

from oscar_web_app.optimiser.colony_management import ProcessingError

from .colony_management import get_colony
from .forms import GenotypeFormSet
from .forms import LineForm
from .forms import LineStatisticsForm
from .forms import OptimisationSettingsForm
from .forms import StockFormSet
from .forms import StockSettingsForm

if TYPE_CHECKING:
    from django.forms import Form
    from django.http import HttpRequest
    from django.http import HttpResponse
    from django.http import QueryDict

    from .forms import BaseGenotypeFormset


def _initialise_stock_formset(
    mutations: list[str], data: QueryDict | None = None
) -> dict[str, BaseGenotypeFormset]:
    """Initialise the stock formset, optionally including request.POST data"""

    error_messages = {"too_few_forms": "Please provide at least one genotype"}
    return {
        "stock_formset": StockFormSet(
            data,
            form_kwargs={"mutation_names": mutations},
            error_messages=error_messages,
            prefix="stock",
        )
    }


def _initialise_genotype_forms(
    mutations: list[str], data: QueryDict | None = None
) -> dict[str, BaseGenotypeFormset | Form]:
    """
    Initialise the genotype settings form and formset, optionally including
    request.POST data.
    """

    error_messages = {"too_few_forms": "Please provide at least one genotype"}
    return {
        "optimisation_settings_form": OptimisationSettingsForm(data),
        "genotype_formset": GenotypeFormSet(
            data,
            form_kwargs={"mutation_names": mutations},
            error_messages=error_messages,
            prefix="required",
        ),
    }


def breeding_plan(request: HttpRequest) -> HttpResponse:
    """Show the default, empty breeding plan page."""

    line_form = LineForm()
    stock_settings_form = StockSettingsForm()

    return render(
        request,
        "optimiser/breeding_plan/breeding_plan.html",
        {
            "line_form": line_form,
            "stock_settings_form": stock_settings_form,
        },
    )


@require_POST
def line_changed(request: HttpRequest) -> HttpResponse:
    """Update the breeding plan page when the selected line is changed."""

    line_id = request.POST.get("line")
    stock_method = request.POST.get("stock_method")
    stock_settings_context = {"stock_settings_form": StockSettingsForm(request.POST)}

    if line_id == "":
        return render(
            request,
            "optimiser/breeding_plan/line_changed.html",
            stock_settings_context,
        )

    try:
        mutations = get_colony().get_line_mutations(line_id)
        form_context = stock_settings_context | _initialise_genotype_forms(mutations)
        if stock_method == "manual_stock":
            form_context = form_context | _initialise_stock_formset(mutations)
    except ProcessingError as e:
        messages.error(request, str(e))
        form_context = stock_settings_context | {"line_invalid": True}

    return render(request, "optimiser/breeding_plan/line_changed.html", form_context)


@require_POST
def stock_method_changed(request: HttpRequest) -> HttpResponse:
    """Update the breeding plan page when the stock method is changed."""

    line_id = request.POST.get("line")
    stock_method = request.POST.get("stock_method")
    stock_settings_context = {"stock_settings_form": StockSettingsForm(request.POST)}

    if (line_id == "") or (stock_method == "no_constraints"):
        return render(
            request, "optimiser/breeding_plan/stock.html", stock_settings_context
        )

    try:
        mutations = get_colony().get_line_mutations(int(line_id))
        form_context = stock_settings_context | _initialise_stock_formset(mutations)
    except ProcessingError as e:
        messages.error(request, str(e))
        form_context = stock_settings_context | {"line_invalid": True}

    return render(request, "optimiser/breeding_plan/stock.html", form_context)


@require_POST
def run_optimisation(request: HttpRequest) -> HttpResponse:
    """Run the optimisation calculation on form submission."""

    line_form = LineForm(request.POST)
    stock_settings_form = StockSettingsForm(request.POST)
    stock_settings_context = {"stock_settings_form": stock_settings_form}
    if not (line_form.is_valid() and stock_settings_form.is_valid()):
        return render(
            request,
            "optimiser/breeding_plan/optimisation_result.html",
            stock_settings_context,
        )

    line_id = int(line_form.cleaned_data["line"])
    line_name = dict(line_form.fields["line"].choices)[line_id]  # type: ignore[attr-defined]

    try:
        mutations = get_colony().get_line_mutations(line_id)
        form_context = stock_settings_context | _initialise_genotype_forms(
            mutations, request.POST
        )

        if stock_settings_form.cleaned_data["stock_method"] == "manual_stock":
            form_context = form_context | _initialise_stock_formset(
                mutations, request.POST
            )

    except ProcessingError as e:
        messages.error(request, str(e))
        return render(
            request,
            "optimiser/breeding_plan/optimisation_result.html",
            stock_settings_context,
        )

    for form in form_context.values():
        if not form.is_valid():
            return render(
                request,
                "optimiser/breeding_plan/optimisation_result.html",
                form_context,
            )

    # Run optimisation calculations and render the results
    context = _create_optimisation_result_context(request, line_name, form_context)
    return render(
        request,
        "optimiser/breeding_plan/optimisation_result.html",
        context,
    )


def line_statistics(request: HttpRequest) -> HttpResponse:

    if request.method == "POST":
        form = LineStatisticsForm(request.POST)
        if form.is_valid():
            # Run line statistics calculations and render the results
            context = _create_line_stats_context(request, form)
            return render(
                request,
                "optimiser/line_stats/result.html",
                context,
            )

        # show the invalid form with any errors displayed
        response = render(
            request, "optimiser/line_stats/form_section.html", {"form": form}
        )
        response["HX-Retarget"] = "#line-stats-form-container"
        return response

    # show the empty form
    form = LineStatisticsForm()
    return render(request, "optimiser/line_stats/line_stats.html", {"form": form})


def _strip_decimal_places(input_value: float) -> str:
    return f"{input_value:.0f}"


def _convert_to_html_table(
    df: pd.DataFrame, *, format_float_as_int: bool = False
) -> str:
    """Convert a Pandas DataFrame into an HTML table.

    Parameters
    ----------
    df : pd.DataFrame
        Pandas DataFrame to convert
    format_float_as_int : bool, optional
        If True, decimal places will be stripped from all float values e.g.
        6.0 -> 6

    Returns
    -------
    str
        HTML table
    """

    float_format = _strip_decimal_places if format_float_as_int else None

    return df.to_html(
        classes=[
            "table",
            "table-striped",
            "table-bordered",
            "text-center",
            "align-middle",
        ],
        index=False,
        justify="center",
        na_rep="",
        float_format=float_format,
    )


def _create_optimisation_result_context(
    request: HttpRequest,
    line_name: str,
    form_context: dict[str, Any],
    decimal_places: int = 2,
) -> dict[str, Any]:
    """
    Run the optimisation calculations for the given line_name, and create
    a context dict with required values for the results page.

    Parameters
    ----------
    request: HttpRequest
        The request that triggered this optimisation calculation
    line_name : str
        Name of the line
    form_context: dict[str, Any]
        Dict containing completed breeding plan forms
    decimal_places: int
        Number of decimal places to round values to.

    Returns
    -------
    dict[str, Any]
        Context required for results page
    """
    colony_management = get_colony()
    context = form_context.copy()
    settings_form = form_context["optimisation_settings_form"]
    genotype_formset = form_context["genotype_formset"]
    stock_formset = form_context.get("stock_formset")

    try:
        line_stats = colony_management.get_line_stats(
            line_name, wt_plus_or_minus=settings_form.cleaned_data["wt_plus_or_minus"]
        )
        schemes, surplus = colony_management.optimise_schemes(
            line_stats, genotype_formset, stock_formset
        )
    except ProcessingError as e:
        messages.error(request, str(e))
        return context

    start_date, end_date = colony_management.calculate_timeline(settings_form)
    target_date = settings_form.cleaned_data["target_date"]
    if (target_date is not None) and (end_date > target_date):
        messages.warning(
            request,
            (
                "Target date can't be achieved. Results are shown for the "
                "earliest possible date."
            ),
        )

    # Convert breeding schemes into a table for easier viewing
    scheme_table = pd.DataFrame(
        schemes.items(),
        columns=("Scheme", "N matings"),
        dtype=str,
    )
    scheme_table["Start date"] = start_date.strftime("%d/%m/%Y")
    scheme_table["End date"] = end_date.strftime("%d/%m/%Y")
    scheme_table = _convert_to_html_table(scheme_table)

    surplus_genotype_table = _convert_to_html_table(
        surplus.create_genotype_df(
            decimal_places=decimal_places, round_up_total_surplus=True
        )
    )

    return context | {
        "scheme_table": scheme_table,
        "total_n": round(surplus.total_n, decimal_places),
        "total_surplus": math.ceil(surplus.total_n_surplus),
        # required_n is always a whole number, so int() to display like
        # 35, rather than 35.0
        "required_n": int(surplus.total_n - surplus.total_n_surplus),
        "surplus_genotype_table": surplus_genotype_table,
    }


def _create_line_stats_context(
    request: HttpRequest, line_stats_form: LineStatisticsForm, decimal_places: int = 2
) -> dict[str, Any]:
    """
    Run line statistics calculations, and create a context dict with required
    values for the results page.

    Parameters
    ----------
    request: HttpRequest
        The request that triggered this line statistics calculation
    line_stats_form : LineStatisticsForm
        The completed line statistics form
    decimal_places: int
        Number of decimal places to round values to.

    Returns
    -------
    dict[str, Any]
        Context dict for line statistics results
    """
    context = {"form": line_stats_form}
    colony_management = get_colony()

    try:
        line_stats = colony_management.get_line_stats(
            line_name=line_stats_form.cleaned_data["line"],
            start_date=line_stats_form.cleaned_data["start_date"],
            end_date=line_stats_form.cleaned_data["end_date"],
            wt_plus_or_minus=line_stats_form.cleaned_data["wt_plus_or_minus"],
        )
    except ProcessingError as e:
        messages.error(request, str(e))
        return context

    n_per_genotype_df = _convert_to_html_table(line_stats.create_n_per_genotype_df())
    scheme_summary_df = _convert_to_html_table(
        line_stats.create_scheme_summary_df(decimal_places)
    )
    scheme_number_df = _convert_to_html_table(
        line_stats.create_scheme_number_df(), format_float_as_int=True
    )
    scheme_proportion_df = _convert_to_html_table(
        line_stats.create_scheme_proportion_df(decimal_places)
    )

    return context | {
        "stats_total_n": line_stats.total_n_offspring,
        "stats_genotyped_n": line_stats.total_n_genotyped_offspring,
        "stats_sexed_n": line_stats.total_n_sexed_offspring,
        "stats_matings_n": line_stats.total_n_successful_matings,
        "stats_litter_size": round(line_stats.average_litter_size, decimal_places),
        "stats_proportion_male": round(line_stats.proportion_male, decimal_places),
        "stats_genotype_table": n_per_genotype_df,
        "stats_scheme_summary_table": scheme_summary_df,
        "stats_scheme_number_table": scheme_number_df,
        "stats_scheme_proportion_table": scheme_proportion_df,
    }
