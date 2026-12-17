# ArchiveLab

**Uma biblioteca digital local para organizar, indexar, pesquisar e ler coleções de PDFs sem serviços externos.**

Esta edição experimental usa Python local, SQLite FTS5, HTML/CSS/JavaScript sem frameworks e o leitor PDF nativo do navegador. A coleção incluída é uma demonstração original e sintética, com registros técnicos fictícios.

## Requisitos

- Windows 10/11 para o launcher `.bat`; Python 3.10 ou mais recente.
- `pypdf==7.2.0` para criar ou reconstruir o índice.
- Navegador atual com leitor PDF nativo.

## Executar a demonstração

1. Instale Python 3.10+.
2. Na pasta do projeto, execute `py -3 -m pip install -r requirements.txt`.
3. Execute `Start_ArchiveLab.bat` ou `py -3 archivelab/server.py`.
4. Abra `http://127.0.0.1:8765/` se o navegador não abrir automaticamente.

O servidor escuta somente em `127.0.0.1` e não expõe os documentos à rede local.

## Usar uma coleção própria

Coloque PDFs em uma pasta de coleção, opcionalmente organizados em subpastas. Para personalizar os metadados, crie ao lado do PDF um arquivo `nome-do-arquivo.metadata.json`. Os campos suportados incluem `title`, `category`, `author`, `date`, `revision`, `keywords`, `description` e um objeto `metadata` adicional.

```powershell
py -3 scripts/rebuild_index.py --collection-root "C:\caminho\para\sua\colecao"
```

O indexador extrai texto página por página. OCR para PDFs que contêm apenas imagens não está incluído. Consulte [docs/COLLECTIONS.md](docs/COLLECTIONS.md) para detalhes. Não adicione coleções privadas a repositórios públicos.

## Pesquisa e leitura

A pesquisa usa SQLite FTS5 e oferece busca por termos, expressão exata e categoria. O leitor abre o PDF original pelo navegador. Favoritos, marcadores e posição de leitura ficam em `state/`, separados dos arquivos da coleção.

## Demonstração estática

`docs/` contém uma prévia independente com dados sintéticos, PDFs de demonstração e busca simples no navegador. Ela não executa o backend Python, SQLite FTS5, importação nem reconstrução de índices. O aplicativo completo exige execução local.

## Testes

```powershell
py -3 -m pip install -r requirements-dev.txt
py -3 tests/run_tests.py
```

Para as capturas Chromium, instale também `requirements-browser.txt`, um Chromium compatível e execute o aplicativo local. Veja o README em inglês para detalhes e estrutura de pastas.

## Histórico do projeto

- **Publicação:** repositório criado em 2026-12-06.
- **Linha de origem:** As datas originais de desenvolvimento não foram verificadas; a data de criação do repositório é a única data verificada.
- **Último push verificado:** 2026-12-15. Estado: experimental (P0.1).
- **Desenvolvimento e uso de IA:** A maior parte do código foi gerada com assistentes de IA (incluindo Codex, ChatGPT e Claude) sob a direção do autor; algumas partes foram escritas pelo autor. Não se reivindica autoria linha a linha. Contribuição do autor: requisitos, direção técnica, conhecimento do domínio, testes, avaliação de qualidade, integração e decisões.

## Licença e segurança

O código próprio está sob MIT. As dependências mantêm suas licenças; consulte [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Consulte [SECURITY.md](SECURITY.md) para o escopo de segurança.
