import unittest
from datetime import datetime, timezone

import dora


def ts(h, m=0):
    return datetime(2026, 12, 1, h, m, tzinfo=timezone.utc)


class DoraTests(unittest.TestCase):
    def test_lead_time_usa_mediana_en_minutos_desde_primer_commit(self):
        deploys = [{"state": "success", "first_commit_at": ts(8), "finished_at": ts(9)},
                   {"state": "success", "first_commit_at": ts(8), "finished_at": ts(8, 10)},
                   {"state": "success", "first_commit_at": ts(8), "finished_at": ts(8, 30)},
                   {"state": "failure", "first_commit_at": ts(0), "finished_at": ts(9)}]
        self.assertEqual(dora.lead_time(deploys)["median_min"], 30.0)

    def test_cfr_cuenta_fallos_y_despliegues_corregidos_con_hotfix(self):
        deploys = dora.mark_hotfixed([{"state": "success"}, {"state": "success", "is_fix": True},
                                      {"state": "failure"}, {"state": "success"}])
        self.assertEqual(dora.change_failure_rate(deploys), {"failed": 2, "total": 4, "pct": 50.0})

    def test_mttr_parte_de_la_hora_de_alerta_de_la_plantilla(self):
        issue = {"created_at": "2026-12-01T10:00:00Z", "closed_at": "2026-12-01T10:45:00Z",
                 "body": "### Hora de la alerta (UTC)\n\n2026-12-01T10:15:00Z\n\n### Severidad\n\nAlta"}
        self.assertEqual(dora.mttr([issue])["median_min"], 30.0)

    def test_mttr_sin_hora_de_alerta_usa_apertura_del_ticket(self):
        issue = {"created_at": "2026-12-01T10:00:00Z", "closed_at": "2026-12-01T11:00:00Z", "body": None}
        self.assertEqual(dora.mttr([issue])["median_min"], 60.0)

    def test_niveles_dora(self):
        lvl = dora.levels({"per_week": 8}, {"median_min": 30}, {"pct": 20, "total": 5}, {"median_min": None})
        self.assertEqual(lvl, {"deployment_frequency": "Elite", "lead_time": "Elite",
                               "change_failure_rate": "Low", "mttr": "sin datos"})

    def test_formato_de_duraciones(self):
        self.assertEqual(dora.fmt_minutes(12), "12 min")
        self.assertEqual(dora.fmt_minutes(90), "1.5 h")
        self.assertEqual(dora.fmt_minutes(None), "sin datos")


if __name__ == "__main__":
    unittest.main()
