# Menhir

[English](README.md) | **Português (Brasil)**

O Menhir cria o seu próprio mapa offline de uma cidade, para usar na tela e no papel. Você baixa a cidade uma vez, marca os lugares que importam para você e imprime tudo como um mapa de parede ou um atlas de ruas, que funcionam sem internet, sem energia e sem celular.

![O mapa de uma cidade com lugares marcados](docs/screenshots/pt-BR/map.jpg)

## O que ele faz

- **Mapa offline da cidade.** Escolha uma cidade e o Menhir baixa os dados do OpenStreetMap e transforma esses dados num mapa. É a única etapa que precisa de internet. Depois disso, o mapa funciona totalmente offline.
- **Seus próprios lugares.** Marque casa, família, pontos de encontro e o que mais quiser, com nome, ícone, cor e notas.
- **Busca de lugares.** Encontre hospitais, farmácias, supermercados, delegacias e outros locais em volta de um ponto, e escolha quais manter. A busca usa os dados baixados, ou os dados mais recentes da internet, se você pedir.
- **Mapa de parede em folhas A4.** Folhas que você recorta e cola num mapa grande, com um esquema de onde vai cada folha, grade de 1 km atravessando o mapa inteiro e índice dos seus lugares.
- **Atlas de ruas em folhas A4.** Uma visão geral da área inteira e folhas em nível de rua das partes que você escolher, com índice de folhas, grade de 1 km, setas para as próximas páginas e índice dos seus lugares. Os dois saem coloridos ou em preto e branco.
- **Dados atualizados.** Atualize o mapa com os dados mais recentes do OpenStreetMap quando quiser, sem perder os seus lugares.
- **Lugares no celular.** Exporte seus lugares para o [Organic Maps](https://organicmaps.app/) (KML) ou para o [OsmAnd](https://osmand.net/) (GPX).
- **Português e inglês**, na tela e no papel.

O Menhir funciona no Windows 11 e no Linux de 64 bits.

## Por que "Menhir"?

Um menir é uma pedra erguida por povos pré-históricos para marcar um lugar. É o marcador de mapa mais antigo e mais offline que existe.

## Instalação

Não precisa de permissão de administrador, e tudo fica dentro da pasta do projeto, exceto o atalho do menu. Baixe ou clone este repositório, abra um terminal na pasta dele e rode um comando.

Windows 11, no PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

Linux (Intel ou AMD, 64 bits):

```bash
bash scripts/install.sh
```

Depois, abra o Menhir pelo Menu Iniciar ou pelo menu de aplicativos. No Windows, ele abre na própria janela. No Linux, ele abre no seu navegador.

Reserve cerca de 1 GB de espaço em disco para o aplicativo e as ferramentas dele, mais algumas centenas de MB para cada região baixada. Se você mudar a pasta de lugar, rode o comando de instalação de novo.

## Como usar

### Criar um mapa

Abra o menu de mapas, no canto de cima à esquerda, e escolha **Novo mapa**. Digite o nome de uma cidade, confira a área que ela cobre e, se quiser, acrescente uma margem em volta. O Menhir baixa os dados e desenha o mapa. Na primeira vez, ele também baixa as ferramentas que desenham mapas, então pode demorar um pouco.

### Adicionar seus lugares

Escolha **Adicionar lugar** e clique no mapa, ou digite as coordenadas copiadas de outro aplicativo de mapa. Clique num lugar para ver, editar ou excluir. Em **Camadas**, no canto de cima à direita, você liga e desliga ruas, nomes, água, áreas verdes, metrô e cada tipo de lugar.

### Buscar lugares

Escolha **Buscar lugares**, o que procurar, o ponto em volta do qual buscar e até que distância. O círculo no mapa mostra a área pesquisada. Adicione os resultados que quiser manter, um por um ou todos de uma vez.

![Busca de hospitais em volta de um lugar](docs/screenshots/pt-BR/search.jpg)

### Imprimir o mapa

Escolha **Imprimir**. Cada retângulo numerado no mapa é uma folha A4. A visão geral cobre o mapa inteiro, em escala pequena. Desenhe áreas em nível de rua sobre as partes que quer ver em detalhe, como o seu bairro. Depois, escolha **Criar PDF** e imprima.

![Planejamento das folhas impressas](docs/screenshots/pt-BR/print.jpg)

O padrão é o mapa de parede: folhas que você recorta e cola num mapa grande para cada área. O PDF começa com um esquema de onde vai cada folha. Cada folha tem o número dela em destaque, marcas de corte e uma faixa listrada que a próxima folha cobre, para o mapa ficar alinhado nas emendas. A grade de 1 km atravessa o mapa inteiro, e o índice de lugares mostra o quadrado de cada lugar.

Para levar o mapa com você, mude o **Formato** para **Atlas (livro)**. Aí cada folha tem uma grade de 1 km com letras e números que são os mesmos em todas as folhas, setas para as folhas vizinhas, escala, legenda e a página da visão geral onde ela aparece. A primeira página é um índice de todas as folhas, e as últimas listam os seus lugares com a página e o quadrado de cada um.

<img src="docs/screenshots/pt-BR/atlas.jpg" alt="Uma folha em nível de rua do atlas impresso" width="480">

### Levar os lugares para o celular

Abra o menu de mapas e escolha **Para o Organic Maps (KML)** ou **Para o OsmAnd (GPX)**. Mande o arquivo para o celular e abra com o aplicativo.

### Atualizar o mapa

O OpenStreetMap muda todo dia. Para ter as ruas e os lugares mais recentes, abra o menu de mapas e escolha **Atualizar dados do mapa**. O menu mostra a data dos dados que você tem. Seus lugares, áreas de impressão e configurações continuam iguais, e se a atualização falhar, o mapa fica com os dados anteriores.

## Privacidade

Seus mapas e lugares ficam no seu computador, na pasta `data` do projeto. O Menhir só usa a internet para:

- encontrar uma cidade pelo nome, com o [Nominatim](https://nominatim.org/);
- baixar os dados de mapa de uma região, do [Geofabrik](https://download.geofabrik.de/);
- baixar as ferramentas dele, na primeira vez em que forem necessárias;
- buscar os lugares mais recentes na internet, só quando você marca essa opção. A área da busca é enviada para a [Overpass API](https://overpass-api.de/).

O aplicativo só aceita conexões do seu próprio computador (`127.0.0.1`).

## Desinstalação

No Menhir, abra **Configurações** e escolha **Remover tudo**. O Menhir fecha e apaga seus mapas, lugares e atlas, as configurações, as ferramentas que ele baixou e o atalho do menu. Depois, apague a pasta do projeto.

Ou feche o aplicativo e rode o comando do seu sistema. Ele pergunta antes de apagar seus mapas e lugares.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\uninstall.ps1
```

```bash
bash scripts/uninstall.sh
```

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

As duas primeiras linhas mantêm dentro da pasta do projeto o Python e o navegador de testes baixados. Os testes usam só uma cidadezinha inventada, então não precisam de internet.

O aplicativo é um pacote Python (`src/menhir`): `core` faz o trabalho com mapas, sem interface; `api` é um servidor FastAPI local; e `web` é a interface, em HTML, CSS e JavaScript puros com o [MapLibre GL JS](https://maplibre.org/). Os mapas são desenhados pelo [Planetiler](https://github.com/onthegomap/planetiler) no esquema [OpenMapTiles](https://openmaptiles.org/), e o atlas é desenhado pelo Chromium por meio do [Playwright](https://playwright.dev/python/).

## Licença e créditos

O Menhir está disponível sob a [licença MIT](LICENSE). Os componentes de terceiros estão listados em [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Dados do mapa © [colaboradores do OpenStreetMap](https://www.openstreetmap.org/copyright), disponíveis sob a Open Database License (ODbL). Estrutura do mapa © [OpenMapTiles](https://openmaptiles.org/), sob CC-BY 4.0. Este repositório não inclui arquivos de dados de mapa. Os prints mostram dados do OpenStreetMap, com o crédito em cada imagem. Os lugares marcados neles são pontos turísticos públicos, usados só como exemplo.
