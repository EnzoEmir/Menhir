# Menhir

[English](README.md) | **Português (Brasil)**

Menhir é um aplicativo desktop para criar o seu próprio mapa offline de uma cidade, para usar na tela e no papel.

> **Status:** em início de desenvolvimento. Ainda não há uma versão utilizável.

## Funcionalidades planejadas

- Baixar e processar os dados do OpenStreetMap de uma cidade. É a única etapa que precisa de internet.
- Navegar por um mapa interativo que funciona totalmente offline.
- Adicionar seus próprios lugares, com nome, ícone, cor e notas.
- Pesquisar hospitais, farmácias, supermercados e outros locais, e escolher quais manter.
- Imprimir um atlas de ruas em folhas A4.
- Exportar seus lugares para aplicativos de mapa no celular (KML e GPX).

O Menhir é feito para Windows 11 e Linux.

## Por que "Menhir"?

Um menir é uma pedra erguida por povos pré-históricos para marcar um lugar. É o marcador de mapa mais antigo e mais offline que existe.

## Desenvolvimento

Você precisa do [uv](https://docs.astral.sh/uv/). Rode estes comandos no PowerShell, na raiz do projeto:

```powershell
$env:UV_PYTHON_INSTALL_DIR = "$PWD\tools\python"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\tools\playwright"
uv sync
uv run playwright install --only-shell chromium
uv run pytest
uv run ruff check
uv run ruff format --check
```

As duas primeiras linhas mantêm dentro da pasta do projeto o Python e o navegador de testes baixados.

## Licença

O Menhir está disponível sob a [licença MIT](LICENSE). Os componentes de terceiros estão listados em [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Dados do mapa © [colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright), disponíveis sob a Open Database License (ODbL). Este repositório não inclui nenhum dado de mapa.
