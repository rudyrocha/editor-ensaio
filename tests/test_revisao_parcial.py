import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import ensaio
import revisao_web


def faixa(order, start, end, included=True):
    return ensaio.Segment(order, start, end, start, end, end - start, included, "", "musica")


class RevisaoParcial(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.config_path = root / "config.json"
        self.config_path.write_text(json.dumps({"raiz": str(root)}), encoding="utf-8")
        self.cfg = ensaio.load_config(self.config_path)
        ensaio.ensure_directories(self.cfg)
        self.master = root / "master.wav"
        self.master.touch()
        self.review = self.cfg.pasta_revisao / "segmentos.csv"
        manifest = self.cfg.pasta_revisao / "manifesto.json"
        manifest.write_text(json.dumps({
            "data_codigo": "261210",
            "duracao_master": 100,
            "master": str(self.master),
        }), encoding="utf-8")
        ensaio.write_review_csv(self.review, [faixa(1, 10, 30), faixa(2, 35, 40, False), faixa(3, 60, 90)])
        self.state = revisao_web.AppState(root, self.cfg, self.config_path)

    def test_salva_sem_preencher_todos_os_titulos_e_exige_titulo_para_finalizar(self):
        payload = {"segmentos": [{"ordem": 1, "incluir": True, "titulo": "Été — 東京"}]}
        self.state.save_review(payload)
        rows = self.state.load_payload()["segmentos"]
        self.assertEqual([item["titulo"] for item in rows], ["Été — 東京", "", ""])
        with self.assertRaisesRegex(revisao_web.ReviewError, "Informe o nome da faixa 3"):
            self.state.start_finalize(payload)
        with self.assertRaisesRegex(ensaio.EnsaioError, "faixa 3 está sem título"):
            ensaio.read_review_csv(self.review)

    def test_lista_intervalos_no_inicio_no_fim_e_entre_faixas(self):
        self.assertEqual(self.state.load_payload()["lacunas"], [
            {"inicio": 0, "fim": 10}, {"inicio": 30, "fim": 35},
            {"inicio": 40, "fim": 60}, {"inicio": 90, "fim": 100},
        ])

    def test_recuperacao_salva_pendencias_e_renumera_cronologicamente(self):
        with patch.object(ensaio, "create_previews") as previews:
            result = self.state.recover_segment({
                "segmentos": [{"ordem": 1, "incluir": True, "titulo": "Já identificada"}],
                "inicio": 42.5, "fim": 48.25,
            })
        self.assertEqual(result["foco_ordem"], 3)
        rows = ensaio.read_all_review_rows(self.review)
        self.assertEqual([row.ordem for row in rows], [1, 2, 3, 4])
        self.assertEqual(rows[0].titulo, "Já identificada")
        self.assertFalse(rows[1].incluir)
        self.assertEqual((rows[2].inicio_corte, rows[2].fim_corte), (42.5, 48.25))
        self.assertEqual(rows[2].classificacao, "recuperado_manual")
        self.assertTrue(rows[2].incluir)
        self.assertEqual(rows[2].titulo, "")
        previews.assert_called_once()
        self.assertEqual(len(list((self.review.parent / "historico_estrutura").glob("*.csv"))), 1)

    def test_intervalo_invalido_ou_falha_de_previa_preserva_os_dados(self):
        before = self.review.read_bytes()
        with self.assertRaisesRegex(revisao_web.ReviewError, "faixas existentes"):
            self.state.recover_segment({"segmentos": [], "inicio": 31, "fim": 41})
        with patch.object(ensaio, "create_previews", side_effect=ensaio.EnsaioError("Falha no FFmpeg")):
            with self.assertRaisesRegex(ensaio.EnsaioError, "Falha no FFmpeg"):
                self.state.recover_segment({
                    "segmentos": [{"ordem": 1, "incluir": True, "titulo": "Alteração ainda não salva"}],
                    "inicio": 42, "fim": 48,
                })
        self.assertEqual(self.review.read_bytes(), before)

    def test_revisao_sem_faixas_permite_recuperar_da_gravacao_inteira(self):
        ensaio.write_review_csv(self.review, [])
        self.assertEqual(self.state.load_payload()["lacunas"], [{"inicio": 0, "fim": 100}])
        self.state.save_review({"segmentos": []})
        with patch.object(ensaio, "create_previews"):
            result = self.state.recover_segment({"segmentos": [], "inicio": 12, "fim": 21})
        self.assertEqual(result["foco_ordem"], 1)

    def test_log_web_preserva_utf8_mesmo_se_ambiente_usa_ascii(self):
        expected = "Revisão — Zürich, 東京, Ελληνικά"
        with patch.dict(os.environ, {"PYTHONIOENCODING": "ascii"}):
            self.state._start_subprocess(
                [sys.executable, "-c", f"print({expected!r})"], "analise", "teste.log"
            )
        self.addCleanup(self.state.log_handle.close)
        self.state.process.wait(timeout=10)
        status = self.state.status()
        self.assertEqual(status["codigo"], 0)
        self.assertEqual(status["log"].strip(), expected)
