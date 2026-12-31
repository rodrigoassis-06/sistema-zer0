import sys
import os
from datetime import datetime, date, timedelta, time
from decimal import Decimal

# Ensure current directory is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import SessionLocal, engine, Base
import app.models
from app.core.security import get_password_hash
from app.models.tenant import Tenant
from app.models.user import User
from app.models.customer import Customer
from app.models.service import Service
from app.models.appointment import Appointment
from app.models.transaction import Transaction
from app.models.operations import (
    TeamMember,
    Supplier,
    QueueItem,
    MonthlyGoal,
    WhatsAppReminder,
    Quote,
    InventoryItem,
    RecurringEntry,
    ClientPackage,
)

def seed_database():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 1. Check or Create Tenant
        tenant = db.query(Tenant).filter(Tenant.slug == "demo-business").first()
        if not tenant:
            tenant = Tenant(
                name="Empresa Modelo Demo",
                slug="demo-business",
                document="12.345.678/0001-90",
                is_active=True
            )
            db.add(tenant)
            db.flush()
            print(f"[+] Tenant criado: {tenant.name} ({tenant.slug})")

        # 2. Check or Create Admin & Test Users
        users_to_seed = [
            ("admin@demo.com", "admin123", "Administrador Master", "ADMIN"),
            ("operador@demo.com", "admin123", "Recepção / Operador", "OPERATOR"),
            ("teste@demo.com", "admin123", "Usuário de Teste", "ADMIN"),
            ("teste@teste.com", "teste123", "Conta Teste", "ADMIN"),
        ]
        
        admin_user = None
        for email_addr, pwd, full_name, role_name in users_to_seed:
            clean_email = email_addr.lower()
            existing_u = db.query(User).filter(User.email == clean_email).first()
            if not existing_u:
                existing_u = User(
                    tenant_id=tenant.id,
                    name=full_name,
                    email=clean_email,
                    password_hash=get_password_hash(pwd),
                    role=role_name,
                    is_active=True
                )
                db.add(existing_u)
                db.flush()
                print(f"[+] Usuário criado: {clean_email} / senha: {pwd}")
            else:
                existing_u.password_hash = get_password_hash(pwd)
                existing_u.is_active = True
                db.flush()
            if clean_email == "admin@demo.com":
                admin_user = existing_u

        # 3. Services
        existing_services = db.query(Service).filter(Service.tenant_id == tenant.id).count()
        services_data = []
        if existing_services == 0:
            s1 = Service(
                tenant_id=tenant.id,
                name="Consultoria / Atendimento Geral",
                description="Sessão de atendimento individual presencial ou remoto",
                duration_minutes=45,
                price=Decimal("150.00"),
                is_active=True
            )
            s2 = Service(
                tenant_id=tenant.id,
                name="Procedimento Especializado",
                description="Execução de serviço avançado",
                duration_minutes=60,
                price=Decimal("250.00"),
                is_active=True
            )
            db.add_all([s1, s2])
            db.flush()
            services_data = [s1, s2]
            print(f"[+] Serviços cadastrados: {len(services_data)}")
        else:
            services_data = db.query(Service).filter(Service.tenant_id == tenant.id).all()

        # 4. Customers
        existing_customers = db.query(Customer).filter(Customer.tenant_id == tenant.id).count()
        customers_data = []
        if existing_customers == 0:
            c1 = Customer(
                tenant_id=tenant.id,
                name="Carlos Eduardo Silva",
                phone="(11) 98765-4321",
                email="carlos.silva@email.com",
                document="123.456.789-00",
                notes="Cliente assíduo"
            )
            c2 = Customer(
                tenant_id=tenant.id,
                name="Mariana Souza Lima",
                phone="(11) 91234-5678",
                email="mariana.lima@email.com",
                document="987.654.321-11",
                notes="Prefere atendimento no período da tarde"
            )
            db.add_all([c1, c2])
            db.flush()
            customers_data = [c1, c2]
            print(f"[+] Clientes cadastrados: {len(customers_data)}")
        else:
            customers_data = db.query(Customer).filter(Customer.tenant_id == tenant.id).all()

        # 5. Appointments & Transactions
        existing_appts = db.query(Appointment).filter(Appointment.tenant_id == tenant.id).count()
        if existing_appts == 0 and services_data and customers_data:
            today = date.today()
            # Appointment 1: Today at 14:00
            start1 = datetime.combine(today, time(14, 0))
            end1 = start1 + timedelta(minutes=services_data[0].duration_minutes)
            appt1 = Appointment(
                tenant_id=tenant.id,
                customer_id=customers_data[0].id,
                service_id=services_data[0].id,
                professional_id=admin_user.id,
                start_time=start1,
                end_time=end1,
                status="CONFIRMED",
                notes="Primeira sessão"
            )

            # Appointment 2: Today at 16:00
            start2 = datetime.combine(today, time(16, 0))
            end2 = start2 + timedelta(minutes=services_data[1].duration_minutes)
            appt2 = Appointment(
                tenant_id=tenant.id,
                customer_id=customers_data[1].id,
                service_id=services_data[1].id,
                professional_id=admin_user.id,
                start_time=start2,
                end_time=end2,
                status="PENDING",
                notes="Aguardando confirmação do cliente"
            )
            db.add_all([appt1, appt2])
            db.flush()
            print("[+] Agendamentos de exemplo criados")

        # 6. Sample Transactions (Financial)
        existing_trx = db.query(Transaction).filter(Transaction.tenant_id == tenant.id).count()
        if existing_trx == 0:
            today = date.today()
            t1 = Transaction(
                tenant_id=tenant.id,
                customer_id=customers_data[0].id if customers_data else None,
                type="INCOME",
                category="Serviços",
                amount=Decimal("150.00"),
                due_date=today,
                payment_date=today,
                status="PAID",
                payment_method="PIX",
                notes="Entrada referente a atendimento"
            )
            t2 = Transaction(
                tenant_id=tenant.id,
                type="EXPENSE",
                category="Infraestrutura",
                amount=Decimal("89.90"),
                due_date=today,
                payment_date=today,
                status="PAID",
                payment_method="DEBIT_CARD",
                notes="Hospedagem / Software"
            )
            t3 = Transaction(
                tenant_id=tenant.id,
                type="EXPENSE",
                category="Insumos",
                amount=Decimal("120.00"),
                due_date=today + timedelta(days=5),
                payment_date=None,
                status="PENDING",
                payment_method="BOLETO",
                notes="Material de expediente a pagar"
            )
            db.add_all([t1, t2, t3])
            db.flush()
            print("[+] Lançamentos financeiros de exemplo criados")

        # 7. Operações no Banco (Equipe, Fornecedores, Fila, Meta, WhatsApp)
        if db.query(TeamMember).filter(TeamMember.tenant_id == tenant.id).count() == 0:
            db.add_all([
                TeamMember(tenant_id=tenant.id, name="Carlos Eduardo Silva", role="Gerente", phone="(11) 98877-5544", email="carlos@sistema0.com", commission=45, services_count=22, commission_total=Decimal("1485.00"), status="ativo"),
                TeamMember(tenant_id=tenant.id, name="Mariana Souza Lima", role="Especialista", phone="(11) 97766-2211", email="mariana@sistema0.com", commission=40, services_count=16, commission_total=Decimal("640.00"), status="ativo"),
                TeamMember(tenant_id=tenant.id, name="Lucas Mendes Rocha", role="Administrador", phone="(21) 99654-3322", email="lucas@sistema0.com", commission=50, services_count=10, commission_total=Decimal("325.00"), status="ativo"),
            ])
            db.flush()

        if db.query(Supplier).filter(Supplier.tenant_id == tenant.id).count() == 0:
            db.add_all([
                Supplier(tenant_id=tenant.id, name="Distribuidora Central", category="Insumos Gerais", contact="Marcos Silva", phone="(11) 98822-1100", payment_terms="Boleto 30d", status="ativo"),
                Supplier(tenant_id=tenant.id, name="Suprimentos Pro", category="Descartáveis & Higiene", contact="Renata Souza", phone="(11) 97711-2233", payment_terms="PIX à vista", status="ativo"),
                Supplier(tenant_id=tenant.id, name="Equipamentos Tech", category="Manutenção & Equipamentos", contact="Carlos Eduardo", phone="(11) 96600-4455", payment_terms="Boleto 15d", status="ativo"),
                Supplier(tenant_id=tenant.id, name="Embalagens Express", category="Embalagens e Sacolas", contact="Juliana Dias", phone="(11) 95544-3322", payment_terms="Cartão 2x", status="ativo"),
                Supplier(tenant_id=tenant.id, name="Gráfica MasterPrint", category="Material Gráfico", contact="Lucas Mendes", phone="(11) 94433-2211", payment_terms="PIX", status="ativo"),
            ])
            db.flush()

        if db.query(QueueItem).filter(QueueItem.tenant_id == tenant.id).count() == 0:
            db.add_all([
                QueueItem(tenant_id=tenant.id, position=1, customer="Carla Mendes", service="Atendimento Geral", staff="Mariana Lima", time="10:30", arrival="10:15", status="em_atendimento"),
                QueueItem(tenant_id=tenant.id, position=2, customer="Roberto Santos", service="Procedimento Especializado", staff="Carlos Eduardo", time="11:30", arrival="11:20", status="aguardando"),
            ])
            db.flush()

        if db.query(MonthlyGoal).filter(MonthlyGoal.tenant_id == tenant.id).count() == 0:
            db.add(MonthlyGoal(tenant_id=tenant.id, target_revenue=Decimal("25000.00"), target_appts=150, work_days=22))
            db.flush()

        if db.query(WhatsAppReminder).filter(WhatsAppReminder.tenant_id == tenant.id).count() == 0:
            db.add_all([
                WhatsAppReminder(tenant_id=tenant.id, customer="Carlos Eduardo Silva", phone="11987654321", service="Consultoria / Atendimento Geral", date_label="Hoje", time="14:00", status="pendente"),
                WhatsAppReminder(tenant_id=tenant.id, customer="Mariana Souza Lima", phone="11912345678", service="Procedimento Especializado", date_label="Hoje", time="16:00", status="pendente"),
                WhatsAppReminder(tenant_id=tenant.id, customer="Roberto Santos", phone="11966543210", service="Retorno Agendado", date_label="Amanhã", time="10:00", status="confirmado"),
            ])
            db.flush()

        # 8. Orçamentos e Estoque
        if db.query(Quote).filter(Quote.tenant_id == tenant.id).count() == 0:
            import json as _json
            today = date.today()
            db.add_all([
                Quote(
                    tenant_id=tenant.id,
                    code="ORC-001",
                    customer_name="Carlos Eduardo Silva",
                    customer_phone="(11) 98765-4321",
                    title="Pacote Mensal de Consultoria & Acompanhamento",
                    items_json=_json.dumps([
                        {"description": "Consultoria / Atendimento Geral (4 sessões)", "qty": 4, "unit_price": 150.0},
                        {"description": "Relatório Técnico Personalizado", "qty": 1, "unit_price": 250.0},
                    ], ensure_ascii=False),
                    discount=Decimal("50.00"),
                    total_amount=Decimal("800.00"),
                    valid_until=(today + timedelta(days=15)).isoformat(),
                    status="enviado",
                    notes="Pagamento via PIX ou cartão em até 2x sem juros.",
                ),
                Quote(
                    tenant_id=tenant.id,
                    code="ORC-002",
                    customer_name="Mariana Souza Lima",
                    customer_phone="(11) 91234-5678",
                    title="Procedimento Especializado Completo",
                    items_json=_json.dumps([
                        {"description": "Procedimento Especializado", "qty": 2, "unit_price": 250.0},
                    ], ensure_ascii=False),
                    discount=Decimal("0.00"),
                    total_amount=Decimal("500.00"),
                    valid_until=(today + timedelta(days=10)).isoformat(),
                    status="aprovado",
                    notes="Agendamento confirmado conforme disponibilidade.",
                ),
            ])
            db.flush()

        if db.query(InventoryItem).filter(InventoryItem.tenant_id == tenant.id).count() == 0:
            db.add_all([
                InventoryItem(tenant_id=tenant.id, name="Kit Descartável Padrão", sku="INS-001", category="Descartáveis", unit="cx", quantity=3, min_quantity=5, unit_cost=Decimal("42.50"), supplier_name="Suprimentos Pro"),
                InventoryItem(tenant_id=tenant.id, name="Papel Sulfite A4 (Resma)", sku="ESC-002", category="Escritório", unit="pct", quantity=2, min_quantity=4, unit_cost=Decimal("28.90"), supplier_name="Distribuidora Central"),
                InventoryItem(tenant_id=tenant.id, name="Álcool 70% Higienizador 1L", sku="HIG-003", category="Higiene", unit="un", quantity=14, min_quantity=5, unit_cost=Decimal("14.00"), supplier_name="Suprimentos Pro"),
                InventoryItem(tenant_id=tenant.id, name="Embalagem Personalizada M", sku="EMB-004", category="Embalagens", unit="pct", quantity=18, min_quantity=6, unit_cost=Decimal("35.00"), supplier_name="Embalagens Express"),
            ])
            db.flush()

        # 9. Recorrências e Pacotes / Sessões de Exemplo
        if db.query(RecurringEntry).filter(RecurringEntry.tenant_id == tenant.id).count() == 0:
            db.add_all([
                RecurringEntry(tenant_id=tenant.id, title="Plano Mensal VIP", type="INCOME", category="Mensalidades", customer_name="Carlos Eduardo Silva", amount=Decimal("450.00"), due_day=10, payment_method="PIX", status="ativo"),
                RecurringEntry(tenant_id=tenant.id, title="Aluguel da Sala Comercial", type="EXPENSE", category="Infraestrutura", customer_name="Imobiliária Central", amount=Decimal("1800.00"), due_day=5, payment_method="BOLETO", status="ativo"),
                RecurringEntry(tenant_id=tenant.id, title="Internet Fibra & Telefonia", type="EXPENSE", category="Infraestrutura", customer_name="Operadora Fibra", amount=Decimal("149.90"), due_day=15, payment_method="DEBITO", status="ativo"),
            ])
            db.flush()

        if db.query(ClientPackage).filter(ClientPackage.tenant_id == tenant.id).count() == 0:
            today = date.today()
            db.add_all([
                ClientPackage(tenant_id=tenant.id, customer_name="Carlos Eduardo Silva", service_name="Consultoria / Atendimento Geral", total_sessions=10, used_sessions=3, total_price=Decimal("1200.00"), expires_at=(today + timedelta(days=90)).isoformat(), status="ativo", notes="Pacote trimestral"),
                ClientPackage(tenant_id=tenant.id, customer_name="Mariana Souza Lima", service_name="Procedimento Especializado", total_sessions=6, used_sessions=2, total_price=Decimal("1350.00"), expires_at=(today + timedelta(days=60)).isoformat(), status="ativo", notes="Sessões quinzenais"),
            ])
            db.flush()

        db.commit()
        print("\n===> Seed concluído com sucesso!")
        print("Login Demo: admin@demo.com / Senha: admin123")

    except Exception as e:
        db.rollback()
        print(f"Erro no seed: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()

