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

## Código-fonte

A distribuição completa da versão 0.3, incluindo a aplicação, módulos Python, scripts SQL, migrações, testes e documentação, está disponível no arquivo:

**[Salvado360_v0.3.zip](./releases/Salvado360_v0.3.zip)**

Após baixar e extrair o arquivo, consulte o README.md incluído no projeto para as instruções detalhadas de instalação e execução.

## Instalação resumida

1. Instale Python 3.10+ e MySQL 8.0+.
2. Extraia o pacote do projeto.
3. Crie e ative um ambiente virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Copie `.env.example` para `.env` e configure a conexão com o MySQL.
5. Execute `salvado360_v3.sql` no MySQL Workbench.
6. Inicie a aplicação:

```powershell
streamlit run app.py
```

## Segurança e limitações

- Não publique o arquivo `.env`, senhas ou documentos reais.
- Anexos são armazenados localmente; a pasta de uploads deve ficar fora do Git.
- O protótipo ainda não possui autenticação, perfis de acesso, antivírus ou criptografia em repouso.
- Antes de qualquer uso operacional, são necessários controles de acesso, backups, política de retenção e revisão de segurança e de regras de negócio.

## Testes

Na pasta do projeto, execute:

```powershell
python -m unittest discover -s tests -v
```

Versão atual: **0.3 — Anexos documentais**.
