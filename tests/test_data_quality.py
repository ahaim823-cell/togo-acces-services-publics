import unittest

import numpy as np

from lib import (
    allocate_national_total_by_population,
    apply_agency_filters,
    calculate_need_index,
    load,
    weighted_gini,
)


class DashboardDataQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()

    def test_administrative_units_and_population_reconcile(self):
        prefectures = self.data["P"]
        communes = self.data["C"]
        cantons = self.data["K"]

        self.assertEqual(len(prefectures), 39)
        self.assertEqual(prefectures["prefecture"].nunique(), 39)
        self.assertEqual(len(communes), 116)
        self.assertEqual(communes["nom"].nunique(), 116)
        self.assertEqual(int(prefectures["pop2022"].sum()), 8_095_498)
        self.assertEqual(int(communes["pop"].sum()), 8_095_498)
        self.assertEqual(len(cantons), 597)
        canton_totals = cantons.groupby(["prefecture", "commune"])["pop"].sum()
        commune_totals = communes.set_index(["prefecture", "nom"])["pop"]
        commune_totals.index = commune_totals.index.set_names(["prefecture", "commune"])
        self.assertTrue(canton_totals.sort_index().equals(commune_totals.sort_index()))

    def test_prefecture_boundaries_match_all_census_prefecture_codes(self):
        prefectures = self.data["P"]
        boundaries = self.data["GEO"]["features"]
        boundary_codes = [feature["properties"]["prefecture"] for feature in boundaries]

        self.assertEqual(len(boundaries), 39)
        self.assertEqual(len(set(boundary_codes)), 39)
        self.assertEqual(set(boundary_codes), set(prefectures["prefecture"]))
        self.assertTrue(all(feature["geometry"]["type"] == "MultiPolygon" for feature in boundaries))

    def test_national_series_allocation_is_population_weighted_and_reconciles(self):
        prefectures = self.data["P"]
        allocated = allocate_national_total_by_population(100_000, prefectures)

        self.assertAlmostEqual(allocated["volume_modele"].sum(), 100_000)
        self.assertAlmostEqual(allocated["part_population_pct"].sum(), 100)
        largest = allocated.loc[prefectures["pop2022"].idxmax(), "volume_modele"]
        smallest = allocated.loc[prefectures["pop2022"].idxmin(), "volume_modele"]
        self.assertGreater(largest, smallest)

    def test_service_datasets_are_present(self):
        self.assertEqual(len(self.data["A"]), 93)
        self.assertFalse(self.data["E"].empty)
        self.assertFalse(self.data["I"].empty)

    def test_agency_operator_and_status_filters_recompute_all_metrics(self):
        prefectures = self.data["P"]
        agencies = self.data["A"]
        communes = self.data["C"]

        default_agencies = agencies[
            agencies.operateur.isin(["TdE", "CEET"])
            & agencies.statut.isin(["En service", "Non renseigné"])
        ]
        default = apply_agency_filters(prefectures, default_agencies, communes, ["TdE", "CEET"])
        self.assertEqual(int(default.ag_total.sum()), 89)
        self.assertEqual(int(default.communes_couvertes.sum()), 53)
        self.assertEqual(int(default.communes_2op.sum()), 25)

        ceet_agencies = agencies[
            agencies.operateur.eq("CEET") & agencies.statut.eq("En service")
        ]
        ceet_only = apply_agency_filters(prefectures, ceet_agencies, communes, ["CEET"])
        self.assertEqual(int(ceet_only.ag_total.sum()), 27)
        self.assertEqual(int(ceet_only.ag_TdE.sum()), 0)
        self.assertEqual(int(ceet_only.communes_2op.sum()), 0)

        no_agencies = apply_agency_filters(prefectures, agencies.iloc[0:0], communes, [])
        self.assertEqual(int(no_agencies.ag_total.sum()), 0)
        self.assertEqual(int(no_agencies.communes_couvertes.sum()), 0)

    def test_electricity_year_and_agency_filters_change_need_scores(self):
        prefectures = self.data["P"].copy()
        all_agencies = self.data["A"]
        active = all_agencies[
            all_agencies.operateur.isin(["TdE", "CEET"])
            & all_agencies.statut.isin(["En service", "Non renseigné"])
        ]
        default = apply_agency_filters(prefectures, active, self.data["C"], ["TdE", "CEET"])
        ceet = all_agencies[
            all_agencies.operateur.eq("CEET")
            & all_agencies.statut.isin(["En service", "Non renseigné"])
        ]
        ceet_only = apply_agency_filters(prefectures, ceet, self.data["C"], ["CEET"])

        need_2018 = calculate_need_index(default, "elec_2018")
        need_2021 = calculate_need_index(default, "elec_2021")
        need_ceet = calculate_need_index(ceet_only, "elec_2021")
        self.assertFalse(np.allclose(need_2018, need_2021))
        self.assertFalse(np.allclose(need_2021, need_ceet))
        self.assertEqual(int(np.isfinite(need_2018).sum()), 38)
        self.assertTrue(np.isfinite(weighted_gini(
            default.pop2022,
            default.pop2022 * default.elec_2018 / 100,
        )))
        self.assertTrue(np.isfinite(weighted_gini(default.pop2022, default.ag_total)))

    def test_lorenz_curves_are_valid_cumulative_shares(self):
        curves = (
            (self.data["L1"], "part_agences"),
            (self.data["L2"], "part_personnes_avec_acces"),
        )
        for curve, value_column in curves:
            population = curve["part_population"].to_numpy()
            values = curve[value_column].to_numpy()

            self.assertTrue(np.isfinite(population).all())
            self.assertTrue(np.isfinite(values).all())
            self.assertTrue(((population >= 0) & (population <= 1)).all())
            self.assertTrue(((values >= 0) & (values <= 1)).all())
            self.assertTrue(np.all(np.diff(population) >= 0))
            self.assertTrue(np.all(np.diff(values) >= 0))
            self.assertAlmostEqual(population[0], 0)
            self.assertAlmostEqual(population[-1], 1)
            self.assertAlmostEqual(values[0], 0)
            self.assertAlmostEqual(values[-1], 1)


if __name__ == "__main__":
    unittest.main()
