import pytest
from oscar_colony.breeding_scheme import BreedingScheme
from oscar_colony.breeding_scheme import Genotype
from oscar_colony.historical_stats import BreedingSchemeStatistics
from oscar_colony.historical_stats import LineStatistics


@pytest.fixture
def colony_software_pyrat(settings):
    """Use the PYRAT colony software"""

    settings.COLONY_SOFTWARE = "PYRAT"


@pytest.fixture
def expected_stats_1_mutation():
    return LineStatistics(
        line_name="Line-A",
        mutations=["Mut-A"],
        n_mutations=1,
        total_n_offspring=18,
        total_n_genotyped_offspring=18,
        total_n_sexed_offspring=18,
        total_n_offspring_per_genotype={
            (Genotype.WT,): 6,
            (Genotype.HET,): 10,
            (Genotype.HOM,): 2,
        },
        total_n_successful_matings=9,
        average_litter_size=2,
        proportion_male=0.6111,
        stats_per_breeding_scheme={
            BreedingScheme("wt", "het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=3,
                average_litter_size=2.666,
                proportion_male=0.625,
                average_n_litters_per_pair=1.5,
                total_n_offspring=8,
                total_n_genotyped_offspring=8,
                total_n_sexed_offspring=8,
                n_offspring_per_genotype={
                    (Genotype.WT,): 4,
                    (Genotype.HET,): 4,
                },
                proportion_offspring_per_genotype={
                    (Genotype.WT,): 0.5,
                    (Genotype.HET,): 0.5,
                },
            ),
            BreedingScheme("wt", "hom"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=2,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=4,
                total_n_genotyped_offspring=4,
                total_n_sexed_offspring=4,
                n_offspring_per_genotype={(Genotype.HET,): 4},
                proportion_offspring_per_genotype={(Genotype.HET,): 1.0},
            ),
            BreedingScheme("het", "het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=2,
                proportion_male=0.75,
                average_n_litters_per_pair=1.0,
                total_n_offspring=4,
                total_n_genotyped_offspring=4,
                total_n_sexed_offspring=4,
                n_offspring_per_genotype={
                    (Genotype.WT,): 2,
                    (Genotype.HET,): 1,
                    (Genotype.HOM,): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.WT,): 0.5,
                    (Genotype.HET,): 0.25,
                    (Genotype.HOM,): 0.25,
                },
            ),
            BreedingScheme("het", "hom"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=1.0,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=2,
                total_n_genotyped_offspring=2,
                total_n_sexed_offspring=2,
                n_offspring_per_genotype={
                    (Genotype.HET,): 1,
                    (Genotype.HOM,): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HET,): 0.5,
                    (Genotype.HOM,): 0.5,
                },
            ),
        },
    )


@pytest.fixture
def expected_stats_2_mutations():
    return LineStatistics(
        line_name="Line-AB",
        mutations=["Mut-A", "Mut-B"],
        n_mutations=2,
        total_n_offspring=20,
        total_n_genotyped_offspring=20,
        total_n_sexed_offspring=20,
        total_n_offspring_per_genotype={
            (Genotype.HOM, Genotype.HOM): 2,
            (Genotype.HET, Genotype.HOM): 6,
            (Genotype.HOM, Genotype.HET): 4,
            (Genotype.HET, Genotype.WT): 2,
            (Genotype.WT, Genotype.HET): 2,
            (Genotype.HET, Genotype.HET): 4,
        },
        total_n_successful_matings=10,
        average_litter_size=2,
        proportion_male=0.6,
        stats_per_breeding_scheme={
            BreedingScheme("het_hom", "hom_het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=3,
                average_litter_size=2.666,
                proportion_male=0.625,
                average_n_litters_per_pair=1.5,
                total_n_offspring=8,
                total_n_genotyped_offspring=8,
                total_n_sexed_offspring=8,
                n_offspring_per_genotype={
                    (Genotype.HOM, Genotype.HOM): 2,
                    (Genotype.HET, Genotype.HOM): 6,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HOM, Genotype.HOM): 0.25,
                    (Genotype.HET, Genotype.HOM): 0.75,
                },
            ),
            BreedingScheme("hom_wt", "het_het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=2.0,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=4,
                total_n_genotyped_offspring=4,
                total_n_sexed_offspring=4,
                n_offspring_per_genotype={
                    (
                        Genotype.HOM,
                        Genotype.HET,
                    ): 4
                },
                proportion_offspring_per_genotype={
                    (
                        Genotype.HOM,
                        Genotype.HET,
                    ): 1.0
                },
            ),
            BreedingScheme("het_wt", "wt_het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=1.5,
                proportion_male=0.6667,
                average_n_litters_per_pair=1.0,
                total_n_offspring=3,
                total_n_genotyped_offspring=3,
                total_n_sexed_offspring=3,
                n_offspring_per_genotype={
                    (Genotype.HET, Genotype.WT): 2,
                    (Genotype.WT, Genotype.HET): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HET, Genotype.WT): 0.666,
                    (Genotype.WT, Genotype.HET): 0.333,
                },
            ),
            BreedingScheme("het_wt", "wt_hom"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=1.0,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=2,
                total_n_genotyped_offspring=2,
                total_n_sexed_offspring=2,
                n_offspring_per_genotype={
                    (
                        Genotype.WT,
                        Genotype.HET,
                    ): 1,
                    (
                        Genotype.HET,
                        Genotype.HET,
                    ): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.WT, Genotype.HET): 0.5,
                    (Genotype.HET, Genotype.HET): 0.5,
                },
            ),
            BreedingScheme("hom_wt", "wt_hom"): BreedingSchemeStatistics(
                n_breeding_pairs=1,
                n_successful_matings=1,
                average_litter_size=3.0,
                proportion_male=0.6667,
                average_n_litters_per_pair=1.0,
                total_n_offspring=3,
                total_n_genotyped_offspring=3,
                total_n_sexed_offspring=3,
                n_offspring_per_genotype={
                    (
                        Genotype.HET,
                        Genotype.HET,
                    ): 3,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HET, Genotype.HET): 1,
                },
            ),
        },
    )


@pytest.fixture
def expected_stats_3_mutations():
    return LineStatistics(
        line_name="Line-ABC",
        mutations=["Mut-A", "Mut-B", "Mut-C"],
        n_mutations=3,
        total_n_offspring=20,
        total_n_genotyped_offspring=20,
        total_n_sexed_offspring=20,
        total_n_offspring_per_genotype={
            (Genotype.HET, Genotype.WT, Genotype.HOM): 10,
            (Genotype.WT, Genotype.HET, Genotype.HOM): 2,
            (Genotype.WT, Genotype.WT, Genotype.HET): 1,
            (Genotype.HET, Genotype.WT, Genotype.HET): 1,
            (Genotype.WT, Genotype.HET, Genotype.WT): 2,
            (Genotype.WT, Genotype.HET, Genotype.HET): 1,
            (Genotype.HET, Genotype.HET, Genotype.WT): 2,
            (Genotype.HET, Genotype.HET, Genotype.HET): 1,
        },
        total_n_successful_matings=10,
        average_litter_size=2,
        proportion_male=0.6,
        stats_per_breeding_scheme={
            BreedingScheme("wt_wt_het", "het_het_het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=3,
                average_litter_size=2.666,
                proportion_male=0.625,
                average_n_litters_per_pair=1.5,
                total_n_offspring=8,
                total_n_genotyped_offspring=8,
                total_n_sexed_offspring=8,
                n_offspring_per_genotype={
                    (Genotype.HET, Genotype.WT, Genotype.HOM): 6,
                    (Genotype.WT, Genotype.HET, Genotype.HOM): 2,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HET, Genotype.WT, Genotype.HOM): 0.75,
                    (Genotype.WT, Genotype.HET, Genotype.HOM): 0.25,
                },
            ),
            BreedingScheme("wt_het_het", "het_het_hom"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=2.0,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=4,
                total_n_genotyped_offspring=4,
                total_n_sexed_offspring=4,
                n_offspring_per_genotype={(Genotype.HET, Genotype.WT, Genotype.HOM): 4},
                proportion_offspring_per_genotype={
                    (Genotype.HET, Genotype.WT, Genotype.HOM): 1.0
                },
            ),
            BreedingScheme("het_wt_wt", "wt_het_hom"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=1.5,
                proportion_male=0.6667,
                average_n_litters_per_pair=1.0,
                total_n_offspring=3,
                total_n_genotyped_offspring=3,
                total_n_sexed_offspring=3,
                n_offspring_per_genotype={
                    (Genotype.WT, Genotype.WT, Genotype.HET): 1,
                    (Genotype.HET, Genotype.WT, Genotype.HET): 1,
                    (Genotype.WT, Genotype.HET, Genotype.HET): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.WT, Genotype.WT, Genotype.HET): 0.333,
                    (Genotype.HET, Genotype.WT, Genotype.HET): 0.333,
                    (Genotype.WT, Genotype.HET, Genotype.HET): 0.333,
                },
            ),
            BreedingScheme("het_wt_wt", "wt_hom_het"): BreedingSchemeStatistics(
                n_breeding_pairs=2,
                n_successful_matings=2,
                average_litter_size=1.0,
                proportion_male=0.5,
                average_n_litters_per_pair=1.0,
                total_n_offspring=2,
                total_n_genotyped_offspring=2,
                total_n_sexed_offspring=2,
                n_offspring_per_genotype={
                    (Genotype.WT, Genotype.HET, Genotype.WT): 2,
                },
                proportion_offspring_per_genotype={
                    (Genotype.WT, Genotype.HET, Genotype.WT): 1.0,
                },
            ),
            BreedingScheme("wt_hom_het", "hom_wt_wt"): BreedingSchemeStatistics(
                n_breeding_pairs=1,
                n_successful_matings=1,
                average_litter_size=3.0,
                proportion_male=0.6667,
                average_n_litters_per_pair=1.0,
                total_n_offspring=3,
                total_n_genotyped_offspring=3,
                total_n_sexed_offspring=3,
                n_offspring_per_genotype={
                    (Genotype.HET, Genotype.HET, Genotype.WT): 2,
                    (Genotype.HET, Genotype.HET, Genotype.HET): 1,
                },
                proportion_offspring_per_genotype={
                    (Genotype.HET, Genotype.HET, Genotype.WT): 0.666,
                    (Genotype.HET, Genotype.HET, Genotype.HET): 0.333,
                },
            ),
        },
    )
