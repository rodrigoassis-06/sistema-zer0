# Guia de Implantação para Novos Clientes (VPS Hostinger + Supabase + Evolution API + Gemini Flash)

Este repositório já vem 100% preparado para clonar e subir em produção para um novo cliente em menos de 10 minutos.

## 1. Clonar o Sistema Zero para o cliente
```bash
git clone https://github.com/rodrigoassis-06/sistema-zer0.git cliente-nome
cd cliente-nome
cp .env.production.example .env
```

## 2. Preencher o `.env` do cliente
Edite o arquivo `.env` preenchendo:
- `DATABASE_URL`: string **Session Pooler** do projeto Supabase do cliente.
- `SECRET_KEY` e `AGENT_WEBHOOK_SECRET`: chaves aleatórias fortes.
- `GEMINI_API_KEY`: chave do Google AI Studio (`gemini-2.5-flash`).
- `EVOLUTION_API_KEY` e `EVOLUTION_INSTANCE`: nome da instância WhatsApp do cliente (ex: `dono-clinica`).
- Deixe `PRODUCTION=1`, `ENABLE_DEMO_SEED=0` e `ALLOW_PUBLIC_REGISTER=0` para ambiente fechado do cliente.

## 3. Subir na VPS Hostinger (Docker Compose)
```bash
docker compose -f docker-compose.vps.yml up -d --build
```
Isso sobe automaticamente:
- **Sistema Zero** na porta `8000` (2 workers Uvicorn + GZip + Security Headers + criação automática das tabelas no Supabase)
- **Evolution API v2** na porta `8080`, já apontando o webhook global para `http://sistema-zero:8000/api/v1/agent/webhook/evolution`.

## 4. Conectar o WhatsApp do Dono
1. Crie a instância `EVOLUTION_INSTANCE` na Evolution API e escaneie o **QR Code** com o celular do número do agente.
2. Entre no painel do sistema como **Admin** → aba **Agente** → cadastre o número de WhatsApp pessoal do **Dono** na lista branca.
3. Pronto! O dono já pode mandar mensagens em linguagem natural (*"quanto faturei esse mês?"*, *"lança 180 de energia no pix"*, *"quem está na agenda amanhã?"*).

## 5. Domínio + HTTPS (Nginx / Caddy / Coolify)
Aponte o domínio do cliente (ex: `app.cliente.com.br`) para a porta `8000` com SSL automático via Caddy, Nginx+Certbot ou Coolify na própria VPS Hostinger.
