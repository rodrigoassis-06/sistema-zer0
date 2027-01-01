"""
Bateria automatizada de testes de segurança do Sistema Zero.
Valida: autenticação JWT, bloqueio de tokens adulterados, RBAC (ADMIN vs OPERATOR),
isolamento Multi-Tenant, proteção contra SQL Injection, Security Headers HTTP e Rate Limiting.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.api.v1.auth import _LOGIN_FAILURES

client = TestClient(app)


def _login(email: str, password: str):
    _LOGIN_FAILURES.clear()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login falhou para {email}: {res.status_code} {res.text}"
    return res.json()["access_token"]


def test_security_headers_present():
    res = client.get("/")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_unauthenticated_access_blocked():
    protected_paths = [
        "/api/v1/auth/me",
        "/api/v1/customers/",
        "/api/v1/financial/transactions",
        "/api/v1/operations/quotes",
        "/api/v1/operations/inventory",
    ]
    for path in protected_paths:
        res = client.get(path)
        assert res.status_code == 401, f"{path} deveria exigir token (401), retornou {res.status_code}"


def test_forged_jwt_rejected():
    fake_headers = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJBRE1JTiJ9.invalid"}
    res = client.get("/api/v1/auth/me", headers=fake_headers)
    assert res.status_code == 401


def test_rbac_operator_cannot_access_admin_endpoints():
    op_token = _login("operador@demo.com", "admin123")
    headers = {"Authorization": f"Bearer {op_token}"}

    # Operador PODE acessar fila e estoque
    assert client.get("/api/v1/operations/queue", headers=headers).status_code == 200
    assert client.get("/api/v1/operations/inventory", headers=headers).status_code == 200

    # Operador NÃO PODE acessar financeiro nem gestão de usuários
    assert client.get("/api/v1/financial/transactions", headers=headers).status_code == 403
    assert client.get("/api/v1/auth/users", headers=headers).status_code == 403


def test_multitenant_isolation():
    # Cria 2 empresas isoladas e verifica que Tenant B nunca vê dados do Tenant A
    uid = uuid.uuid4().hex[:8]
    r_a = client.post("/api/v1/auth/register", json={
        "company_name": f"Empresa A {uid}",
        "admin_name": "Admin A",
        "email": f"admin_a_{uid}@example.com",
        "password": "StrongPassword123",
    })
    assert r_a.status_code == 201
    tok_a = r_a.json()["access_token"]

    r_b = client.post("/api/v1/auth/register", json={
        "company_name": f"Empresa B {uid}",
        "admin_name": "Admin B",
        "email": f"admin_b_{uid}@example.com",
        "password": "StrongPassword123",
    })
    assert r_b.status_code == 201
    tok_b = r_b.json()["access_token"]

    # Tenant A cria item de estoque confidencial
    inv_a = client.post(
        "/api/v1/operations/inventory",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": f"Segredo_{uid}", "quantity": 10, "min_quantity": 2},
    )
    assert inv_a.status_code == 201
    item_id = inv_a.json()["id"]

    # Tenant B lista estoque e NÃO vê o item do Tenant A
    list_b = client.get("/api/v1/operations/inventory", headers={"Authorization": f"Bearer {tok_b}"})
    assert list_b.status_code == 200
    assert all(i["id"] != item_id for i in list_b.json())

    # Tenant B tenta deletar item do Tenant A → 404
    del_b = client.delete(f"/api/v1/operations/inventory/{item_id}", headers={"Authorization": f"Bearer {tok_b}"})
    assert del_b.status_code == 404


def test_sql_injection_payload_rejected_safely():
    _LOGIN_FAILURES.clear()
    res = client.post("/api/v1/auth/login", json={
        "email": "admin@demo.com' OR '1'='1",
        "password": "' OR '1'='1",
    })
    assert res.status_code in (401, 422)


def test_login_rate_limiting_blocks_brute_force():
    _LOGIN_FAILURES.clear()
    target_email = f"brute_{uuid.uuid4().hex[:6]}@example.com"
    for _ in range(8):
        r = client.post("/api/v1/auth/login", json={"email": target_email, "password": "wrong"})
        assert r.status_code == 401
    # 9ª tentativa na janela de 60s deve ser bloqueada com 429
    r_blocked = client.post("/api/v1/auth/login", json={"email": target_email, "password": "wrong"})
    assert r_blocked.status_code == 429
    _LOGIN_FAILURES.clear()


def test_agent_owner_only_and_webhook_whitelist():
    # 1. OPERATOR não pode acessar painel nem simulador do Agente do Dono
    op_token = _login("operador@demo.com", "admin123")
    op_headers = {"Authorization": f"Bearer {op_token}"}
    assert client.get("/api/v1/agent/phones", headers=op_headers).status_code == 403
    assert client.post("/api/v1/agent/simulate", headers=op_headers, json={"text": "financeiro"}).status_code == 403

    # 2. Número desconhecido no webhook é bloqueado com 403 (zero vazamento)
    r_unauth = client.post("/api/v1/agent/webhook", json={"phone": "11900001111", "text": "financeiro"})
    assert r_unauth.status_code == 403

    # 3. ADMIN cadastra número autorizado -> webhook aceita e responde consulta real -> limpa número
    adm_token = _login("admin@demo.com", "admin123")
    adm_headers = {"Authorization": f"Bearer {adm_token}"}
    r_add = client.post("/api/v1/agent/phones", headers=adm_headers, json={"label": "Teste Dono", "phone": "11988880001"})
    assert r_add.status_code == 201
    phone_id = r_add.json()["id"]

    r_ok = client.post("/api/v1/agent/webhook", json={"phone": "11988880001", "text": "quanto faturei?"})
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["authorized"] is True
    assert body["action"] == "consultar_financeiro"
    assert "Resumo Financeiro" in body["reply"]

    # 4. Webhook nativo da Evolution API (messages.upsert) aceita dono e ignora número desconhecido
    evo_payload = {
        "event": "messages.upsert",
        "data": {
            "key": {"remoteJid": "5511988880001@s.whatsapp.net", "fromMe": False},
            "message": {"conversation": "estoque baixo"},
        },
    }
    r_evo = client.post("/api/v1/agent/webhook/evolution", json=evo_payload)
    assert r_evo.status_code == 200 and r_evo.json()["authorized"] is True and r_evo.json()["action"] == "consultar_estoque_baixo"

    evo_unknown = {
        "event": "messages.upsert",
        "data": {
            "key": {"remoteJid": "5511900009999@s.whatsapp.net", "fromMe": False},
            "message": {"conversation": "financeiro"},
        },
    }
    r_evo_unauth = client.post("/api/v1/agent/webhook/evolution", json=evo_unknown)
    assert r_evo_unauth.status_code == 200 and r_evo_unauth.json()["authorized"] is False

    # Limpa número de teste
    assert client.delete(f"/api/v1/agent/phones/{phone_id}", headers=adm_headers).status_code == 204
