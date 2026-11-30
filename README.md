# Visualizador de PDF — Resolva provas no computador

Aplicativo desktop para **Windows** feito com **Python + PySide6 + PyMuPDF** para
abrir provas em PDF e resolvê-las na tela, como se estivesse escrevendo na
folha: caneta, borracha, marca-texto, várias cores, zoom, navegação por
páginas, desfazer/refazer, salvamento automático e exportação do PDF
respondido.

![tela do aplicativo](docs/tela-escuro.png)

<sub>Tema escuro. O tema claro (`Ctrl+Shift+T`) está em `docs/tela-claro.png`.</sub>

---

## 1. Instalação

Requisitos: **Python 3.10 ou superior** (funciona em Windows, Linux e macOS).

### Windows: instalação com dois cliques (uma única vez)

**Dois cliques em `INSTALAR-DEPENDENCIAS.bat`**, na pasta do projeto. Ele faz
tudo sozinho:

1. confere os arquivos do projeto;
2. procura o Python no computador (e avisa se não houver, com o link para
   baixar);
3. cria a pasta `.venv` dentro do projeto;
4. baixa e instala as bibliotecas PySide6 e PyMuPDF.

Ao terminar, ele oferece abrir o programa na hora. Se preferir o caminho
manual, é só abrir o **Prompt de Comando** na pasta do projeto (na barra de
endereço do Explorador, digite `cmd` e pressione Enter) e rodar:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Depois da instalação, **basta dar dois cliques em `INICIAR.bat`** sempre que
quiser usar o programa (veja a seção seguinte). Se você abrir o `INICIAR.bat`
antes de instalar, ele próprio avisa e oferece rodar o instalador para você.

### Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

### Rodar pelo Python diretamente (qualquer sistema)

```bash
python main.py                        # abre a interface
python main.py "C:\caminho\prova.pdf"  # já abre uma prova
```

### Abrir com dois cliques (Windows)

**Dois cliques em `INICIAR.bat`**, na pasta do projeto. Ele confere o
ambiente, ativa o `.venv` e abre o aplicativo.

| O que você quer | Como fazer |
|---|---|
| Instalar (só na primeira vez) | Dois cliques em `INSTALAR-DEPENDENCIAS.bat` |
| Abrir o programa | Dois cliques em `INICIAR.bat` |
| Abrir já com uma prova | Arraste o PDF para cima do `INICIAR.bat` |
| Enviar para a Área de Trabalho | Clique com o botão direito em `INICIAR.bat` → **Enviar para** → **Área de trabalho (criar atalho)** |

Se algo estiver faltando, o `INICIAR.bat` mostra o motivo em português e deixa
a janela aberta (é só pressionar uma tecla para fechar).

> A janela preta do `INICIAR.bat` fica aberta enquanto o programa estiver em
> uso; ela só serve para mostrar erros. Pode deixá-la minimizada.

---

## 2. Como usar

1. **Abra o PDF** com o botão *Abrir PDF* (ou `Ctrl+O`, ou arraste o arquivo
   para dentro da janela).
2. **Escolha a ferramenta**: caneta (`P`), marca-texto (`M`), borracha (`B`) ou
   mover a página (`H`).
3. **Configure cor e espessura** na barra de ferramentas. O cursor mostra o
   tamanho real do pincel/borracha.
4. **Escreva e destaque** diretamente sobre a página. O marca-texto é
   translúcido de propósito: a marcação fica bem visível e o texto do PDF
   continua legível por baixo.
5. **Navegue** pelas páginas com os botões, digitando o número da página ou
   com `Page Up` / `Page Down`.
6. **Zoom** com os botões, com `Ctrl` + rodinha do mouse (o centro da página
   fica fixo) ou `Ctrl+0` para
   ajustar à largura.
7. **Exporte** com *Exportar* (`Ctrl+E`) quando quiser uma cópia com as
   respostas gravadas no próprio PDF.

O salvamento é **automático**: ao fechar e abrir o mesmo documento de novo,
todas as anotações voltam no lugar.

### Atalhos

| Atalho | Ação |
| --- | --- |
| `Ctrl+O` | Abrir PDF |
| `Ctrl+S` | Salvar anotações agora |
| `Ctrl+Z` | Desfazer |
| `Ctrl+Y` / `Ctrl+Shift+Z` | Refazer |
| `Ctrl+E` | Exportar PDF respondido |
| `P` / `M` / `B` / `H` | Caneta / marca-texto / borracha / mover |
| `Ctrl++` / `Ctrl+-` | Zoom |
| `Ctrl+0` | Ajustar à largura |
| `Ctrl+Shift+T` | Alternar tema claro / escuro |
| `Ctrl` + rodinha | Zoom mantendo o centro da página |
| `Page Down` / `Page Up` | Próxima / página anterior |
| `Home` / `End` | Primeira / última página |
| `Espaço` (segurando) | Arrastar a página |
| Rodinha do mouse | Rolar o documento |

Arrastar com o **botão direito** ou com o **botão do meio** também move a
página, sem trocar de ferramenta.

---

## 3. Estrutura do projeto

```
Visualizador-de-PDF/
├── INSTALAR-DEPENDENCIAS.bat   # instala tudo com dois cliques (Windows)
├── INICIAR.bat                 # abre o programa com dois cliques (Windows)
├── main.py                     # ponto de entrada
├── requirements.txt            # dependências de execução
├── requirements-dev.txt        # dependências de desenvolvimento (pytest)
├── README.md                   # esta documentação
│
├── janela/                     # interface (Qt)
│   ├── janela_principal.py     # janela, atalhos, salvamento e exportação
│   ├── barra_superior.py       # abrir, documento atual, desfazer, exportar
│   ├── barra_ferramentas.py    # ferramentas, cores, espessuras e zoom
│   ├── navegacao.py            # barra inferior: páginas e zoom
│   ├── dialogos.py             # atalhos, sobre, exportação, confirmações
│   └── temas.py                # tema claro/escuro (QSS)
│
├── pdf/                        # PDF (PyMuPDF)
│   ├── leitor_pdf.py           # abre e descreve o documento
│   ├── renderizador.py         # renderização em segundo plano + cache
│   ├── exportador.py           # cópia do PDF com as anotações
│   └── coordenadas.py          # página exibida <-> página crua
│
├── ferramentas/                # ferramentas de desenho
│   ├── estado.py               # estado compartilhado (ferramenta/cor/espessura)
│   ├── tela_pdf.py             # tela: renderização, zoom e entrada do mouse
│   ├── pincel.py               # desenho dos traços com QPainter
│   ├── preview.py              # pré-visualização do traço em construção
│   ├── borracha.py             # recorte dos traços atingidos pela borracha
│   ├── cursor.py               # cursaores com o tamanho real do pincel
│   └── historico_acoes.py      # desfazer / refazer
│
├── anotacoes/                  # dados das anotações
│   ├── modelos.py              # Traco, PaginaAnotada, DocumentoAnotado
│   ├── historico_acoes.py      # pilhas de desfazer/refazer
│   └── armazenamento.py        # JSON por documento + gravação atômica
│
├── recursos/
│   ├── constantes.py           # nome, versão e variáveis de ambiente
│   └── icones.py               # ícones SVG desenhados em tempo de execução
│
├── testes/                     # suíte automatizada (pytest)
├── docs/                       # capturas de tela usadas nesta documentação
├── dados/                      # pasta de dados (as anotações ficam no perfil do usuário)
└── .dev/                       # apoio ao desenvolvimento (stubs do Qt para CI)
```

> `ferramentas/historico_acoes.py` e `anotacoes/historico_acoes.py` não são
> duplicados por acidente: o histórico vive dentro do pacote `anotacoes`
> (dados puros e testáveis sem Qt) e o arquivo em `ferramentas/` é apenas uma
> reexportação para quem procura o módulo no lugar sugerido na estrutura
> original do projeto.

---

## 4. Como as anotações são guardadas

As anotações **nunca são gravadas dentro do PDF original**. Cada documento tem
um arquivo JSON próprio:

| Sistema | Pasta |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Visualizador de PDF\dados\anotacoes\` |
| Linux | `~/.local/share/Visualizador de PDF/dados/anotacoes/` |
| macOS | `~/Library/Application Support/Visualizador de PDF/dados/anotacoes/` |

* A chave do arquivo é o *hash* do caminho absoluto do PDF, então mover o
  arquivo de lugar exige reabri-lo no novo local (as anotações continuam no
  computador).
* A gravação é **atômica** (arquivo temporário + `os.replace`), para que uma
  queda de energia no meio da escrita não corrompa as anotações.
* Arquivos corrompidos são preservados como `.corrompido.json` e o documento
  abre vazio, sem travar o aplicativo.
* A pasta de dados pode ser trocada com a variável de ambiente
  `VISUALIZADOR_PDF_DADOS` (útil para modo portátil em pendrive).
* O menu **⋯ → Abrir pasta de anotações** mostra o local no explorador.

Cada traço guarda: tipo (`caneta`, `marca_texto`), cor, espessura, opacidade,
os pontos em coordenadas da **página exibida** (já rotacionada, em pontos PDF,
origem no canto superior esquerdo), o número da página e um identificador
único.

### Por que as anotações não "desalinham" no zoom

O desenho é sempre feito em coordenadas da página (pontos PDF) e só depois
transformado para a tela com `QTransform(zoom, 0, 0, zoom, offsetX, offsetY)`.
Mudar o zoom altera apenas essa transformação; os dados gravados não mudam.
Um teste automatizado verifica exatamente isso.

---

## 5. Exportação: como o alinhamento é garantido

A API de desenho do PyMuPDF trabalha na página **sem rotação** e relativa à
`CropBox`, enquanto o usuário desenha na página **exibida** (com `/Rotate`
aplicado). O exportador:

1. Guarda a rotação da página e a zera temporariamente.
2. Converte cada ponto com `display_para_crua` (funçãoção de `pdf/coordenadas.py`).
3. Desenha linhas/polilinhas/retângulos **vetoriais** (o PDF não é rasterizado;
   o texto continua nítido e selecionável).
4. Restaura a rotação e salva em um arquivo novo (`garbage=3`,
   `deflate=True`).

Há testes que desenham em páginas com as quatro rotações (0°, 90°, 180°,
270°), com e sem `CropBox` recortada, e conferem pixel a pixel que cada traço
aparece no mesmo lugar do PDF exportado. A suíte também confere que o original
permanece byte a byte idêntico depois da exportação.

---

## 6. Desempenho e estabilidade

* **Renderização em segundo plano** (`QThread`): abrir um PDF ou aplicar zoom
  nunca congela a janela.
* O renderizador usa resolução nativa (`zoom × densidade de tela`), então o
  texto fica nítido em monitores 4K.
* **Cache de bitmaps** com limite de ~320 MB (LRU): ao navegar por um PDF de
  50 páginas, páginas fora da tela são liberadas automaticamente.
* O documento interno do renderizador é fechado após alguns segundos em
  repouso, devolvendo memória ao sistema.
* A interface suporta **temas claro e escuro** (menu `⋯`).
* A exportação roda em uma thread separada, com barra de progresso.
* Testado com PDFs de várias páginas, com páginas rotacionadas e recortadas.

---

## 7. Testes

```bash
pip install -r requirements-dev.txt
pytest -q
```

No **Windows** é isso que basta. Em **Linux sem servidor gráfico** (contêiner de
CI, por exemplo), rode os testes no modo *offscreen*. Se faltarem as
bibliotecas de sistema do Qt (`libGL`, `libxkbcommon`…), o script
`.dev/qt_headless_stubs.sh` gera versões-stub descartáveis e o comando fica:

```bash
bash .dev/qt_headless_stubs.sh /tmp/qtstubs
LD_LIBRARY_PATH=/tmp/qtstubs QT_QPA_PLATFORM=offscreen pytest -q
```

A suíte cobre 72 casos: conversão de coordenadas (incluindo validação contra o
PyMuPDF real), modelos e serialização, histórico, borracha, armazenamento
atômico e recuperação de arquivo corrompido, exportação alinhada em todas as
rotações, e testes de integração da janela (desenhar, apagar, desfazer,
zoom, navegação, salvamento/restauração, troca de documento e exportação).

---

## 8. Limitações conhecidas

* O texto digitado (teclado) não é suportado — o foco do projeto é a escrita
  à mão livre, como no papel.
* A borracha apaga **só os trechos** por onde passa: o traço é recortado e as
  partes de fora continuam na página (e no arquivo de anotações). O Ctrl+Z
  desfaz a passada inteira de uma vez.
* O reconhecimento da posição das questões não é automático; a navegação é por
  página, como definido no escopo do projeto.
* PDFs protegidos por senha são abertos apenas se a senha for informada
  (o aplicativo não possui campo de senha ainda).
* O zoom é ancorado no **centro da área de visualização** (e não no ponteiro do
  mouse). Em páginas grandes o ponto central fica parado ao ampliar/reduzir com
  precisão sub-pixel; quando a página inteira cabe na janela, ela é apenas
  centralizada, porque não há conteúdo para rolar.

## 9. Versões de dependências

* **PySide6 6.6–6.9** — a linha 6.12 apresenta um erro de contagem de
  referência na finalização do interpretador quando os testes automatizados
  rodam (`bool_dealloc ... refcount error in a C extension`). O aplicativo em si
  não é afetado, mas o `requirements.txt` mantém `PySide6<6.10` para que
  `pytest` termine limpo.
* **PyMuPDF 1.24 ou superior** — não há uso de API exclusiva da linha 1.25+.
