import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class DashboardSmokeTests(unittest.TestCase):
    def test_each_dashboard_page_renders_without_exception(self):
        app_file = Path(__file__).resolve().parents[1] / "app.py"
        pages = (
            "01 · Synthèse",
            "02 · Profil des territoires",
            "03 · Évolution 2010–2022",
            "04 · Accès aux services",
            "05 · État civil et identité",
            "06 · Priorités et simulateur",
            "07 · Fiche territoire",
            "08 · Méthode et qualité",
        )
        app = AppTest.from_file(str(app_file), default_timeout=120).run()
        self.assertFalse(app.exception)

        for page in pages[1:]:
            app.radio(key="nav").set_value(page)
            app.run()
            self.assertFalse(app.exception, f"Page failed to render: {page}")

    def test_global_and_subterritory_filters_work_together(self):
        app_file = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_file), default_timeout=120).run()
        app.multiselect(key="f_op").set_value(["CEET"])
        app.multiselect(key="f_st").set_value(["En service"])
        app.selectbox(key="f_elec_year").set_value(2018)
        app.run()
        self.assertFalse(app.exception)

        app.radio(key="nav").set_value(app.radio(key="nav").options[1])
        app.run()
        commune_filter = app.multiselect(key="f_communes")
        self.assertTrue(commune_filter.options)
        commune_filter.set_value([commune_filter.options[0]])
        app.run()
        self.assertFalse(app.exception)

        canton_filter = app.multiselect(key="f_cantons")
        self.assertTrue(canton_filter.options)
        canton_filter.set_value([canton_filter.options[0]])
        app.run()
        self.assertFalse(app.exception)

        for page_index in (3, 5, 6):
            app.radio(key="nav").set_value(app.radio(key="nav").options[page_index])
            app.run()
            self.assertFalse(app.exception, f"Filters failed on page index {page_index}")

        app.multiselect(key="f_op").set_value(["TdE", "CEET"])
        blitta = next(option for option in app.multiselect(key="f_pref").options if option.casefold() == "blitta")
        app.multiselect(key="f_pref").set_value([blitta])
        app.selectbox(key="f_elec_year").set_value(2018)
        app.radio(key="nav").set_value(app.radio(key="nav").options[3])
        app.run()
        self.assertFalse(app.exception, "A selected territory with missing 2018 electricity must be handled")

        app.radio(key="nav").set_value(app.radio(key="nav").options[5])
        app.run()
        self.assertFalse(app.exception, "The priority score must handle a missing electricity observation")
        app.radio(key="nav").set_value(app.radio(key="nav").options[6])
        app.run()
        self.assertFalse(app.exception, "The territory sheet must handle a missing electricity observation")


if __name__ == "__main__":
    unittest.main()
