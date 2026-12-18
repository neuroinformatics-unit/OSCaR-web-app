from crispy_forms.bootstrap import StrictButton
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Column
from crispy_forms.layout import Div
from crispy_forms.layout import Layout
from crispy_forms.layout import Row
from crispy_forms.layout import Submit
from django import forms
from django.core.exceptions import ValidationError
from django.forms import BaseFormSet
from django.forms import formset_factory
from django.forms.formsets import DELETION_FIELD_NAME
from django.urls import reverse
from django.utils import timezone
from oscar_colony.breeding_scheme import Genotype
from oscar_colony.colony_management.pyrat.standardise import WildtypeSymbol
from oscar_colony.optimise.surplus_summary import SexSplit

from .colony_management import get_colony


def _fetch_line_choices(*, return_ids: bool = True) -> list[tuple[int | str, str]]:
    """Fetch available line choices to populate dropdown menu

    Parameters
    ----------
    return_ids : bool, optional
        When true, return the line ids as the values. Otherwise, return
        line names.

    Returns
    -------
    list[tuple[int | str, str]
        A list of (returned_value, displayed_value) pairs
    """

    # Start with an empty default choice
    lines: list[tuple[int | str, str]] = [("", "--------")]

    for line_df in get_colony().get_lines():
        if not line_df.empty:
            lines.extend(
                [
                    (row.id, row.name) if return_ids else (row.name, row.name)
                    for row in line_df.itertuples(index=False)
                ]
            )

    return lines


def _create_wt_selection_field():
    """Create ChoiceField for selection of whether +/+ or -/- is WT"""

    return forms.TypedChoiceField(
        label="+/+ and -/-",
        choices=[("", "filter all"), ("PLUS", "+/+ is WT"), ("MINUS", "-/- is WT")],
        coerce=lambda value: WildtypeSymbol[value],
        empty_value=None,
        required=False,
    )


class LineForm(forms.Form):
    """Form to select a specific line"""

    line = forms.ChoiceField(
        label="Line name",
        choices=_fetch_line_choices(return_ids=True),
        required=False,  # Allows the blank option --- to be re-selected without error
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["line"].widget.attrs.update(
            {
                "hx-post": reverse("optimiser:line_changed"),
                "hx-target": "#genotypes-container",
                "hx-indicator": "#genotypes-spinner, #stock-spinner",
                "hx-disabled-elt": ".btn, .form-select, .form-control",
            }
        )

        self.helper = FormHelper()

        # Disable tags / csrf, as this will be placed inside an existing <form>
        self.helper.form_tag = False
        self.helper.disable_csrf = True

        self.helper.layout = Layout(
            Column("line", css_class="mx-auto"),
        )


class LineStatisticsForm(forms.Form):
    """Form to select line and date range for calculating historical statistics."""

    line = forms.ChoiceField(
        label="Line name",
        choices=_fetch_line_choices(return_ids=False),
        required=True,
    )

    start_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        required=False,
        label="start date (optional)",
    )
    end_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        required=False,
        label="end date (optional)",
    )
    wt_plus_or_minus = _create_wt_selection_field()

    def clean(self):
        """Error if end_date is before start_date."""

        cleaned_data = super().clean()
        if cleaned_data is None:
            return

        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date < start_date:
            msg = "End date cannot be before the start date."
            raise ValidationError(msg)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        date_fields = ["start_date", "end_date"]
        today = timezone.localdate()
        for field in date_fields:
            self.fields[field].widget.attrs["max"] = today

        self.helper = FormHelper()
        self.helper.attrs = {
            "hx-post": reverse("optimiser:line_stats"),
            "hx-target": "#line-stats-results-container",
            "hx-indicator": "#line-stats-results-spinner",
            "hx-disabled-elt": ".btn, .form-select, .form-control",
        }
        self.helper.layout = Layout(
            Row(
                Column("line", css_class="col-md-4"),
                Column("start_date", css_class="col-xxl-2 col-md-3 col-6"),
                Column("end_date", css_class="col-xxl-2 col-md-3 col-6"),
                # wt_plus_or_minus and submit are wrapped in one column, so
                # they wrap to a new row together
                Column(
                    "wt_plus_or_minus",
                    Submit("submit", "Calculate", css_class="btn btn-primary mb-3"),
                    css_class="col-auto gap-3 d-flex align-items-end",
                ),
                css_class="justify-content-center align-items-end gx-3",
            )
        )


class OptimisationSettingsForm(forms.Form):
    """Form with overall optimisation settings."""

    wt_plus_or_minus = _create_wt_selection_field()
    # Default to ~2 months and a maximum of ~5 years
    target_age_days = forms.IntegerField(
        label="Age (days)", min_value=1, initial=60, max_value=1825
    )
    target_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        required=False,
        label="Target date (optional)",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # don't allow target dates in the past
        self.fields["target_date"].widget.attrs["min"] = timezone.localdate()

        self.helper = FormHelper()

        # Disable tags / csrf, as this will be placed inside an existing <form>
        self.helper.form_tag = False
        self.helper.disable_csrf = True

        self.helper.layout = Layout(
            Row(
                Column("wt_plus_or_minus", css_class="col-xxl-3 col-sm-4 col-6"),
                Column("target_age_days", css_class="col-xl-3 col-sm-4 col-6"),
                Column("target_date", css_class="col-xxl-4 col-xl-5 col-sm-4 col-12"),
                css_class="justify-content-start gx-2",
            )
        )


class StockSettingsForm(forms.Form):
    """Form with overall stock settings."""

    stock_method = forms.ChoiceField(
        label="Method",
        choices=[
            ("no_constraints", "No stock constraints (optimal planning)"),
            ("manual_stock", "Enter stock manually"),
        ],
        initial="no_constraints",
        required=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["stock_method"].widget.attrs.update(
            {
                "hx-post": reverse("optimiser:stock_method_changed"),
                "hx-target": "#stock-container",
                "hx-indicator": "#stock-spinner",
                "hx-disabled-elt": ".btn, .form-select, .form-control",
            }
        )

        self.helper = FormHelper()

        # Disable tags / csrf, as this will be placed inside an existing <form>
        self.helper.form_tag = False
        self.helper.disable_csrf = True

        self.helper.layout = Layout("stock_method")


class BaseGenotypeForm(forms.Form):
    """Base genotype form - sets up shared fields and methods."""

    count_males = forms.IntegerField(label="# males", min_value=0, initial=1)
    count_females = forms.IntegerField(label="# females", min_value=0, initial=1)

    def get_genotype(self, mutation_names: list[str]) -> tuple[Genotype, ...]:
        """Return Genotypes in same order as provided mutations."""

        if set(mutation_names) != set(self.mutation_names):
            msg = "Provided mutations don't match those used in this form."
            raise ValueError(msg)

        return tuple(Genotype[self.cleaned_data[name]] for name in mutation_names)

    def get_count(self) -> SexSplit:
        data = self.cleaned_data
        return SexSplit(n_males=data["count_males"], n_females=data["count_females"])

    def validate_male_female_counts(self, cleaned_data) -> None:
        """Error if count_males AND count_females are 0 for this form."""

        n_males = cleaned_data.get("count_males", 0)
        n_females = cleaned_data.get("count_females", 0)

        if (n_males == 0) and (n_females == 0):
            # Highlight male / female fields
            self.add_error("count_males", "")
            self.add_error("count_females", "")

            # Show error message on top of form
            msg = "Must request at least one animal per row"
            raise ValidationError(msg)

    def __init__(self, *args, mutation_names: list[str] | None = None, **kwargs):
        """
        Create a ChoiceField for each provided mutation_name and setup form
        helper.
        """
        super().__init__(*args, **kwargs)
        self.mutation_names = mutation_names if mutation_names is not None else []

        # mutations is a kwarg
        for mutation_name in self.mutation_names:
            self.fields[mutation_name] = forms.ChoiceField(
                label=mutation_name,
                choices=(
                    ("WT", "WT"),
                    ("HET", "HET"),
                    ("HOM", "HOM"),
                ),
            )

        self.helper = FormHelper()
        self.helper.form_tag = False
        self.helper.disable_csrf = True


class StockForm(BaseGenotypeForm):
    """Form to specify available stock of one genotype"""

    def clean(self):
        """Error if count_males AND count_females are 0 for this form."""

        cleaned_data = super().clean()
        if cleaned_data is None:
            return

        self.validate_male_female_counts(cleaned_data)

    def __init__(self, *args, mutation_names: list[str] | None = None, **kwargs):

        super().__init__(*args, mutation_names=mutation_names, **kwargs)
        self.helper.layout = Layout(
            Row(
                # Mutations are grouped in a column so they wrap together
                Column(
                    Row(
                        *(
                            Column(name, css_class="col-auto flex-grow-1")
                            for name in self.mutation_names
                        ),
                        css_class="gx-2",
                    ),
                    css_class="col-auto flex-grow-1 mw-100",
                ),
                # Other controls are grouped in a column so they wrap together
                Column(
                    Row(
                        Column("count_males", css_class="col"),
                        Column("count_females", css_class="col"),
                        Column(
                            StrictButton(
                                "X",
                                type="button",
                                css_class="btn btn-secondary remove-form",
                            ),
                            css_class="col-auto mb-3 d-flex align-items-end",
                        ),
                        css_class="gx-2",
                    ),
                    css_class="col-lg-6 col-md-2 col-sm-3 col-12 flex-grow-1",
                ),
                css_class="genotype-form bg-light p-1 my-2 mx-0 gx-2",
            ),
            Div("DELETE", css_class="d-none"),  # Hide django's deletion checkbox
        )


class GenotypeForm(BaseGenotypeForm):
    """Form to specify required number of animals of one genotype"""

    count_any_sex = forms.IntegerField(label="# total", min_value=1, initial=1)
    count_type = forms.ChoiceField(
        choices=[("any_sex", "any sex"), ("specific_sex", "# males/females")],
        initial="any_sex",
        label="Required sex",
    )

    def clean(self):
        """Error if count_males AND count_females are 0 for this form."""

        cleaned_data = super().clean()
        if (cleaned_data is None) or (cleaned_data.get("count_type") != "specific_sex"):
            return

        self.validate_male_female_counts(cleaned_data)

    def get_count(self) -> int | SexSplit:
        data = self.cleaned_data
        if data["count_type"] == "any_sex":
            return data["count_any_sex"]

        return SexSplit(n_males=data["count_males"], n_females=data["count_females"])

    def __init__(self, *args, mutation_names: list[str] | None = None, **kwargs):

        super().__init__(*args, mutation_names=mutation_names, **kwargs)

        self.helper.layout = Layout(
            Row(
                # Mutations are grouped in a column so they wrap together
                Column(
                    Row(
                        *(
                            Column(name, css_class="col-auto flex-grow-1")
                            for name in self.mutation_names
                        ),
                        css_class="gx-2",
                    ),
                    css_class="col-auto flex-grow-1 mw-100",
                ),
                # Other controls are grouped in a column so they wrap together
                Column(
                    Row(
                        Column("count_type", css_class="col-lg-5 col-sm-4 col-12"),
                        Column(
                            Div("count_any_sex", css_class="count-any-sex"),
                            Row(
                                Column("count_males", css_class="col-6"),
                                Column("count_females", css_class="col-6"),
                                css_class="count-specific-sex gx-2",
                            ),
                            css_class="col",
                        ),
                        Column(
                            StrictButton(
                                "X",
                                type="button",
                                css_class="btn btn-secondary remove-form",
                            ),
                            css_class="col-auto mb-3 d-flex align-items-end",
                        ),
                        css_class="gx-2",
                    ),
                    css_class="col-xl-7 col-lg-8 col-md-8 col-12 flex-grow-1",
                ),
                css_class="genotype-form bg-light p-1 my-2 mx-0 gx-2",
            ),
            Div("DELETE", css_class="d-none"),  # Hide django's deletion checkbox
        )


class BaseGenotypeFormset(BaseFormSet):
    """Base class for the formset - allows custom formset validation"""

    def clean(self):
        """On form submission, check that all provided genotypes are unique"""

        # Check individual genotype forms are valid
        if any(self.errors):
            return

        genotypes = set()
        mutation_fields = self.forms[0].mutation_names

        for form in self.forms:
            # ignore forms marked for deletion
            if self.can_delete and form.cleaned_data.get(DELETION_FIELD_NAME, False):
                continue

            genotype = tuple(
                form.cleaned_data.get(mutation_field)
                for mutation_field in mutation_fields
            )

            if genotype in genotypes:
                msg = "All genotypes must be unique"
                raise ValidationError(msg)
            genotypes.add(genotype)

    def get_n_per_genotype(
        self, mutation_names: list[str]
    ) -> dict[tuple[Genotype, ...], int | SexSplit]:
        """
        Get number of animals per genotype specified in the formset.

        Genotypes are returned in the same order as the provided mutation_names.
        """

        n_per_genotype = {}
        for form in self.forms:
            # ignore forms marked for deletion
            if self.can_delete and form.cleaned_data.get(DELETION_FIELD_NAME, False):
                continue

            n_per_genotype[form.get_genotype(mutation_names)] = form.get_count()

        return n_per_genotype


GenotypeFormSet = formset_factory(
    GenotypeForm,
    formset=BaseGenotypeFormset,
    extra=0,
    can_delete=True,
    min_num=1,
    validate_min=True,
)

StockFormSet = formset_factory(
    StockForm,
    formset=BaseGenotypeFormset,
    extra=0,
    can_delete=True,
    min_num=1,
    validate_min=True,
)
