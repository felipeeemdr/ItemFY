from __future__ import annotations

import ast
import re
import sqlite3
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FormAuditParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.current = {"method": attrs.get("method", "get").lower(), "csrf": False}
        elif tag == "input" and self.current is not None and attrs.get("name") == "csrf_token":
            self.current["csrf"] = True

    def handle_endtag(self, tag):
        if tag == "form" and self.current is not None:
            self.forms.append(self.current)
            self.current = None


class ItemFYReleaseChecks(unittest.TestCase):
    def test_python_sources_compile(self):
        for path in (ROOT / "app.py", ROOT / "check_database.py", ROOT / "manage_couriers.py"):
            compile(path.read_text(encoding="utf-8"), str(path), "exec")

    def test_sqlite_schema_creates_core_tables(self):
        connection = sqlite3.connect(":memory:")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript((ROOT / "schema_itemfy.sql").read_text(encoding="utf-8"))
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {
            "usuario", "item", "correspondencia", "conversa", "mensagem", "notificacao",
            "entregador", "devolucao", "devolucao_evento", "perfil_empresa", "auth_throttle",
        }
        self.assertTrue(expected.issubset(tables))
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        self.assertEqual([], violations)
        connection.close()

    def test_one_active_delivery_per_courier_is_database_enforced(self):
        connection = sqlite3.connect(":memory:")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript((ROOT / "schema_itemfy.sql").read_text(encoding="utf-8"))
        connection.execute("INSERT INTO usuario (NOME,TIPO_USUARIO,CPF_CNPJ,ENDERECO,EMAIL,SENHA,TELEFONE) VALUES ('Pessoa','USUARIO','111','Rua','u@x.test','x','1')")
        connection.execute("INSERT INTO usuario (NOME,TIPO_USUARIO,CPF_CNPJ,ENDERECO,EMAIL,SENHA,TELEFONE) VALUES ('Empresa','EMPRESA','222','Rua','e@x.test','x','2')")
        connection.execute("INSERT INTO usuario (NOME,TIPO_USUARIO,CPF_CNPJ,ENDERECO,EMAIL,SENHA,TELEFONE) VALUES ('Motoboy','USUARIO','333','Rua','m@x.test','x','3')")
        connection.execute("INSERT INTO entregador (ID_USUARIO,DATA_NASCIMENTO,CNH_CATEGORIA,VEICULO,PLACA,STATUS_VERIFICACAO) VALUES (3,'1990-01-01','AB','Moto','ABC1D23','APROVADO')")
        for item_id, user_id, name, kind in [
            (1, 1, "Perdido 1", "PERDIDO"), (2, 2, "Achado 1", "ACHADO"),
            (3, 1, "Perdido 2", "PERDIDO"), (4, 2, "Achado 2", "ACHADO"),
        ]:
            connection.execute("INSERT INTO item (ID_ITEM,ID_USUARIO,NOME,TIPO,DESCRICAO) VALUES (?,?,?,?,?)", (item_id,user_id,name,kind,"Descrição"))
        for match_id, lost_id, found_id in [(1,1,2),(2,3,4)]:
            connection.execute("INSERT INTO correspondencia (ID_MATCH,ID_ITEM_PERDIDO,ID_ITEM_ACHADO,ID_USUARIO,ID_EMPRESA,PONTUACAO) VALUES (?,?,?,?,?,80)", (match_id,lost_id,found_id,1,2))
            connection.execute("INSERT INTO devolucao (ID_MATCH,ID_SOLICITANTE,MODO,STATUS) VALUES (?,1,'ENTREGA','PROCURANDO')", (match_id,))
        connection.execute("UPDATE devolucao SET ID_ENTREGADOR=1, STATUS='ACEITA' WHERE ID_DEVOLUCAO=1")
        with self.assertRaises(sqlite3.IntegrityError):
            connection.execute("UPDATE devolucao SET ID_ENTREGADOR=1, STATUS='ACEITA' WHERE ID_DEVOLUCAO=2")
        connection.execute("UPDATE devolucao SET STATUS='ENTREGUE' WHERE ID_DEVOLUCAO=1")
        connection.execute("UPDATE devolucao SET ID_ENTREGADOR=1, STATUS='ACEITA' WHERE ID_DEVOLUCAO=2")
        connection.close()

    def test_every_post_form_has_csrf_input(self):
        failures = []
        for path in (ROOT / "templates").glob("*.html"):
            parser = FormAuditParser()
            parser.feed(path.read_text(encoding="utf-8"))
            for form in parser.forms:
                if form["method"] == "post" and not form["csrf"]:
                    failures.append(path.name)
        self.assertEqual([], failures)

    def test_template_url_for_targets_exist(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        endpoints = {"static"}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(
                    isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and isinstance(dec.func.value, ast.Name)
                    and dec.func.value.id == "app"
                    and dec.func.attr in {"get", "post", "route"}
                    for dec in node.decorator_list
                ):
                    endpoints.add(node.name)
        targets = set()
        for path in (ROOT / "templates").glob("*.html"):
            targets.update(re.findall(r"url_for\(['\"]([^'\"]+)", path.read_text(encoding="utf-8")))
        self.assertEqual([], sorted(targets - endpoints))

    def test_item_uploads_are_not_public_static_assets(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('ITEM_DIR = ROOT / "private_uploads" / "items"', source)
        self.assertIn('@app.get("/media/item/<path:filename>")', source)
        self.assertIn('def item_photo(filename: str):', source)
        self.assertIn('filename=item.FOTO.split', (ROOT / "templates" / "inicio.html").read_text(encoding="utf-8"))

    def test_security_controls_are_wired(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        for marker in [
            "register_login_failure", "verify_pin_with_throttle", "SESSAO_VERSAO",
            "Content-Security-Policy", "trg_one_active_delivery_update", "keep_couriers_in_their_portal",
        ]:
            self.assertIn(marker, source)

    def test_database_checker_allows_manual_records(self):
        source = (ROOT / "check_database.py").read_text(encoding="utf-8")
        self.assertNotIn("demo_item_count", source)
        self.assertNotIn("demo_match_count", source)
        self.assertIn("foram preservados e não bloqueiam a inicialização", source)


    def test_password_policy_is_consistent_for_registration_and_change(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        route_start = app_source.index('def change_password():')
        route_end = app_source.index('@app.', route_start)
        route = app_source[route_start:route_end]
        self.assertIn("validate_strong_password(new, confirm)", route)
        template = (ROOT / "templates" / "seguranca.html").read_text(encoding="utf-8")
        self.assertIn('data-requirement="symbol"', template)
        self.assertIn('(?=.*[^A-Za-z0-9])', template)
        script = (ROOT / "static" / "script.js").read_text(encoding="utf-8")
        self.assertIn("symbol: /[^A-Za-z0-9]/.test(value)", script)

    def test_login_throttle_covers_account_and_source(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("def login_ip_throttle_key", source)
        self.assertIn("threshold=5", source)
        self.assertIn("threshold=30", source)
        self.assertIn("_DUMMY_PASSWORD_HASH", source)
        self.assertIn("login_key_is_blocked(cursor, account_throttle_key, now)", source)
        self.assertIn("login_key_is_blocked(cursor, source_throttle_key, now)", source)

    def test_settings_have_one_save_action_and_no_redundant_theme_helper(self):
        source = (ROOT / "templates" / "configuracoes.html").read_text(encoding="utf-8")
        self.assertEqual(1, source.count("Salvar alterações"))
        self.assertEqual(1, source.count('action="{{ url_for(\'save_all_settings\') }}"'))
        self.assertNotIn("data-theme-label", source)
        self.assertIn("data-theme-switch", source)

    def test_redundant_vibe_coded_subtitles_removed_from_key_pages(self):
        targets = {
            "inicio.html": ["Veja o que está acontecendo com seus registros", "Possíveis relações identificadas", "Contatos liberados por match"],
            "cadastrar_item.html": ["Quanto mais precisas forem as informações", "Contexto da perda ou do encontro"],
            "conversas.html": ["Fale com a outra parte quando o ItemFY liberar o contato"],
            "matches.html": ["Comparações entre itens perdidos e encontrados"],
            "notificacoes.html": ["Atualizações sobre correspondências e mensagens"],
        }
        for filename, phrases in targets.items():
            source = (ROOT / "templates" / filename).read_text(encoding="utf-8")
            for phrase in phrases:
                self.assertNotIn(phrase, source, f"Copy redundante em {filename}: {phrase}")

    def test_no_unsafe_template_or_dynamic_code_shortcuts(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertNotRegex(app_source, r"\beval\s*\(")
        self.assertNotRegex(app_source, r"\bexec\s*\(")
        for path in (ROOT / "templates").glob("*.html"):
            source = path.read_text(encoding="utf-8")
            self.assertNotIn("|safe", source, path.name)
            self.assertNotIn("Markup(", source, path.name)


    def test_courier_photo_is_not_written_before_registration_checks(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        start = source.index("def save_courier_registration():")
        end = source.index('@app.get("/painel")', start)
        route = source[start:end]
        personal_branch = route.split("if uid:", 1)[1].split("else:", 1)[0]
        anonymous_branch = route.split("else:", 1)[1]
        self.assertLess(personal_branch.index("if not validate_cpf(cpf_digits)"), personal_branch.index("photo_path = save_image"))
        self.assertLess(anonymous_branch.index("if cursor.fetchone():"), anonymous_branch.index("photo_path = save_image"))
        self.assertIn("if photo_path:\n            remove_upload(photo_path)", route)


    def test_terms_and_optional_email_consent_are_present_on_account_forms(self):
        registration = (ROOT / "templates" / "cadastrar_usuario.html").read_text(encoding="utf-8")
        courier = (ROOT / "templates" / "cadastrar_entregador.html").read_text(encoding="utf-8")
        for source in (registration, courier):
            self.assertIn('name="aceite_termos"', source)
            self.assertIn('name="consentimento_email"', source)
            self.assertIn("terms_of_service", source)
            self.assertIn("privacy_policy", source)
        self.assertIn('name="aceite_termos" value="on" required', registration)
        self.assertIn('name="consentimento_email" value="on"', registration)

    def test_terms_consent_is_persisted_and_marketing_email_is_separate(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('request.form.get("aceite_termos") != "on"', source)
        self.assertIn('request.form.get("consentimento_email") == "on"', source)
        self.assertIn("ACEITE_TERMOS_EM", source)
        self.assertIn("VERSAO_TERMOS", source)
        self.assertIn("CONSENTIMENTO_EMAIL_EM", source)
        self.assertIn('TERMS_VERSION = "2026-12-28-v1"', source)

    def test_legal_pages_have_registered_routes_and_real_templates(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/termos")', app_source)
        self.assertIn('@app.get("/privacidade")', app_source)
        self.assertTrue((ROOT / "templates" / "termos.html").is_file())
        self.assertTrue((ROOT / "templates" / "privacidade.html").is_file())

    def test_responsive_refinement_has_mobile_navigation_and_round_controls(self):
        css = (ROOT / "static" / "alignment-refinement.css").read_text(encoding="utf-8")
        index = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn(".home-mobile-menu", css)
        self.assertIn("@media (max-width: 760px)", css)
        self.assertIn("--radius-feature: 28px", css)
        self.assertIn('class="home-mobile-menu"', index)

    def test_migration_defaults_marketing_email_to_opt_out(self):
        connection = sqlite3.connect(":memory:")
        connection.executescript((ROOT / "schema_itemfy.sql").read_text(encoding="utf-8"))
        connection.execute("INSERT INTO usuario (NOME,TIPO_USUARIO,CPF_CNPJ,ENDERECO,EMAIL,SENHA,TELEFONE) VALUES ('Pessoa','USUARIO','111','Rua','u@x.test','x','1')")
        row = connection.execute("SELECT CONSENTIMENTO_EMAIL, ACEITE_TERMOS_EM, VERSAO_TERMOS FROM usuario WHERE EMAIL='u@x.test'").fetchone()
        self.assertEqual((0, None, None), row)
        connection.close()

    def test_no_new_fake_scenarios_are_seeded(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        start = source.index('access_seed = connection.execute(')
        end = source.index('connection.execute("UPDATE usuario SET NOME_EXIBICAO', start)
        block = source[start:end]
        for forbidden in ["INSERT INTO item", "INSERT INTO correspondencia", "INSERT INTO conversa", "INSERT INTO devolucao", "INSERT INTO mensagem"]:
            self.assertNotIn(forbidden, block)


if __name__ == "__main__":
    unittest.main()
