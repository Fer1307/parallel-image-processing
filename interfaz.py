import os
import sys
from pathlib import Path
from PyQt5 import QtCore, QtGui, QtWidgets
from diseño import Ui_parallel

# Estas opciones corrigieron el escalado de esta interfaz en Windows.
QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

CARPETA = Path(__file__).resolve().parent
SUFIJOS = [
    "inv_hor_color", "inv_hor_bn", "inv_ver_color", "inv_ver_bn",
    "blur_color", "blur_bn", "bordes_x", "bordes_y"
]
ETIQUETAS = [
    "Horizontal color", "Horizontal B/N", "Vertical color", "Vertical B/N",
    "Desenfoque color", "Desenfoque B/N", "Bordes X", "Bordes Y"
]


class Interfaz(QtWidgets.QMainWindow, Ui_parallel):
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.setWindowTitle("BMP Parallel Studio")
        self.imagenes_cargadas = []
        self.modo_ultimo = "par"
        self.seleccion_ultima = 0
        self.salidas_validas = set()
        self.buffer_stdout = ""
        self.buffer_stderr = ""

        self.casillas = [
            self.horizontal_color, self.Horizontal_blanco,
            self.vertical_color, self.checkBox_4,
            self.checkBox_5, self.checkBox_6,
            self.bordesx, self.checkBox_8,
        ]
        self.todas = self.checkBox_7
        self.todas.toggled.connect(self.marcar_todas)
        for casilla in self.casillas:
            casilla.toggled.connect(self.actualizar_todas)

        self.kernel.setRange(3, 501)
        self.kernel.setSingleStep(2)
        self.kernel.setValue(27)
        self.kernel.editingFinished.connect(self.validar_kernel)
        self.hilos.setRange(1, 32)
        self.hilos.setValue(8)
        # Tres modos independientes: secuencial, paralelo y ambas (benchmark).
        # Se agregan por Python para no modificar paralelo.ui ni diseño.py.
        self.radioAmbas = QtWidgets.QRadioButton("Ambas ", self.groupBox_3)
        self.radioAmbas.setObjectName("radioAmbas")
        self.radioAmbas.setGeometry(10, 70, 175, 20)
        self.radioAmbas.show()
        self.hilos.move(150, 102)
        self.textBrowser_2.move(20, 102)
        self.groupBox_3.resize(self.groupBox_3.width(), 148)
        self.groupBox_6.move(self.groupBox_6.x(), 247)
        self.groupBox_4.move(self.groupBox_4.x(), 377)
        self.radioButton_2.setChecked(True)

        self.tableWidget.setColumnCount(2)
        self.tableWidget.setRowCount(0)
        self.tableWidget.setHorizontalHeaderLabels(["Archivo", "Tamaño (px)"])
        self.tableWidget.verticalHeader().setVisible(False)
        self.tableWidget.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tableWidget.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tableWidget.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.tableWidget.horizontalHeader().setStretchLastSection(True)
        self.tableWidget.setColumnWidth(0, 165)
        self.tableWidget.itemSelectionChanged.connect(self.actualizar_vista)

        # Eliminar una o varias imágenes de la lista (sin borrar archivos BMP).
        self.btnEliminar = QtWidgets.QPushButton("Eliminar seleccionadas", self.groupBox)
        self.btnEliminar.setGeometry(190, 30, 145, 31)
        self.btnEliminar.setStyleSheet("""
            QPushButton {
                background-color: #E9EDF5;
                color: #17365D;
                border: 1px solid #AEBFDB;
                border-radius: 8px;
                font-size: 10px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #D9E4F5; }
            QPushButton:pressed { background-color: #C4D4ED; }
            QPushButton:disabled { color: #8893A4; }
        """)
        self.btnEliminar.clicked.connect(self.eliminar_imagenes)

        self.tableWidget_2.setColumnCount(1)
        self.tableWidget_2.setRowCount(5)
        self.tableWidget_2.setHorizontalHeaderLabels(["Valor"])
        self.tableWidget_2.setVerticalHeaderLabels([
            "Tiempo secuencial", "Tiempo paralelo", "Speedup",
            "Eficiencia (%)", "Tiempo ahorrado"
        ])
        self.tableWidget_2.verticalHeader().setMinimumWidth(135)
        self.tableWidget_2.setColumnWidth(0, 92)
        self.tableWidget_2.verticalHeader().setDefaultSectionSize(28)
        self.tableWidget_2.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tableWidget_2.setGeometry(20, 45, 260, 152)
        for i in range(5):
            self.poner_metrica(i, "—")

        # Vista original en el espacio ya presente en tu Qt Designer.
        self.labelOriginal = QtWidgets.QLabel("Imagen original", self.groupBox_7)
        self.labelOriginal.setAlignment(QtCore.Qt.AlignCenter)
        self.labelOriginal.setGeometry(self.groupBox_7.contentsRect())
        self.labelOriginal.setWordWrap(True)
        self.label.setText("Selecciona una imagen")
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setGeometry(self.vitaprev.contentsRect())
        self.label.setWordWrap(True)
        # Abrir una vista ampliada al hacer doble clic en cualquiera de las imágenes.
        for etiqueta in (self.labelOriginal, self.label):
            etiqueta.setCursor(QtCore.Qt.PointingHandCursor)
            etiqueta.installEventFilter(self)

        self.comboBox.clear()
        self.comboBox.addItems(["Imagen original"] + ETIQUETAS)
        self.comboBox.currentIndexChanged.connect(self.actualizar_vista)

        # Indicador de actividad y cronómetro, sin modificar diseño.py.
        self.estado = QtWidgets.QLabel("Listo para procesar", self.groupBox_6)
        self.estado.setGeometry(12, 67, 180, 19)
        self.estado.setStyleSheet("color: #17365D; font-size: 10px;")
        self.barra = QtWidgets.QProgressBar(self.groupBox_6)
        self.barra.setGeometry(12, 90, 176, 16)
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        self.barra.setFormat("%p%")
        self.reloj = QtCore.QElapsedTimer()
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.mostrar_tiempo)

        self.proceso = QtCore.QProcess(self)
        self.proceso.setWorkingDirectory(str(CARPETA))
        # En compilaciones MSYS2 pueden requerirse DLL de UCRT64/bin.
        entorno = QtCore.QProcessEnvironment.systemEnvironment()
        ucrt_bin = Path("C:/msys64/ucrt64/bin")
        if ucrt_bin.is_dir():
            entorno.insert("PATH", str(ucrt_bin) + os.pathsep + entorno.value("PATH"))
        self.proceso.setProcessEnvironment(entorno)
        self.proceso.readyReadStandardOutput.connect(self.leer_salida)
        self.proceso.readyReadStandardError.connect(self.leer_errores)
        self.proceso.finished.connect(self.terminado)
        self.proceso.errorOccurred.connect(self.error_proceso)

        self.imagenes.clicked.connect(self.cargar_imagenes)
        self.pushButton_2.clicked.connect(self.ejecutar)

    def validar_kernel(self):
        n = self.kernel.value()
        if n % 2 == 0:
            self.kernel.setValue(n + 1 if n < self.kernel.maximum() else n - 1)

    def marcar_todas(self, marcado):
        for casilla in self.casillas:
            casilla.blockSignals(True)
            casilla.setChecked(marcado)
            casilla.blockSignals(False)

    def actualizar_todas(self, _):
        todas_marcadas = all(c.isChecked() for c in self.casillas)
        self.todas.blockSignals(True)
        self.todas.setChecked(todas_marcadas)
        self.todas.blockSignals(False)

    def cargar_imagenes(self):
        archivos, _ = QtWidgets.QFileDialog.getOpenFileNames(
            self, "Selecciona hasta 10 BMP", str(CARPETA / "img"), "BMP (*.bmp)"
        )
        if not archivos:
            return
        if len(archivos) > 10:
            QtWidgets.QMessageBox.warning(self, "Límite", "Solo puedes seleccionar 10 imágenes BMP.")
            return
        self.imagenes_cargadas = archivos
        self.salidas_validas.clear()
        self.tableWidget.setRowCount(len(archivos))
        for fila, ruta in enumerate(archivos):
            lector = QtGui.QImageReader(ruta)
            tam = lector.size()
            dimensiones = f"{tam.width()} x {tam.height()}" if tam.isValid() else "No disponible"
            self.tableWidget.setItem(fila, 0, QtWidgets.QTableWidgetItem(Path(ruta).name))
            self.tableWidget.setItem(fila, 1, QtWidgets.QTableWidgetItem(dimensiones))
        if archivos:
            self.tableWidget.selectRow(0)
            self.actualizar_vista()

    def eliminar_imagenes(self):
        filas = sorted({indice.row() for indice in self.tableWidget.selectionModel().selectedRows()}, reverse=True)
        if not filas:
            QtWidgets.QMessageBox.information(
                self, "Sin selección", "Selecciona una o varias imágenes de la tabla para quitarlas."
            )
            return
        for fila in filas:
            self.imagenes_cargadas.pop(fila)
            self.tableWidget.removeRow(fila)

        # Cambiar la cantidad/orden invalida resultados del procesamiento previo.
        self.salidas_validas.clear()
        self.seleccion_ultima = 0
        self.barra.setValue(0)
        self.estado.setText("Lista actualizada. Ejecuta de nuevo para obtener resultados.")
        for i in range(5):
            self.poner_metrica(i, "—")

        if self.imagenes_cargadas:
            self.tableWidget.selectRow(min(filas[-1], len(self.imagenes_cargadas) - 1))
            self.actualizar_vista()
        else:
            self.tableWidget.clearSelection()
            self.labelOriginal.clear()
            self.labelOriginal.setText("Imagen original")
            self.labelOriginal.setProperty("rutaBmp", None)
            self.label.clear()
            self.label.setText("Selecciona una imagen")
            self.label.setProperty("rutaBmp", None)

    def poner_metrica(self, fila, texto):
        self.tableWidget_2.setItem(fila, 0, QtWidgets.QTableWidgetItem(str(texto)))

    def ejecutar(self):
        if not self.imagenes_cargadas:
            QtWidgets.QMessageBox.warning(self, "Sin archivos", "Primero carga al menos una imagen BMP.")
            return
        mascara = sum(1 << indice for indice, c in enumerate(self.casillas) if c.isChecked())
        if not mascara:
            QtWidgets.QMessageBox.warning(self, "Sin transformaciones", "Selecciona alguna transformación o Todas.")
            return
        if self.proceso.state() != QtCore.QProcess.NotRunning:
            return
        exe = CARPETA / "main_interfaz.exe"
        if not exe.exists():
            QtWidgets.QMessageBox.warning(self, "No compilado", "No encuentro main_interfaz.exe. Compílalo desde MSYS2 UCRT64.")
            return

        self.validar_kernel()
        self.seleccion_ultima = mascara
        if self.radioAmbas.isChecked():
            modo_ejecucion = "bench"
            self.modo_ultimo = "par"  # Vista previa: versión paralela cuando se ejecutan ambas
        elif self.radioButton_2.isChecked():
            modo_ejecucion = "par"
            self.modo_ultimo = "par"
        else:
            modo_ejecucion = "sec"
            self.modo_ultimo = "sec"
        self.salidas_validas.clear()
        self.buffer_stdout = ""
        self.buffer_stderr = ""
        self._salida_pendiente = ""
        self.barra.setValue(0)
        self.estado.setText("Iniciando...")
        self.pushButton_2.setText("Procesando...")
        self.pushButton_2.setEnabled(False)
        self.imagenes.setEnabled(False)
        self.btnEliminar.setEnabled(False)
        for i in range(5):
            self.poner_metrica(i, "—")
        self.reloj.start()
        self.timer.start(500)
        args = [
            modo_ejecucion, str(self.hilos.value()),
            str(self.kernel.value()), str(mascara),
            *self.imagenes_cargadas
        ]
        self.proceso.start(str(exe), args)

    def mostrar_tiempo(self):
        segundos = self.reloj.elapsed() // 1000
        self.estado.setText(f"Procesando... {segundos // 60:02d}:{segundos % 60:02d}")

    def leer_salida(self):
        nuevo = bytes(self.proceso.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.buffer_stdout += nuevo
        self._salida_pendiente += nuevo
        while "\n" in self._salida_pendiente:
            linea, self._salida_pendiente = self._salida_pendiente.split("\n", 1)
            linea = linea.strip()
            if linea.startswith("PROGRESS|"):
                partes = linea.split("|")
                if len(partes) >= 5:
                    try:
                        actual, total = int(partes[1]), int(partes[2])
                        self.barra.setValue(round(100 * actual / total))
                        self.estado.setText(f"Imagen {actual}/{total} completada")
                    except (ValueError, ZeroDivisionError):
                        pass
            elif linea.startswith("METRIC|"):
                partes = linea.split("|")
                if len(partes) == 3:
                    try:
                        valor = float(partes[2])
                        mapa = {"secuencial": (0, "s"), "paralelo": (1, "s"),
                                "speedup": (2, "x"), "eficiencia": (3, "%"),
                                "ahorrado": (4, "s")}
                        if partes[1] in mapa:
                            fila, unidad = mapa[partes[1]]
                            self.poner_metrica(fila, f"{valor:.3f} {unidad}")
                    except ValueError:
                        pass

    def leer_errores(self):
        self.buffer_stderr += bytes(self.proceso.readAllStandardError()).decode("utf-8", errors="replace")

    def terminado(self, codigo, estado):
        self.leer_salida()
        self.leer_errores()
        self.timer.stop()
        self.pushButton_2.setText("Ejecutar")
        self.pushButton_2.setEnabled(True)
        self.imagenes.setEnabled(True)
        self.btnEliminar.setEnabled(True)
        if codigo != 0 or estado != QtCore.QProcess.NormalExit:
            self.estado.setText("Error de procesamiento")
            QtWidgets.QMessageBox.warning(
                self, "Error del programa C", (self.buffer_stderr or self.buffer_stdout)[-2500:]
                or "El proceso terminó con un error."
            )
            return
        self.barra.setValue(100)
        self.estado.setText(f"Finalizado: {self.reloj.elapsed()/1000:.1f} s")
        # Se registran solo resultados solicitados y que existen.
        for modo in (self.modo_ultimo,):
            for i in range(len(self.imagenes_cargadas)):
                for j, sufijo in enumerate(SUFIJOS):
                    if self.seleccion_ultima & (1 << j):
                        ruta = CARPETA / "img" / f"ui_{modo}_img{i+1}_{sufijo}.bmp"
                        if ruta.is_file():
                            self.salidas_validas.add((modo, i, j))
        self.actualizar_vista()
       

    def error_proceso(self, error):
        if error == QtCore.QProcess.FailedToStart:
            self.timer.stop()
            self.estado.setText("No se pudo iniciar C")
            self.pushButton_2.setText("Ejecutar")
            self.pushButton_2.setEnabled(True)
            self.imagenes.setEnabled(True)
            self.btnEliminar.setEnabled(True)
            QtWidgets.QMessageBox.warning(
                self, "Error", "No fue posible iniciar main_interfaz.exe. Comprueba sus DLL de MSYS2."
            )

    def actualizar_vista(self, *_):
        if not self.imagenes_cargadas:
            return
        fila = self.tableWidget.currentRow()
        if fila < 0 or fila >= len(self.imagenes_cargadas):
            fila = 0
        original = self.imagenes_cargadas[fila]
        self.mostrar_bmp(original, self.labelOriginal)
        opcion = self.comboBox.currentIndex()
        if opcion <= 0:
            self.mostrar_bmp(original, self.label)
            return
        indice = opcion - 1
        clave = (self.modo_ultimo, fila, indice)
        salida = CARPETA / "img" / f"ui_{self.modo_ultimo}_img{fila+1}_{SUFIJOS[indice]}.bmp"
        if clave in self.salidas_validas and salida.is_file():
            self.mostrar_bmp(str(salida), self.label)
        else:
            self.label.clear()
            self.label.setText("Este resultado todavía no está disponible")
            self.label.setProperty("rutaBmp", None)

    def mostrar_bmp(self, ruta, etiqueta):
        # Escalamos durante la lectura para no cargar BMP gigantes en un QPixmap completo.
        lector = QtGui.QImageReader(str(ruta))
        tam = lector.size()
        area = etiqueta.size()
        if tam.isValid() and area.width() > 0 and area.height() > 0:
            destino = tam.scaled(area, QtCore.Qt.KeepAspectRatio)
            lector.setScaledSize(destino)
        imagen = lector.read()
        if imagen.isNull():
            etiqueta.clear()
            etiqueta.setText("No se pudo mostrar la imagen")
            etiqueta.setProperty("rutaBmp", None)
        else:
            etiqueta.setPixmap(QtGui.QPixmap.fromImage(imagen))
            etiqueta.setAlignment(QtCore.Qt.AlignCenter)
            etiqueta.setProperty("rutaBmp", str(ruta))

    def eventFilter(self, objeto, evento):
        if (objeto in (self.labelOriginal, self.label) and
                evento.type() == QtCore.QEvent.MouseButtonDblClick and
                evento.button() == QtCore.Qt.LeftButton):
            ruta = objeto.property("rutaBmp")
            if ruta and Path(ruta).is_file():
                self.ampliar_imagen(ruta)
            return True
        return super().eventFilter(objeto, evento)

    def ampliar_imagen(self, ruta):
        # La imagen se decodifica a un tamaño adecuado para la pantalla.
        # Así evitamos cargar un BMP enorme a resolución completa en memoria.
        dialogo = QtWidgets.QDialog(self)
        dialogo.setWindowTitle(f"Vista ampliada - {Path(ruta).name}")
        pantalla = QtWidgets.QApplication.primaryScreen().availableGeometry()
        ancho = max(500, min(1400, int(pantalla.width() * 0.85)))
        alto = max(400, min(950, int(pantalla.height() * 0.85)))
        dialogo.resize(ancho, alto)

        disposicion = QtWidgets.QVBoxLayout(dialogo)
        etiqueta = QtWidgets.QLabel()
        etiqueta.setAlignment(QtCore.Qt.AlignCenter)
        etiqueta.setStyleSheet("background-color: #F3F6FC;")
        area = QtWidgets.QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(etiqueta)
        disposicion.addWidget(area)

        lector = QtGui.QImageReader(str(ruta))
        tam = lector.size()
        if tam.isValid():
            destino = tam.scaled(QtCore.QSize(ancho - 45, alto - 95),
                                 QtCore.Qt.KeepAspectRatio)
            lector.setScaledSize(destino)
        imagen = lector.read()
        if imagen.isNull():
            etiqueta.setText("No se pudo abrir la imagen")
        else:
            etiqueta.setPixmap(QtGui.QPixmap.fromImage(imagen))

        cerrar = QtWidgets.QPushButton("Cerrar")
        cerrar.clicked.connect(dialogo.accept)
        disposicion.addWidget(cerrar, alignment=QtCore.Qt.AlignRight)
        dialogo.exec_()


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    ventana = Interfaz()
    ventana.show()
    sys.exit(app.exec_())


