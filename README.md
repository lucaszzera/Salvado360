# Salvado360

Plataforma web demonstrativa para gestão de salvados de sinistros de seguradoras.

O projeto acompanha o fluxo desde o cadastro do sinistro e a avaliação dos danos até a classificação do veículo como **Perda Total (PT)**, a criação do processo de salvado e a análise documental.

> **Projeto de portfólio:** utilize exclusivamente dados e documentos fictícios. O sistema não consulta órgãos de trânsito, bases financeiras ou judiciais e não determina a liberação jurídica de uma transferência.

## Funcionalidades

- Cadastro de sinistros e dados do veículo.
- Registro de avaliação técnica com resultado PT ou reparável.
- Criação automática do processo de salvado para veículos classificados como PT.
- Ficha individual com responsável, datas e histórico.
- Checklist documental configurável por processo.
- Controle de recebimento, análise, validação e correção de documentos.
- Upload, visualização e download de anexos em PDF, JPG/JPEG e PNG.
- Histórico de anexos e movimentações do processo.
- Dashboard com indicadores e exportação de listagens.

As restrições administrativas, judiciais, financeiras ou de outra natureza não são cadastradas no protótipo. Elas podem impedir ou atrasar a transferência para a seguradora e devem ser verificadas por procedimentos externos aplicáveis.

## Tecnologias

- Python
- Streamlit
- MySQL 8.0+
- Pandas
- mysql-connector-python
- python-dotenv

## Instalação no Windows

Clone o repositório ou baixe os arquivos. Na pasta do projeto, execute:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copie `.env.example` para `.env` e preencha as credenciais locais do MySQL:

```powershell
Copy-Item .env.example .env
```

Execute `salvado360_v3.sql` no MySQL Workbench para criar o banco e as tabelas. Em seguida, inicie a aplicação:

```powershell
streamlit run app.py
```

## Migrações do banco

- Instalação nova: execute `salvado360_v3.sql`.
- Banco da versão 0.2: faça backup e execute `migracao_v2_para_v3.sql`.
- Banco da versão 0.1: execute `migracao_v1_para_v2.sql` e, depois, `migracao_v2_para_v3.sql`.

## Anexos documentais

- Formatos aceitos: PDF, PNG e JPG/JPEG.
- Limite padrão: 10 MB por arquivo (configurável por `MAX_UPLOAD_MB`).
- Os metadados são armazenados no MySQL; os arquivos ficam na pasta local definida por `UPLOAD_DIR`.
- A pasta de anexos e o banco devem ser incluídos juntos na rotina de backup.
- Não publique a pasta `uploads/` nem documentos reais.

## Testes

Execute:

```powershell
python -m unittest discover -s tests -v
```

## Estrutura

- `app.py`: interface Streamlit.
- `services.py`: regras de negócio e operações transacionais.
- `database.py`: conexão e consultas MySQL.
- `attachment_storage.py`: validação e armazenamento de anexos.
- `salvado360_v1.sql`, `salvado360_v2.sql`, `salvado360_v3.sql`: esquemas do banco.
- `migracao_v1_para_v2.sql`, `migracao_v2_para_v3.sql`: migrações.
- `tests/`: testes automatizados.
- `CHANGELOG.md`: histórico de versões.

## Segurança e limitações

- Configure credenciais somente no arquivo local `.env`; nunca publique esse arquivo.
- O protótipo ainda não possui autenticação, perfis de acesso, antivírus ou criptografia em repouso.
- A validação de assinatura de arquivo é uma proteção básica e não substitui antivírus ou análise de conteúdo.
- Antes de qualquer uso operacional, são necessários controles de acesso, política de retenção, backups, trilha de auditoria reforçada e revisão de segurança e das regras de negócio.
- Utilize somente dados e documentos fictícios em testes e demonstrações.

Versão atual: **0.3 — Anexos documentais**.
