# Sistema Zero — Documentação Completa & Playbook Comercial

> **Versão da Base:** ERP Completo 360° + Piloto Automático + Agente IA do Dono  
> **Público-Alvo:** Empresas de Pequeno e Médio Porte (EPPs), Clínicas, Comércios, Construtoras e Prestadores de Serviços  
> **Arquitetura:** Web App responsivo (Desktop + Mobile) com Backend FastAPI, Banco PostgreSQL (Supabase), Docker/VPS dedicada, WhatsApp (Evolution API v2) e IA (Gemini 2.5 Flash).

---

## Parte 1 — Mapa Completo de Funcionalidades e Finalidades

O **Sistema Zero** é um ecossistema completo de gestão composto por **24 módulos integrados**, desenhado para eliminar planilhas paralelas, reduzir inadimplência, automatizar o pós-venda e colocar o controle da empresa na palma da mão do dono.

### 1. Inteligência, Visão Executiva e Metas
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Tela Iniciar (Painel Vivo)** | Cartões dinâmicos em tempo real com animações verticais de resumo, busca global (`Ctrl+K`), modo tela cheia, modo Claro Editorial e modo Escuro. | Em 5 segundos ao abrir o sistema, o dono vê faturamento, despesas, meta do mês, próximo atendimento, fila e alertas críticos. |
| **Dashboard Executivo** | Gráficos de receitas x despesas, projeção de fechamento mensal, ticket médio, taxa de ocupação e indicadores de performance. | Substitui relatórios manuais no Excel por decisões baseadas em números reais do dia. |
| **Metas do Mês** | Controle de meta financeira, meta de atendimentos e dias úteis com barra de progresso automática. | Mantém o dono e a equipe focados no objetivo diário de faturamento. |
| **Busca Global (`Ctrl+K`)** | Pesquisa instantânea em qualquer módulo, cliente, serviço, orçamento, OS, produto ou lançamento financeiro. | Economiza cliques e acelera o atendimento na recepção e no balcão. |

### 2. Rotina Diária, Agenda e Atendimento
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Agenda (Visão Mensal & Semanal)** | Calendário completo com alternância **Mês / Semana**, controle de conflito de horários, status e baixa integrada ao Financeiro. | Evita furos de agenda, encaixes duplicados e esquecimentos na operação diária. |
| **Bloqueio de Horários** | Bloqueia intervalos (almoço, reuniões) ou dias inteiros (feriados, folgas) tanto na agenda interna quanto no auto-agendamento online. | Impede que clientes ou recepcionistas marquem atendimentos em horários indisponíveis. |
| **Link Público de Auto-Agendamento (`/agendar`)** | Página exclusiva da empresa onde o cliente escolhe serviço, data e horário livre sem precisar mandar mensagem. | Atende clientes 24h por dia, reduz volume de mensagens repetitivas e já cadastra o cliente no banco. |
| **Lista de Espera Inteligente** | Quando um horário é cancelado, o sistema identifica automaticamente clientes aguardando encaixe. | Transforma cancelamentos de última hora em faturamento recuperado. |
| **Fila de Atendimento (Recepção)** | Controle de chegada, posição na fila, profissional atribuído e chamada em tempo real. | Organiza a recepção e reduz a sensação de espera do cliente presencial. |
| **Lembretes WhatsApp Anti-Falta** | Lista diária de confirmações pendentes com disparo rápido via WhatsApp. | Reduz drasticamente o índice de faltas (*no-show*) que gera prejuízo silencioso. |

### 3. Financeiro, Caixa, Recorrência e Contabilidade
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Financeiro (Contas a Pagar e Receber)** | Controle de receitas, despesas, vencimentos, formas de pagamento, filtro por período/categoria e recibo em 1 clique. | Garante previsibilidade de caixa e fim das "surpresas" no fim do mês. |
| **Caixa Diário (Abertura e Fechamento)** | Abertura com saldo inicial/troco, entradas, saídas, sangrias, suprimentos e conferência no fechamento do turno. | Dá controle rigoroso de dinheiro em espécie, PIX e maquininha no balcão. |
| **Contas & Mensalidades Recorrentes** | Cadastro único de despesas fixas (aluguel, internet) ou mensalidades de clientes com geração mensal automática. | Elimina o retrabalho de digitar as mesmas contas todo mês. |
| **Categorias & Centros de Custo** | Classificação estruturada de receitas e despesas por centro de custo. | Mostra exatamente onde o dinheiro está entrando e onde está vazando. |
| **Importação de Extrato Bancário (CSV)** | Importa movimentações do banco direto para o sistema para conciliação rápida. | Economiza horas de digitação manual e evita divergências entre banco e sistema. |
| **DRE Gerencial & Relatórios** | Demonstrativo de Resultado do Exercício com lucro líquido real, projeção e exportação `.csv`. | Revela a margem real de lucro da empresa, separando faturamento bruto de lucro líquido. |

### 4. Módulo Fiscal e Tributário
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Emissão Fiscal (NF-e / NFC-e / NFS-e)** | Perfil tributário (Simples Nacional, Lucro Presumido), emissão de notas de produto, varejo e serviço, cálculo tributário automático e pronto para integração Focus NFe. | Mantém a empresa em conformidade fiscal sem depender de sistemas paralelos. |
| **XML, DANFE PDF e Pacote do Contador (`.zip`)** | Gera XML individual, DANFE em PDF e exporta em 1 clique o pacote mensal completo de XMLs + resumo para o contador. | Elimina o caos de fim de mês procurando notas para enviar à contabilidade. |

### 5. Comercial, OS, Estoque e Compras
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Orçamentos & Propostas em PDF** | Criação de propostas comerciais profissionais em PDF com dados da empresa e aprovação em 1 clique (lançando direto no Financeiro). | Aumenta a taxa de conversão transmitindo profissionalismo e agilidade no fechamento. |
| **Ordem de Serviço (OS) com Assinatura Digital e PDF** | Abertura de OS com código sequencial, laudo técnico, peças utilizadas, **assinatura digital direto na tela (dedo ou mouse)** e PDF A4 com a assinatura embutida. | Dá segurança jurídica na entrega do serviço e elimina blocos de papel em oficinas, assistências, reformas e atendimentos técnicos. |
| **Pacotes & Controle de Sessões** | Controle de pacotes fechados (ex.: 10 sessões) com saldo restante e **baixa automática em cascata** ao concluir o atendimento. | Fideliza o cliente com pagamento antecipado sem perder o controle de quantas sessões restam. |
| **Estoque & Insumos + Curva ABC** | Controle de saldo, estoque mínimo com alerta automático no sino e relatório de **Curva ABC** (itens que mais geram giro/valor). | Evita perda de vendas por falta de produto e evita dinheiro parado em estoque encalhado. |
| **Importação de XML de NF-e de Fornecedor** | Lê o arquivo XML da nota do fornecedor e dá entrada automática no estoque + cadastro + contas a pagar. | Reduz em até 90% o tempo de entrada de mercadorias e zera erros de digitação. |
| **Ordens de Compra & Fornecedores** | Cadastro de fornecedores, emissão de pedidos de reposição em PDF e recebimento integrado ao estoque e financeiro. | Profissionaliza o setor de compras e permite comparar prazos e custos. |

### 6. Relacionamento, Retenção e Equipe
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Clientes & Ficha 360°** | Histórico unificado de cada cliente: agendamentos, orçamentos, pacotes, notas NPS e total já gasto. | Permite atendimento personalizado e identificação imediata dos clientes mais valiosos (VIPs). |
| **Pós-Venda, Retenção & NPS Público (`/avaliar`)** | Radar automático de clientes inativos (30+ dias) com retorno em 1 clique no WhatsApp + pesquisa de satisfação NPS pública. | Traz clientes antigos de volta sem gastar com anúncios e mede a qualidade da equipe. |
| **Equipe, Escala & Fechamento de Comissões PDF** | Cadastro de profissionais, controle de permissões (Admin vs. Operador), cálculo de comissões e folha de fechamento em PDF. | Transparência total no pagamento da equipe e proteção dos dados financeiros sensíveis. |

### 7. Automação 360° e Inteligência Artificial
| Módulo | O que faz | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Central de Automações (Piloto Automático 24h)** | Motor em segundo plano com **8 regras Liga/Desliga** editáveis (Resumo Matinal do Dono, Anti-Falta, Régua de Cobrança, Alerta de Estoque, Reativação de Inativos, Recorrentes Automáticas, Lembrete de Orçamentos e Pós-Atendimento em Cascata). | O sistema trabalha sozinho todos os dias: lembra, cobra, avisa e dá baixa sem ninguém precisar lembrar de apertar botão. |
| **Agente IA no WhatsApp (Exclusivo do Dono)** | Assistente conectado ao banco real (via Gemini 2.5 Flash + Evolution API) restrito aos números autorizados do dono. Responde perguntas como *"quanto faturei hoje?"*, *"quais contas vencem essa semana?"* e registra lançamentos por mensagem. | O dono gerencia a empresa de qualquer lugar pelo WhatsApp sem precisar abrir o computador. |

### 8. Governança, Segurança e Performance
| Diferencial | O que entrega | Finalidade prática para o cliente |
| :--- | :--- | :--- |
| **Auditoria & Backup LGPD (`.zip`)** | Log imutável de ações críticas (quem alterou, excluiu ou cancelou) + exportação completa da base em ZIP + troca de senha. | Proteção contra fraudes internas e conformidade com a LGPD. |
| **Segurança Blindada** | Rate limit contra força bruta no login, headers HTTP de segurança, isolamento multi-empresa, proteção contra XSS/SQL Injection e controle por perfil (RBAC). | Tranquilidade de que os dados financeiros e de clientes estão protegidos em padrão corporativo. |
| **Alta Performance** | Carregamento consolidado em 1 única requisição (`/bootstrap`) + compressão GZip (~19x mais rápido na abertura). | Sistema leve, ágil e fluido mesmo em internet móvel ou computadores simples. |

> **Nota Interna da Agência (Uso Exclusivo na Clonagem — Não Ofertado ao Cliente):**  
> A base do Sistema Zero possui chaves internas de configuração (`NICHE_PRESET` e `ENABLED_MODULES` em `backend/app/core/modules.py`) utilizadas **apenas internamente** na hora de clonar o repositório para um novo cliente. Isso acelera a entrega deixando visíveis apenas os módulos necessários para aquele projeto específico, sem precisar editar código manualmente.

---

## Parte 2 — Playbook Comercial e Gatilhos de Venda

Use esta estrutura durante reuniões, demonstrações e propostas. O objetivo não é "vender telas de software", mas **vender controle, tempo livre, recuperação de receita e tranquilidade**.

### 1. Os 6 Gatilhos de Valor Mais Fortes (Fale a Língua do Dono)

1. **Gatilho do Dinheiro Invisível (ROI Imediato)**
   > *"Quantos clientes faltam por mês na sua agenda ou somem depois do primeiro atendimento? Com o lembrete anti-falta e o radar de retenção automática, recuperar apenas 2 ou 3 clientes por mês já paga o sistema inteiro — e o resto é lucro líquido no seu bolso."*

2. **Gatilho do Dono Livre (Agente IA no WhatsApp)**
   > *"Você não precisa ficar preso no computador nem pedir relatório para ninguém. Você manda um áudio ou texto no WhatsApp do seu assistente exclusivo: 'Como está o caixa hoje?' ou 'Lança R\$ 450 de despesa com fornecedor X' — e ele responde na hora puxando direto do banco de dados real, só para o seu número."*

3. **Gatilho do Piloto Automático (Fim do Esquecimento)**
   > *"A maioria dos sistemas só guarda dado se alguém lembrar de preencher e consultar. O nosso tem uma Central de Automações rodando 24h: todo dia de manhã ele te manda o resumo do dia, cobra quem atrasou, avisa quando o estoque está acabando e dá baixa automática em pacotes."*

4. **Gatilho da Percepção de Alto Valor (Experiência do Cliente Final)**
   > *"Seu cliente recebe link próprio para agendar sozinho, recebe orçamento ou Ordem de Serviço em PDF profissional, assina digitalmente direto na tela do celular/tablet e ainda responde pesquisa de satisfação. Sua empresa passa imagem de empresa grande desde o primeiro contato."*

5. **Gatilho da Simplicidade Sob Medida (Zero Poluição Visual)**
   > *"Você não vai receber um sistema engessado cheio de telas e botões confusos que sua equipe nunca usa. Nós entregamos o sistema limpo, direto ao ponto e ajustado exatamente para a rotina da sua empresa — fácil de aprender desde o primeiro dia."*

6. **Gatilho da Propriedade e Segurança (Infraestrutura Dedicada)**
   > *"Seus dados ficam em servidor dedicado na nuvem, com backup completo em 1 clique, controle do que cada funcionário pode ver (operador não vê DRE nem lucro) e log de auditoria registrando quem mexeu em cada lançamento."*

---

### 2. Pitch Rápido por Nicho (Adapte em 30 Segundos)

* **Para Clínicas, Estética, Barbearias e Saúde:**
  * Foque em: **Agenda Mensal/Semanal + Bloqueio de Horários + Auto-Agendamento (`/agendar`) + Anti-Falta WhatsApp + Pacotes com Baixa Automática + Retenção de Inativos + Comissões em PDF**.
  * Frase-chave: *"Zera falta na agenda, controla automaticamente quantas sessões faltam em cada pacote e traz de volta cliente que sumiu há 30 dias."*

* **Para Comércios, Lojas e Distribuidoras:**
  * Foque em: **Caixa Diário + Importação de XML NF-e de Fornecedor + Estoque com Alerta & Curva ABC + Ordens de Compra + Emissão Fiscal + DRE Real**.
  * Frase-chave: *"Você joga o XML da nota do fornecedor e ele já alimenta o estoque e o contas a pagar. No fim do dia você fecha o caixa em 2 minutos e sabe exatamente qual produto mais dá dinheiro."*

* **Para Assistências Técnicas, Oficinas, Instaladores e Construtoras:**
  * Foque em: **Orçamentos em PDF + Ordem de Serviço (OS) com Assinatura Digital na Tela + Estoque/Compras + Financeiro por Centro de Custo + Fiscal**.
  * Frase-chave: *"Do orçamento em PDF até a Ordem de Serviço assinada pelo cliente na tela do celular, com lançamento automático no financeiro. Acaba o papel perdido e a dor de cabeça de provar o que foi entregue."*

---

### 3. Quebra de Objeções (Respostas Prontas)

| Objeção do Cliente | Como responder com segurança |
| :--- | :--- |
| **"Já uso planilhas / caderno e funciona."** | *"Planilha funciona até o momento em que você quer crescer sem trabalhar o dobro. A planilha não avisa quando o estoque vai acabar, não cobra cliente inadimplente, não bloqueia horário no link online e não te responde no WhatsApp quanto você lucrou hoje. O sistema devolve suas horas e evita vazamento de dinheiro."* |
| **"Está caro / preciso pensar no valor."** | *"Vamos fazer a conta juntos: quanto custa 1 furo na agenda, 1 conta esquecida com juros ou 1 orçamento que esfriou sem retorno? Se o sistema evitar 2 ou 3 perdas dessas por mês, ele sai de graça e ainda gera caixa. Além disso, ele substitui 3 ferramentas separadas (agenda, financeiro e fiscal/OS) em uma só."* |
| **"Minha equipe não vai se adaptar."** | *"Por isso o sistema tem uma interface limpa e visual: o funcionário vê apenas o que precisa para trabalhar, sem telas complicadas. Em menos de 1 hora de treinamento a equipe já opera com segurança, e os dados financeiros ficam protegidos só para você."* |
| **"Já tentei outro ERP e era muito engessado."** | *"ERPs de prateleira obrigam sua empresa a se adaptar ao software. Como trabalhamos com base própria, nós entregamos sob medida para o seu fluxo — e o seu Agente IA já vem configurado com a linguagem e as regras do seu negócio."* |
| **"E se eu precisar dos meus dados ou cancelar?"** | *"Transparência total: o sistema tem botão de Backup LGPD em 1 clique que baixa toda a sua base organizada em planilhas. Você nunca fica refém."* |

---

### 4. Roteiro de Demonstração que Fecha Venda (10 Minutos)

1. **Minutos 0–2 (Impacto Visual):** Abra a Tela Iniciar no modo Claro ou Escuro, mostre os números vivos atualizando em tempo real e aperte `Ctrl+K` para mostrar a velocidade.
2. **Minutos 2–5 (A Dor Principal do Cliente):** Vá direto nos **2 módulos que resolvem a maior dor dele** (ex.: Agenda Semanal + Link `/agendar` para clínica; OS com assinatura na tela para serviços; XML + Caixa + Fiscal para comércio).
3. **Minutos 5–8 (O Momento "Uau"):**
   * Abra a **Central de Automações** e mostre as chaves Liga/Desliga trabalhando no piloto automático.
   * Abra o **Agente WhatsApp do Dono** e digite `financeiro` ou `resumo` no simulador ao vivo para ele ver a IA consultando o banco real na hora.
4. **Minutos 8–10 (Segurança + Fechamento):** Mostre a **Ficha 360° do Cliente**, o **DRE** e o **Backup LGPD**, e feche perguntando: *"Qual dessas dores você quer eliminar primeiro já nesta semana: o controle financeiro/fiscal ou a automação da agenda e dos atendimentos?"*
