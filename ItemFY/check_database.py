"""Inicializa e verifica a estrutura SQLite e as três contas locais de acesso."""
from app import DATABASE_PATH, db_connect, initialize_database

REQUIRED_TABLES = {
    "usuario", "item", "correspondencia", "notificacao", "conversa", "mensagem",
    "entregador", "devolucao", "devolucao_evento", "perfil_empresa", "geocode_cache", "app_migration", "auth_throttle",
}
REQUIRED_COLUMNS = {
    "usuario": {"ID_USUARIO", "NOME", "TIPO_USUARIO", "CPF_CNPJ", "EMAIL", "SENHA", "SESSAO_VERSAO", "ACEITE_TERMOS_EM", "VERSAO_TERMOS", "CONSENTIMENTO_EMAIL", "CONSENTIMENTO_EMAIL_EM"},
    "item": {"ID_ITEM", "ID_USUARIO", "NOME", "TIPO", "STATUS"},
    "perfil_empresa": {"ID_USUARIO", "RAZAO_SOCIAL", "NOME_FANTASIA", "RESPONSAVEL_NOME", "ATIVIDADE"},
    "entregador": {"ID_ENTREGADOR", "ID_USUARIO", "DATA_NASCIMENTO", "CNH_CATEGORIA", "CNH_VALIDADE", "MOTO_MARCA", "MOTO_MODELO", "PLACA", "STATUS_VERIFICACAO"},
    "devolucao": {"ID_DEVOLUCAO", "ID_MATCH", "ID_SOLICITANTE", "MODO", "STATUS", "PAGAMENTO_METODO", "PAGAMENTO_STATUS", "LOCAL_COLETA", "LOCAL_DESTINO", "REFERENCIA_COLETA", "REFERENCIA_DESTINO", "LAT_COLETA", "LON_COLETA", "LAT_DESTINO", "LON_DESTINO", "ENTREGADOR_NOME", "ENTREGADOR_TELEFONE", "ENTREGADOR_FOTO", "ENTREGADOR_PLACA", "ENTREGADOR_MOTO_MARCA", "ENTREGADOR_MOTO_MODELO", "ENTREGADOR_ACEITO_EM", "PIN_RETIRADA_FALHAS", "PIN_RETIRADA_BLOQUEADO_ATE", "PIN_COLETA_FALHAS", "PIN_COLETA_BLOQUEADO_ATE", "PIN_ENTREGA_FALHAS", "PIN_ENTREGA_BLOQUEADO_ATE"},
    "geocode_cache": {"CACHE_KEY", "RESULTADO", "DATA_CRIACAO"},
    "auth_throttle": {"KEY_HASH", "FAILURES", "WINDOW_STARTED_AT", "BLOCKED_UNTIL", "UPDATED_AT"},
}

try:
    initialize_database()
    connection = db_connect()
    try:
        cursor = connection.cursor()
        version = cursor.execute("SELECT sqlite_version() AS version").fetchone()["version"]
        tables = {row["name"] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        missing_tables = sorted(REQUIRED_TABLES - tables)
        if missing_tables:
            raise RuntimeError("Tabelas ausentes: " + ", ".join(missing_tables))
        for table, required in REQUIRED_COLUMNS.items():
            existing = {column["name"] for column in cursor.execute(f"PRAGMA table_info('{table}')").fetchall()}
            missing = sorted(required - existing)
            if missing:
                raise RuntimeError(f"Tabela {table}: campos ausentes: " + ", ".join(missing))
        violations = cursor.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"Há {len(violations)} referência(s) inválida(s) no banco.")
        counts = {table: cursor.execute(f"SELECT COUNT(*) AS total FROM {table}").fetchone()["total"] for table in sorted(REQUIRED_TABLES)}
        print(f"SQLite {version}: OK")
        print("Estrutura, migrações e chaves estrangeiras: OK")
        demo_accounts = cursor.execute(
            "SELECT EMAIL FROM usuario WHERE EMAIL IN (?, ?, ?) ORDER BY EMAIL",
            ("empresa@itemfy.test", "entregador@itemfy.test", "usuario@itemfy.test"),
        ).fetchall()
        demo_company_count = cursor.execute(
            "SELECT COUNT(*) AS total FROM perfil_empresa WHERE ID_USUARIO = "
            "(SELECT ID_USUARIO FROM usuario WHERE EMAIL = 'empresa@itemfy.test')"
        ).fetchone()["total"]
        demo_courier_count = cursor.execute(
            "SELECT COUNT(*) AS total FROM entregador e JOIN usuario u ON u.ID_USUARIO = e.ID_USUARIO "
            "WHERE u.EMAIL = 'entregador@itemfy.test' AND e.STATUS_VERIFICACAO = 'APROVADO'"
        ).fetchone()["total"]
        print(f"Contas de acesso prontas: {len(demo_accounts)}/3")
        print(f"Perfil empresarial: {demo_company_count}/1 | Perfil entregador aprovado: {demo_courier_count}/1")
        print("Itens, correspondências, conversas e pedidos existentes foram preservados e não bloqueiam a inicialização.")
        if len(demo_accounts) != 3 or demo_company_count != 1 or demo_courier_count != 1:
            raise RuntimeError("As três contas de acesso não foram preparadas corretamente.")
        print("Contagem: " + ", ".join(f"{table}={count}" for table, count in counts.items()))
        print(f"Banco: {DATABASE_PATH}")
    finally:
        connection.close()
except Exception as exc:
    print(f"Falha na verificação do SQLite: {exc}")
    raise SystemExit(1)
