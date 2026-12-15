from abc import ABC
from abc import abstractmethod
from dataclasses import dataclass
from dataclasses import field
from enum import StrEnum
from typing import TYPE_CHECKING

import pandas as pd
from django.conf import settings
from oscar_colony.breeding_scheme import BreedingScheme
from oscar_colony.breeding_scheme import Genotype
from oscar_colony.colony_management.pyrat.api import get_pyrat_data
from oscar_colony.colony_management.pyrat.api import get_pyrat_line_mutations
from oscar_colony.colony_management.pyrat.api import get_pyrat_line_name
from oscar_colony.colony_management.pyrat.api import get_pyrat_lines
from oscar_colony.colony_management.pyrat.standardise import WildtypeSymbol
from oscar_colony.colony_management.pyrat.standardise import standardise_pyrat_csv
from oscar_colony.historical_stats import LineStatistics
from oscar_colony.historical_stats import calculate_historical_stats_for_line
from oscar_colony.optimise.breeding_timeline import InfeasibleTimelineError
from oscar_colony.optimise.breeding_timeline import calculate_breeding_timeline
from oscar_colony.optimise.optimal_scheme_calculator import SurplusSummary
from oscar_colony.optimise.optimal_scheme_calculator import calculate_optimal_scheme
from oscar_colony.optimise.surplus_summary import SexSplit

from tests.pooch_test_data import pooch_data_path

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Iterator
    from datetime import date

    from django.forms import BaseFormSet

    from oscar_web_app.optimiser.forms import GenotypeForm
    from oscar_web_app.optimiser.forms import OptimisationSettingsForm


class ProcessingError(Exception):
    """Raised for backend processing issues whose message is safe to show to users."""


class ColonySoftware(StrEnum):
    """Supported colony management software"""

    DEV = "DEV"  # dev return fake colony data
    PYRAT = "PYRAT"


def get_colony() -> ColonyManagement:
    """
    Return the ColonyManagement class matching the COLONY_SOFTWARE setting.
    """

    match settings.COLONY_SOFTWARE:
        case ColonySoftware.DEV:
            return ColonyDev()

        case ColonySoftware.PYRAT:
            return ColonyPyRAT()

        case _:
            msg = (
                f"COLONY_SOFTWARE should be set to one of "
                f"{[software.name for software in ColonySoftware]}"
            )
            raise NotImplementedError(msg)


class ColonyManagement(ABC):
    """
    Abstract base class to interface with different colony management software
    via oscar_colony
    """

    @abstractmethod
    def get_lines(self) -> Iterable[pd.DataFrame]:
        """Get names and ids of available lines"""

    @abstractmethod
    def get_line_name(self, line_id: int) -> str:
        """Get name of a line from its id"""

    @abstractmethod
    def get_line_mutations(self, line_id: int) -> list[str]:
        """Get names of mutations for the given line"""

    @abstractmethod
    def get_line_stats(
        self,
        line_name: str,
        start_date: date | None = None,
        end_date: date | None = None,
        wt_plus_or_minus: WildtypeSymbol | None = None,
    ) -> LineStatistics:
        """Get historical stats for the given line"""

    def _calculate_line_stats(
        self,
        line_name: str,
        animal_data: Iterable[pd.DataFrame],
        start_date: date | None = None,
        end_date: date | None = None,
        wt_plus_or_minus: WildtypeSymbol | None = None,
    ) -> LineStatistics:
        """Standardise animal data and calculate line statistics."""

        # Standardise all fetched data
        standardised_dfs: list[pd.DataFrame] = []
        for animal_df in animal_data:
            if len(standardised_dfs) == 0 and animal_df.empty:
                msg = "No animals found for chosen line"
                if start_date and end_date:
                    msg += (
                        f" between {start_date.isoformat()} and {end_date.isoformat()}."
                    )
                elif start_date:
                    msg += f" after {start_date.isoformat()}"
                elif end_date:
                    msg += f" before {end_date.isoformat()}"
                raise ProcessingError(msg)

            standard_df = standardise_pyrat_csv(
                animal_df, wt_plus_or_minus=wt_plus_or_minus
            )
            standardised_dfs.append(standard_df)

        merged_df = pd.concat(standardised_dfs)
        if merged_df.empty:
            msg = "No animals remain for chosen line after standardisation"
            raise ProcessingError(msg)

        # Calculate historical stats across all standardised data
        return calculate_historical_stats_for_line(merged_df, line_name)

    def optimise_schemes(
        self, line_stats: LineStatistics, genotype_formset: BaseFormSet[GenotypeForm]
    ) -> tuple[dict[BreedingScheme, int], SurplusSummary]:
        """
        Calculate optimal breeding schemes for the given line.

        Parameters
        ----------
        line_stats : LineStatistics
            Historical stats for the line.
        genotype_formset : GenotypeFormset
            The completed genotype formset for this line.

        Returns
        -------
        tuple[dict[BreedingScheme, int], SurplusSummary]
            Returns 2 items:
            - optimal number of matings per breeding scheme
            - a summary of the surplus numbers for this optimal scheme
              combination
        """

        # Get names of line mutations. This is the mutation order
        # we must match in required_n_per_genotype
        mutation_names = line_stats.mutations

        # Take genotype form data and re-arrange it into the format
        # required for calculate_optimal_scheme
        required_n_per_genotype = {}
        genotype_form_data = [form.cleaned_data for form in genotype_formset]

        for genotype_data in genotype_form_data:
            genotype = []
            for mutation_name in mutation_names:
                mutation_value = genotype_data[mutation_name]
                genotype.append(Genotype[mutation_value])

            # Set required count as either a total for any sex OR
            # a specific number of males and females
            if genotype_data["count_type"] == "any_sex":
                required_count = genotype_data["count_any_sex"]
            else:
                required_count = SexSplit(
                    n_males=genotype_data["count_males"],
                    n_females=genotype_data["count_females"],
                )

            required_n_per_genotype[tuple(genotype)] = required_count

        try:
            breeding_schemes, surplus = calculate_optimal_scheme(
                required_n_per_genotype, line_stats=line_stats, default_litter_size=6
            )
        except Exception as exc:
            msg = "Optimisation failed for this line / genotypes combination."
            raise ProcessingError(msg) from exc

        return breeding_schemes, surplus

    def calculate_timeline(
        self, settings_form: OptimisationSettingsForm
    ) -> tuple[date, date]:
        """Calculate the timeline for this optimisation result.

        Parameters
        ----------
        settings_form : OptimisationSettingsForm
            The completed optimisation settings form.

        Returns
        -------
        tuple[date, date]
            The date to pair the parents, and the date the animals reach
            target_age_days.
        """

        try:
            start_date, end_date = calculate_breeding_timeline(
                target_age_days=settings_form.cleaned_data["target_age_days"],
                target_date=settings_form.cleaned_data["target_date"],
            )
        except InfeasibleTimelineError:
            # If the timeline can't be achieved with the target date,
            # re-run it assuming stating asap
            start_date, end_date = calculate_breeding_timeline(
                target_age_days=settings_form.cleaned_data["target_age_days"],
                target_date=None,
            )

        return start_date, end_date


class ColonyPyRAT(ColonyManagement):
    """
    Class to interact with colony data from pyRAT.
    """

    def get_lines(self) -> Iterator[pd.DataFrame]:
        """Get names and ids of available lines"""
        return get_pyrat_lines()

    def get_line_name(self, line_id: int) -> str:
        return get_pyrat_line_name(line_id)

    def get_line_mutations(self, line_id: int) -> list[str]:
        """Get names of mutations for the given line"""

        mutations = get_pyrat_line_mutations(line_id)
        if len(mutations) == 0:
            msg = "No mutations found for chosen line"
            raise ProcessingError(msg)

        return mutations

    def get_line_stats(
        self,
        line_name: str,
        start_date: date | None = None,
        end_date: date | None = None,
        wt_plus_or_minus: WildtypeSymbol | None = None,
    ) -> LineStatistics:
        """Get historical stats for the given line."""

        # Fetch all available animal data for the line
        animal_data = get_pyrat_data(
            species_name="Mouse",
            line_name=line_name,
            birth_date_from=start_date,
            birth_date_to=end_date,
        )

        return self._calculate_line_stats(
            line_name,
            animal_data,
            start_date=start_date,
            end_date=end_date,
            wt_plus_or_minus=wt_plus_or_minus,
        )


@dataclass
class DevDataset:
    """Information needed for a fake dev dataset."""

    # name of line in csv files
    name: str = ""
    # name of line to display in UI
    display_name: str = ""
    # mutations that appear in csv files
    mutations: list[str] = field(default_factory=list)
    # name of csv file to fetch with pooch
    data_csv: str | None = None


class ColonyDev(ColonyManagement):
    """
    For development, this class returns fake colony data.
    """

    _line_id_to_dataset: dict[int, DevDataset] = {
        1: DevDataset(
            name="Line-A",
            display_name="Line-A",
            mutations=["Mut-A"],
            data_csv="pyrat-data-1-mutation.csv",
        ),
        2: DevDataset(
            name="Line-AB",
            display_name="Line-AB",
            mutations=["Mut-A", "Mut-B"],
            data_csv="pyrat-data-2-mutations.csv",
        ),
        3: DevDataset(
            name="Line-ABC",
            display_name="Line-ABC",
            mutations=["Mut-A", "Mut-B", "Mut-C"],
            data_csv="pyrat-data-3-mutations.csv",
        ),
        4: DevDataset(
            name="Line-AB",
            display_name="Line-with-plus-minus",
            mutations=["Mut-A", "Mut-B"],
            # csv file with +/+ and -/- entries
            data_csv="pyrat-data-forbidden-genotypes.csv",
        ),
        5: DevDataset(
            name="Line-no-animals",
            display_name="Line-no-animals",
            mutations=["Mut-D"],
            data_csv=None,  # Simulates a line with no animals
        ),
    }

    def get_lines(self) -> list[pd.DataFrame]:
        """Get names and ids of available lines"""

        columns: dict[str, list[str | int]] = {"name": [], "id": []}
        for line_id, dataset in self._line_id_to_dataset.items():
            columns["name"].append(dataset.display_name)
            columns["id"].append(line_id)

        return [pd.DataFrame(columns)]

    def get_line_name(self, line_id: int) -> str:
        return self._line_id_to_dataset[line_id].display_name

    def get_line_mutations(self, line_id: int) -> list[str]:
        """Get names of mutations for the given line"""

        return self._line_id_to_dataset[line_id].mutations

    def get_line_stats(
        self,
        line_name: str,
        start_date: date | None = None,
        end_date: date | None = None,
        wt_plus_or_minus: WildtypeSymbol | None = None,
    ) -> LineStatistics:
        """Get historical stats for the given line"""

        selected_id = None
        selected_name = None
        for line_id, dataset in self._line_id_to_dataset.items():
            if dataset.display_name == line_name:
                selected_id = line_id
                selected_name = dataset.name
                break

        if (selected_id is None) or (selected_name is None):
            msg = f"line stats not found for line name: {line_name}"
            raise ValueError(msg)

        data_csv = self._line_id_to_dataset[selected_id].data_csv
        if data_csv is None:
            animal_df = pd.DataFrame()
        else:
            animal_df = pd.read_csv(
                pooch_data_path(data_csv), parse_dates=["DOB"], date_format="%d/%m/%Y"
            )

            if start_date is not None:
                animal_df = animal_df[animal_df.DOB.dt.date >= start_date]
            if end_date is not None:
                animal_df = animal_df[animal_df.DOB.dt.date <= end_date]

        return self._calculate_line_stats(
            selected_name,
            [animal_df],
            start_date=start_date,
            end_date=end_date,
            wt_plus_or_minus=wt_plus_or_minus,
        )
