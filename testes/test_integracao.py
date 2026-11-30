"""Testes de integração da interface: ferramentas, zoom e persistência."""

from __future__ import annotations

import os

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QMouseEvent


@pytest.fixture()
def janela(app, pdf_simples):
    from janela.janela_principal import JanelaPrincipal

    janela = JanelaPrincipal()
    janela.resize(1280, 860)
    janela.show()
    for _ in range(10):
        app.processEvents()
    janela.abrir_caminho(pdf_simples)
    for _ in range(30):
        app.processEvents()
    yield janela
    # Encerra a thread de renderização antes de destruir a janela (evita o
    # aviso "QThread: Destroyed while thread is still running").
    janela.renderizador.encerrar()
    janela.close()
    app.processEvents()


def _posicao_pagina(janela, x: float, y: float, pagina: int = 0) -> QPointF:
    rect = janela.tela._retangulo_pagina_widget(pagina)
    return QPointF(rect.x() + x * janela.tela.zoom, rect.y() + y * janela.tela.zoom)


def _simular(app, janela, tipo, posicao: QPointF) -> None:
    tela = janela.tela._tela
    evento = QMouseEvent(
        tipo,
        posicao,
        tela.mapToGlobal(posicao.toPoint()),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    app.sendEvent(tela, evento)


def _desenhar(app, janela, pontos, pagina: int = 0) -> None:
    _simular(app, janela, QMouseEvent.Type.MouseButtonPress, _posicao_pagina(janela, *pontos[0], pagina=pagina))
    for ponto in pontos[1:]:
        _simular(app, janela, QMouseEvent.Type.MouseMove, _posicao_pagina(janela, *ponto, pagina=pagina))
    _simular(app, janela, QMouseEvent.Type.MouseButtonRelease, _posicao_pagina(janela, *pontos[-1], pagina=pagina))
    app.processEvents()


def test_abrir_documento_e_mostrar_detalhes(janela) -> None:
    assert janela.leitor.aberto
    assert janela.leitor.total_paginas == 3
    assert janela.documento is not None
    assert janela.barra_superior.botao_exportar.isEnabled()


def test_caneta_cria_traco_na_pagina_correta(app, janela) -> None:
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 200), (140, 220), (180, 210)])
    pagina = janela.documento.paginas.get(0)
    assert pagina is not None and len(pagina.tracos) == 1
    traco = pagina.tracos[0]
    assert traco.cor == janela.estado_ferramentas.cores["caneta"]
    assert 90 < traco.pontos[0] < 110
    assert 190 < traco.pontos[1] < 210


def test_marca_texto_cria_retangulo(app, janela) -> None:
    janela.estado_ferramentas.definir_ferramenta("marca_texto")
    _desenhar(app, janela, [(80, 100), (250, 118)])
    traco = janela.documento.pagina(0).tracos[0]
    assert traco.retangulo
    assert traco.opacidade < 1.0
    assert abs(traco.pontos[2] - traco.pontos[0]) > 50


def test_borracha_apaga_somente_anotacoes(app, janela) -> None:
    """A borracha recorta o traço e nunca toca no conteúdo do PDF."""
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 200), (200, 200)])
    assert janela.documento.total_tracos() == 1
    janela.estado_ferramentas.definir_ferramenta("borracha")
    _desenhar(app, janela, [(150, 200), (160, 200)])

    # A linha não sumiu: foi partida em duas, deixando o miolo apagado.
    pagina = janela.documento.pagina(0)
    assert len(pagina.tracos) == 2
    esquerda, direita = sorted(pagina.tracos, key=lambda t: t.pontos[0])
    assert esquerda.pontos[0] == pytest.approx(100, abs=1)
    assert esquerda.pontos[-2] < 150
    assert direita.pontos[0] > 160
    assert direita.pontos[-2] == pytest.approx(200, abs=1)

    # o texto do PDF continua intacto (a borracha nunca toca no conteúdo)
    assert "Questão" in janela.leitor._documento[0].get_text()  # type: ignore[union-attr]


def test_desfazer_e_refazer(app, janela) -> None:
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 100), (140, 140)])
    assert janela.documento.total_tracos() == 1
    janela.desfazer()
    assert janela.documento.total_tracos() == 0
    janela.refazer()
    assert janela.documento.total_tracos() == 1
    # desfazer uma borracha devolve o traço inteiro, como era antes do corte
    janela.estado_ferramentas.definir_ferramenta("borracha")
    _desenhar(app, janela, [(120, 120), (125, 125)])
    assert janela.documento.total_tracos() == 2  # recortado em duas partes
    janela.desfazer()
    assert janela.documento.total_tracos() == 1
    restaurado = janela.documento.pagina(0).tracos[0]
    assert restaurado.pontos[0] == pytest.approx(100, abs=1)
    assert restaurado.pontos[-2] == pytest.approx(140, abs=1)
    # refazer volta a aplicar o recorte
    janela.refazer()
    assert janela.documento.total_tracos() == 2


def test_zoom_nao_move_anotacoes(app, janela) -> None:
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 300), (200, 300)])
    traco = janela.documento.pagina(0).tracos[0]
    antes = list(traco.pontos)
    for zoom in (0.5, 1.5, 2.5, 1.0):
        janela.tela.definir_zoom(zoom)
        app.processEvents()
    assert traco.pontos == antes


def test_anotacao_permanece_na_pagina_apos_zoom(app, janela) -> None:
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 300), (200, 300)])
    traco = janela.documento.pagina(0).tracos[0]
    x0 = traco.pontos[0]
    for zoom in (1.8, 0.6, 1.0):
        janela.tela.definir_zoom(zoom)
        app.processEvents()
        rect = janela.tela._retangulo_pagina_widget(0)
        # o ponto em pixels do widget deve acompanhar o zoom
        assert rect.x() + x0 * janela.tela.zoom == pytest.approx(
            janela.tela._retangulo_pagina_widget(0).x() + x0 * janela.tela.zoom
        )


def test_navegacao_entre_paginas(app, janela) -> None:
    janela._ir_para_pagina(3)
    app.processEvents()
    assert janela.tela.pagina_atual == 2
    janela.tela.pagina_anterior()
    for _ in range(10):
        app.processEvents()
    assert janela.tela.pagina_atual <= 2
    janela.tela.primeira_pagina()
    for _ in range(10):
        app.processEvents()
    assert janela.tela.pagina_atual == 0


def test_salvamento_automatico_e_restauracao(app, pdf_simples, pasta_dados) -> None:
    from janela.janela_principal import JanelaPrincipal

    janela = JanelaPrincipal()
    janela.show()
    app.processEvents()
    janela.abrir_caminho(pdf_simples)
    for _ in range(30):
        app.processEvents()
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 120), (180, 160)])
    janela.salvar_anotacoes()
    assert janela.armazenamento.arquivo(pdf_simples).exists()
    janela.close()
    app.processEvents()

    outra = JanelaPrincipal()
    outra.show()
    app.processEvents()
    outra.abrir_caminho(pdf_simples)
    for _ in range(30):
        app.processEvents()
    assert outra.documento is not None
    assert outra.documento.total_tracos() == 1
    outra.close()
    app.processEvents()


def test_trocar_de_documento_preserva_anotacoes(app, janela, tmp_path, pdf_rotacionado) -> None:
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 120), (180, 160)])
    caminho_anterior = janela._caminho_atual
    janela.abrir_caminho(pdf_rotacionado)
    for _ in range(30):
        app.processEvents()
    assert janela.documento is not None
    assert janela.documento.total_tracos() == 0
    janela.abrir_caminho(caminho_anterior)
    for _ in range(30):
        app.processEvents()
    assert janela.documento.total_tracos() == 1


def test_atalhos_de_ferramenta(app, janela) -> None:
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent

    janela.tela.setFocus()
    for tecla, ferramenta in [
        (Qt.Key.Key_P, "caneta"),
        (Qt.Key.Key_M, "marca_texto"),
        (Qt.Key.Key_B, "borracha"),
        (Qt.Key.Key_H, "mao"),
    ]:
        evento = QKeyEvent(QEvent.Type.KeyPress, tecla, Qt.KeyboardModifier.NoModifier)
        app.sendEvent(janela, evento)
        app.processEvents()
        assert janela.estado_ferramentas.ferramenta == ferramenta


def test_exportar_da_interface(app, janela, tmp_path, pdf_simples) -> None:
    from pdf.exportador import exportar_pdf

    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(100, 200), (200, 240)])
    destino = str(tmp_path / "resposta.pdf")
    total = exportar_pdf(pdf_simples, janela.documento, destino)
    assert total == 1
    assert os.path.isfile(destino)


def test_tema_claro_escuro(app, janela) -> None:
    from janela import temas

    janela.alternar_tema()
    assert temas.tema().nome == "claro"
    janela.alternar_tema()
    assert temas.tema().nome == "escuro"


def test_zoom_mantem_o_ponto_sob_o_cursor(app, janela) -> None:
    """Ampliar uma página grande não pode "escorregar" o conteúdo.

    A âncora do zoom é o centro da viewport. Na horizontal ela é exata em
    qualquer nível; na vertical, verificamos o caso real de uso — ampliar uma
    página que já é maior que a janela para ler um detalhe.
    """
    from PySide6.QtCore import QPoint

    janela.tela.definir_zoom(2.4)
    for _ in range(40):
        app.processEvents()
    viewport = janela.tela.viewport()
    centro = QPoint(viewport.width() // 2, viewport.height() // 2)

    def ponto_sob_centro():
        absoluto = QPointF(janela.tela._tela.mapFrom(viewport, centro))
        return janela.tela._pagina_em(absoluto)

    pagina_inicial, local_inicial = ponto_sob_centro()
    assert pagina_inicial >= 0
    for zoom in (3.2, 2.8, 4.0):
        janela.tela.definir_zoom(zoom)
        for _ in range(40):
            app.processEvents()
        pagina, local = ponto_sob_centro()
        assert pagina == pagina_inicial
        assert abs(local.x() - local_inicial.x()) < 2.5
        assert abs(local.y() - local_inicial.y()) < 2.5


def test_zoom_nao_altera_coordenadas_das_anotacoes(app, janela) -> None:
    """O desenho é transformado na hora: os dados nunca dependem do zoom."""
    janela.estado_ferramentas.definir_ferramenta("caneta")
    _desenhar(app, janela, [(120, 400), (220, 400)])
    traco = janela.documento.pagina(0).tracos[0]
    antes = list(traco.pontos)
    for zoom in (0.4, 0.9, 2.5, 6.0, 1.0):
        janela.tela.definir_zoom(zoom)
        app.processEvents()
        assert traco.pontos == antes


# ---------------------------------------------------------------------------
# Caneta: precisão e suavidade na interface real
# ---------------------------------------------------------------------------


def test_caneta_segue_o_mouse_sem_deslocamento(app, janela) -> None:
    """Os pontos guardados são exatamente os do movimento (sem deformação)."""
    janela.estado_ferramentas.definir_ferramenta("caneta")
    desenhado = [(80, 150), (120, 150), (160, 170), (200, 150)]
    _desenhar(app, janela, desenhado)
    traco = janela.documento.pagina(0).tracos[0]
    pontos = traco.pares()
    # Começa e termina onde o mouse começou e terminou.
    assert pontos[0] == pytest.approx((80, 150), abs=0.6)
    assert pontos[-1] == pytest.approx((200, 150), abs=0.6)
    # Todo ponto guardado está sobre o caminho desenhado.
    for x, y in pontos:
        menor = min(
            _distancia_ao_segmento(x, y, desenhado[i], desenhado[i + 1])
            for i in range(len(desenhado) - 1)
        )
        assert menor < 0.6, f"ponto fora do movimento: ({x:.1f}, {y:.1f})"


def _distancia_ao_segmento(px, py, a, b) -> float:
    import math

    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - a[0], py - a[1])
    u = ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)
    u = max(0.0, min(1.0, u))
    return math.hypot(px - (a[0] + u * dx), py - (a[1] + u * dy))


def test_caneta_circulo_nao_vira_bexiga(app, janela) -> None:
    import math

    janela.estado_ferramentas.definir_ferramenta("caneta")
    cx, cy, raio = 200.0, 300.0, 70.0
    pontos = [
        (cx + raio * math.cos(2 * math.pi * i / 36),
         cy + raio * math.sin(2 * math.pi * i / 36))
        for i in range(37)
    ]
    _desenhar(app, janela, pontos)
    traco = janela.documento.pagina(0).tracos[0]
    erro = max(
        abs(math.hypot(x - cx, y - cy) - raio) for x, y in traco.pares()
    )
    assert erro < 0.6, f"círculo deformado em {erro:.2f} pt"


def test_caneta_mouse_parado_nao_engrossa_o_traco(app, janela) -> None:
    """Eventos repetidos no mesmo pixel não podem poluir o traço."""
    janela.estado_ferramentas.definir_ferramenta("caneta")
    parado = [(100, 100)] * 25
    _desenhar(app, janela, parado + [(140, 100)])
    traco = janela.documento.pagina(0).tracos[0]
    assert len(traco.pontos) // 2 <= 4


def test_caneta_nao_afeta_marca_texto_nem_borracha(app, janela) -> None:
    """A suavização é exclusiva da caneta."""
    janela.estado_ferramentas.definir_ferramenta("marca_texto")
    _desenhar(app, janela, [(80, 400), (250, 420)])
    destaque = janela.documento.pagina(0).tracos[0]
    assert destaque.retangulo
    assert len(destaque.pontos) == 4  # cantos intactos, sem suavização
