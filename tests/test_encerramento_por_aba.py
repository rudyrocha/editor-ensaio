import json
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import revisao_web


class EncerramentoPorAba(unittest.TestCase):
    def setUp(self):
        self.state = SimpleNamespace(lock=threading.RLock(), process=None, status=Mock())
        self.now = 0
        clock = patch.object(revisao_web, "time", SimpleNamespace(monotonic=lambda: self.now))
        clock.start()
        self.addCleanup(clock.stop)
        self.server = revisao_web.Server(("127.0.0.1", 0), revisao_web.Handler, self.state)
        self.addCleanup(self.server.server_close)
        self.server.schedule_shutdown = Mock()

    def send_tab(self, tab_id, opened):
        self.server.update_tab({"id": str(tab_id), "aberta": opened})

    def tick(self, seconds):
        self.now += seconds
        self.server.service_actions()

    def test_fechar_a_ultima_aba_aguarda_reabertura_e_depois_encerra(self):
        first, second = uuid4(), uuid4()
        self.send_tab(first, True)
        self.send_tab(first, False)
        self.tick(self.server.tab_close_grace - 1)
        self.server.schedule_shutdown.assert_not_called()
        self.send_tab(second, True)
        self.tick(self.server.tab_close_grace)
        self.server.schedule_shutdown.assert_not_called()
        self.send_tab(second, False)
        self.tick(self.server.tab_close_grace)
        self.server.schedule_shutdown.assert_called_once()

    def test_outra_aba_aberta_mantem_servidor_ativo(self):
        first, second = uuid4(), uuid4()
        self.send_tab(first, True)
        self.send_tab(second, True)
        self.send_tab(first, False)
        self.tick(self.server.tab_close_grace * 2)
        self.server.schedule_shutdown.assert_not_called()

    def test_sinal_atrasado_nao_reabre_aba_fechada(self):
        tab_id = uuid4()
        self.send_tab(tab_id, False)
        self.send_tab(tab_id, True)
        self.tick(self.server.tab_close_grace)
        self.server.schedule_shutdown.assert_called_once()

    def test_sem_sinal_de_fechamento_encerra_apos_expirar_ultimo_sinal(self):
        tab_id = uuid4()
        self.send_tab(tab_id, True)
        self.tick(100)
        self.send_tab(tab_id, True)
        self.tick(100)
        self.server.schedule_shutdown.assert_not_called()
        self.tick(self.server.tab_heartbeat_timeout - 100)
        self.server.schedule_shutdown.assert_called_once()

    def test_aba_com_conexao_aberta_sobrevive_a_exportacao_sem_temporizador(self):
        tab_id = uuid4()
        self.state.process = Mock()
        self.state.process.poll.return_value = None
        self.send_tab(tab_id, True)
        stream = self.server.open_tab_presence(tab_id)
        self.assertIsNotNone(stream)
        self.tick(self.server.tab_heartbeat_timeout + 1)
        self.state.process.poll.return_value = 0
        self.tick(1)
        self.server.schedule_shutdown.assert_not_called()
        self.send_tab(tab_id, False)
        self.assertTrue(stream.is_set())
        self.server.close_tab_presence(tab_id, stream)
        self.tick(self.server.tab_close_grace)
        self.server.schedule_shutdown.assert_called_once()

    def test_queda_da_conexao_tem_prazo_para_reconectar_e_depois_encerra(self):
        tab_id = uuid4()
        self.send_tab(tab_id, True)
        stream = self.server.open_tab_presence(tab_id)
        self.tick(self.server.tab_heartbeat_timeout + 1)
        self.server.close_tab_presence(tab_id, stream)
        self.tick(self.server.tab_heartbeat_timeout - 1)
        self.server.schedule_shutdown.assert_not_called()
        self.tick(1)
        self.server.schedule_shutdown.assert_called_once()

    def test_processamento_em_andamento_termina_antes_de_encerrar(self):
        tab_id = uuid4()
        self.state.process = Mock()
        self.state.process.poll.return_value = None
        self.send_tab(tab_id, True)
        self.send_tab(tab_id, False)
        self.tick(self.server.tab_close_grace)
        self.server.schedule_shutdown.assert_not_called()
        self.state.status.assert_not_called()
        self.state.process.poll.return_value = 0
        self.tick(1)
        self.state.status.assert_called_once()
        self.server.schedule_shutdown.assert_called_once()

    def test_http_de_fechamento_da_aba_encerra_o_servidor(self):
        self.server.schedule_shutdown = lambda: revisao_web.Server.schedule_shutdown(self.server)
        worker = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        self.addCleanup(self.server.shutdown)
        tab_id = str(uuid4())
        for opened in (True, False):
            req = Request(
                f"http://127.0.0.1:{self.server.server_port}/api/aba",
                data=json.dumps({"id": tab_id, "aberta": opened}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(req, timeout=2) as response:
                self.assertEqual(json.load(response), {"ok": True})
        self.now += self.server.tab_close_grace
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.state.status.assert_called_once()

    def test_solicitacao_http_manual_preserva_operacao_e_depois_encerra(self):
        self.state.process = Mock()
        self.state.process.poll.return_value = None
        signalled = threading.Event()
        self.server.schedule_shutdown.side_effect = signalled.set
        worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(self.server.shutdown)
        req = Request(
            f"http://127.0.0.1:{self.server.server_port}/api/encerrar",
            data=b"{}", headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(req, timeout=2)
        self.assertEqual(error.exception.code, 400)
        self.server.schedule_shutdown.assert_not_called()
        self.state.process.poll.return_value = 0
        with urlopen(req, timeout=2) as response:
            self.assertEqual(json.load(response), {"ok": True})
        self.assertTrue(signalled.wait(timeout=2))
        self.server.schedule_shutdown.assert_called_once()


if __name__ == "__main__":
    unittest.main()
