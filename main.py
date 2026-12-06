import asyncio
import os
import shutil
import sqlite3
import threading
from datetime import date, datetime, timedelta
import flet as ft

try:
    import winsound
except ImportError:
    winsound = None

try:
    import tkinter as tk
    from tkinter import filedialog
except ImportError:
    tk = None
    filedialog = None

DB_NAME = "habitos_v7.db"
CARPETA_IMAGENES = "imagenes_habitos"
os.makedirs(CARPETA_IMAGENES, exist_ok=True)

# Paleta clara y fresca
COLOR_FONDO = "#F0F9FF"        # Celeste muy suave
COLOR_BLANCO = "#FFFFFF"       # Tarjetas limpias
COLOR_BORDE = "#E2E8F0"        # Borde gris suave
COLOR_TEXTO = "#1E293B"        # Gris oscuro legible
COLOR_SUBTEXTO = "#64748B"     # Gris medio
COLOR_VERDE = "#66BB6A"        # Verde principal (cumplido / progreso)
COLOR_VERDE_SUAVE = "#E8F5E9"  # Fondo verde claro
COLOR_ROJO = "#EF5350"         # Rojo coral (eliminar / acento)
COLOR_AMBAR = "#F59E0B"        # Ámbar (fecha de hoy / alarma)
COLOR_GRIS_ANILLO = "#E2E8F0"  # Fondo del anillo de progreso

# Catálogo de íconos vectoriales modernos (Material Design)
ICONOS_MODERNOS = {
    "run": ft.Icons.DIRECTIONS_RUN,
    "water": ft.Icons.WATER_DROP,
    "book": ft.Icons.MENU_BOOK,
    "gym": ft.Icons.FITNESS_CENTER,
    "meditate": ft.Icons.SELF_IMPROVEMENT,
    "food": ft.Icons.RESTAURANT,
    "code": ft.Icons.CODE,
    "laptop": ft.Icons.LAPTOP_MAC,
    "meds": ft.Icons.MEDICATION,
    "alarm": ft.Icons.ALARM,
    "sleep": ft.Icons.BEDTIME,
    "bike": ft.Icons.DIRECTIONS_BIKE,
    "swim": ft.Icons.POOL,
    "soccer": ft.Icons.SPORTS_SOCCER,
    "music": ft.Icons.MUSIC_NOTE,
    "coffee": ft.Icons.LOCAL_CAFE,
    "pets": ft.Icons.PETS,
    "edit": ft.Icons.EDIT_NOTE,
    "star": ft.Icons.STAR_ROUNDED,
    "bolt": ft.Icons.BOLT_ROUNDED,
}

OPCIONES_ALARMA = [0, 5, 10, 15, 30]


def renderizar_visual(valor_icono, tamano=40, color=COLOR_VERDE):
    """Muestra una imagen local, un ícono vectorial moderno o un emoji antiguo."""
    if valor_icono.startswith("img:"):
        ruta = valor_icono[4:]
        if os.path.exists(ruta):
            return ft.Container(
                width=tamano + 18,
                height=tamano + 18,
                border_radius=(tamano + 18) / 2,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                content=ft.Image(
                    src=ruta,
                    width=tamano + 18,
                    height=tamano + 18,
                    fit="cover",
                ),
            )
        return ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED, size=tamano, color=color)

    if valor_icono.startswith("icon:"):
        clave = valor_icono[5:]
        icono_md = ICONOS_MODERNOS.get(clave, ft.Icons.STAR_ROUNDED)
        return ft.Icon(icono_md, size=tamano, color=color)

    # Compatibilidad con hábitos creados anteriormente con emoji
    return ft.Text(valor_icono, size=tamano)


def seleccionar_imagen_pc():
    """Abre el explorador de archivos de Windows y copia la imagen a imagenes_habitos."""
    if not tk or not filedialog:
        return None
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    ruta_origen = filedialog.askopenfilename(
        title="Selecciona una imagen para el hábito",
        filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp")]
    )
    root.destroy()

    if not ruta_origen:
        return None

    nombre_archivo = f"{int(datetime.now().timestamp())}_{os.path.basename(ruta_origen)}"
    ruta_destino = os.path.join(CARPETA_IMAGENES, nombre_archivo)
    shutil.copy2(ruta_origen, ruta_destino)
    return f"img:{ruta_destino}"


def sonar_alarma():
    """Reproduce un aviso sonoro en segundo plano sin congelar la app."""
    def _tocar():
        if winsound:
            for freq in (880, 1046, 1318, 1046):
                winsound.Beep(freq, 220)
        else:
            print("\a", end="", flush=True)

    threading.Thread(target=_tocar, daemon=True).start()


def obtener_periodo_actual(frecuencia):
    hoy = date.today()
    if frecuencia == "Semanal":
        iso = hoy.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if frecuencia == "Mensual":
        return hoy.strftime("%Y-%m")
    return hoy.isoformat()


def iniciar_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS habitos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                icono TEXT NOT NULL DEFAULT 'icon:run',
                frecuencia TEXT NOT NULL DEFAULT 'Diario',
                meta INTEGER NOT NULL DEFAULT 1,
                hora_objetivo TEXT DEFAULT '',
                minutos_antes INTEGER NOT NULL DEFAULT 5,
                fecha_creacion TEXT NOT NULL
            )
        """)
        columnas = [c[1] for c in conn.execute("PRAGMA table_info(habitos)").fetchall()]
        if "minutos_antes" not in columnas:
            conn.execute("ALTER TABLE habitos ADD COLUMN minutos_antes INTEGER NOT NULL DEFAULT 5")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS registros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habito_id INTEGER NOT NULL,
                periodo TEXT NOT NULL,
                fecha_iso TEXT NOT NULL,
                numero_vez INTEGER NOT NULL,
                hora TEXT NOT NULL,
                UNIQUE(habito_id, periodo, numero_vez),
                FOREIGN KEY (habito_id) REFERENCES habitos(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habito_id INTEGER NOT NULL,
                fecha_iso TEXT NOT NULL,
                texto TEXT NOT NULL,
                UNIQUE(habito_id, fecha_iso),
                FOREIGN KEY (habito_id) REFERENCES habitos(id) ON DELETE CASCADE
            )
        """)


def obtener_habitos():
    with sqlite3.connect(DB_NAME) as conn:
        habitos = conn.execute(
            "SELECT id, nombre, icono, frecuencia, meta, hora_objetivo, minutos_antes FROM habitos ORDER BY id ASC"
        ).fetchall()
        resultado = []
        for hid, nombre, icono, frecuencia, meta, hora_obj, min_antes in habitos:
            periodo = obtener_periodo_actual(frecuencia)
            filas = conn.execute(
                "SELECT numero_vez, fecha_iso, hora FROM registros WHERE habito_id = ? AND periodo = ?",
                (hid, periodo)
            ).fetchall()
            marcadas = {num: (f_iso, h_reg) for num, f_iso, h_reg in filas}
            resultado.append({
                "id": hid,
                "nombre": nombre,
                "icono": icono,
                "frecuencia": frecuencia,
                "meta": meta,
                "hora_objetivo": hora_obj or "",
                "minutos_antes": min_antes if min_antes is not None else 5,
                "marcadas": marcadas,
            })
        return resultado


def guardar_habito(nombre, icono, frecuencia, meta, hora_objetivo, minutos_antes, edit_id=None):
    hoy = date.today().isoformat()
    with sqlite3.connect(DB_NAME) as conn:
        if edit_id is None:
            conn.execute(
                """
                INSERT INTO habitos (nombre, icono, frecuencia, meta, hora_objetivo, minutos_antes, fecha_creacion)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (nombre.strip(), icono, frecuencia, meta, hora_objetivo.strip(), minutos_antes, hoy)
            )
        else:
            conn.execute(
                """
                UPDATE habitos
                SET nombre = ?, icono = ?, frecuencia = ?, meta = ?, hora_objetivo = ?, minutos_antes = ?
                WHERE id = ?
                """,
                (nombre.strip(), icono, frecuencia, meta, hora_objetivo.strip(), minutos_antes, edit_id)
            )


def marcar_casilla(habito_id, frecuencia, numero_vez, estado):
    periodo = obtener_periodo_actual(frecuencia)
    hoy_iso = date.today().isoformat()
    hora_actual = datetime.now().strftime("%H:%M")
    with sqlite3.connect(DB_NAME) as conn:
        if estado:
            conn.execute("""
                INSERT INTO registros (habito_id, periodo, fecha_iso, numero_vez, hora)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(habito_id, periodo, numero_vez)
                DO UPDATE SET fecha_iso = excluded.fecha_iso, hora = excluded.hora
            """, (habito_id, periodo, hoy_iso, numero_vez, hora_actual))
        else:
            conn.execute(
                "DELETE FROM registros WHERE habito_id = ? AND periodo = ? AND numero_vez = ?",
                (habito_id, periodo, numero_vez)
            )


def eliminar_habito(habito_id):
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM habitos WHERE id = ?", (habito_id,))


def obtener_nota(habito_id):
    hoy_iso = date.today().isoformat()
    with sqlite3.connect(DB_NAME) as conn:
        fila = conn.execute(
            "SELECT texto FROM notas WHERE habito_id = ? AND fecha_iso = ?",
            (habito_id, hoy_iso)
        ).fetchone()
        return fila[0] if fila else ""


def guardar_nota(habito_id, texto):
    hoy_iso = date.today().isoformat()
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("""
            INSERT INTO notas (habito_id, fecha_iso, texto)
            VALUES (?, ?, ?)
            ON CONFLICT(habito_id, fecha_iso) DO UPDATE SET texto = excluded.texto
        """, (habito_id, hoy_iso, texto.strip()))


def obtener_estadisticas():
    with sqlite3.connect(DB_NAME) as conn:
        total_realizadas = conn.execute("SELECT COUNT(*) FROM registros").fetchone()[0]
        fechas_raw = conn.execute(
            "SELECT DISTINCT fecha_iso FROM registros ORDER BY fecha_iso ASC"
        ).fetchall()

        fechas = [date.fromisoformat(f[0]) for f in fechas_raw]
        mejor_racha = 0
        racha_actual = 0
        prev = None
        for f in fechas:
            if prev and (f - prev).days == 1:
                racha_actual += 1
            else:
                racha_actual = 1
            mejor_racha = max(mejor_racha, racha_actual)
            prev = f

        por_dia = [0] * 7
        todas_fechas = conn.execute("SELECT fecha_iso FROM registros").fetchall()
        for (f_iso,) in todas_fechas:
            por_dia[date.fromisoformat(f_iso).weekday()] += 1

        habitos = obtener_habitos()
        if habitos:
            cumplidos_hoy = sum(1 for h in habitos if len(h["marcadas"]) >= h["meta"])
            porcentaje = round((cumplidos_hoy / len(habitos)) * 100, 1)
        else:
            porcentaje = 0.0

        return {
            "mejor_racha": mejor_racha,
            "porcentaje": porcentaje,
            "realizadas": total_realizadas,
            "por_dia": por_dia,
        }


def main(page: ft.Page):
    iniciar_db()

    page.title = "Disciplina y Hábitos"
    page.window.width = 450
    page.window.height = 780
    page.padding = 0
    page.bgcolor = COLOR_FONDO
    page.theme_mode = ft.ThemeMode.LIGHT

    estado = {
        "vista": "habitos",
        "habito_activo": None,
        "edit_id": None,
        "icono": "icon:run",
        "frecuencia": "Diario",
        "minutos_antes": 5,
        "alarma_habito_id": None,
    }
    alarmas_disparadas = set()

    # --- Ventana emergente de alarma ---
    texto_alarma = ft.Text("", size=14, color=COLOR_TEXTO)

    def cerrar_alarma(e=None):
        dialogo_alarma.open = False
        page.update()

    def ir_desde_alarma(e=None):
        dialogo_alarma.open = False
        if estado["alarma_habito_id"] is not None:
            abrir_detalle(estado["alarma_habito_id"])
        else:
            page.update()

    dialogo_alarma = ft.AlertDialog(
        modal=True,
        title=ft.Text("⏰ ¡Alarma de hábito!", weight=ft.FontWeight.BOLD, color=COLOR_AMBAR),
        content=texto_alarma,
        actions=[
            ft.TextButton("Entendido", on_click=cerrar_alarma),
            ft.Button("Ir al hábito", bgcolor=COLOR_VERDE, color=COLOR_BLANCO, on_click=ir_desde_alarma),
        ],
    )
    page.overlay.append(dialogo_alarma)

    def disparar_aviso(titulo_habito, hora_prog, num_casilla, min_antes, habito_id=None):
        estado["alarma_habito_id"] = habito_id
        if habito_id is None:
            texto_alarma.value = "Tu alarma funciona correctamente. Sonará antes de cada hora programada."
        else:
            texto_alarma.value = (
                f"{titulo_habito}\n\n"
                f"Faltan {min_antes} minutos para la casilla #{num_casilla} ({hora_prog})."
            )
        sonar_alarma()
        dialogo_alarma.open = True
        page.update()

    # --- Vigilante de alarmas en segundo plano ---
    async def vigilar_alarmas():
        while True:
            ahora = datetime.now()
            clave_ahora = ahora.strftime("%Y-%m-%d %H:%M")

            for h in obtener_habitos():
                min_antes = h["minutos_antes"]
                if min_antes <= 0 or not h["hora_objetivo"]:
                    continue

                horas_lista = [x.strip() for x in h["hora_objetivo"].split(",") if x.strip()]
                for idx, h_str in enumerate(horas_lista):
                    num_casilla = idx + 1
                    if num_casilla in h["marcadas"]:
                        continue
                    try:
                        hora_obj_dt = datetime.combine(
                            ahora.date(),
                            datetime.strptime(h_str, "%H:%M").time()
                        )
                    except ValueError:
                        continue

                    momento_alarma = hora_obj_dt - timedelta(minutes=min_antes)
                    clave_alarma = (h["id"], num_casilla, momento_alarma.strftime("%Y-%m-%d %H:%M"))

                    if momento_alarma.strftime("%Y-%m-%d %H:%M") == clave_ahora and clave_alarma not in alarmas_disparadas:
                        alarmas_disparadas.add(clave_alarma)
                        disparar_aviso(
                            h["nombre"],
                            h_str,
                            num_casilla,
                            min_antes,
                            habito_id=h["id"],
                        )

            await asyncio.sleep(15)

    # --- Reloj visual (TimePicker) ---
    campo_horas_form = ft.TextField(
        label="Horas (opcional)",
        hint_text="Usa el reloj para agregar",
        expand=True,
        bgcolor=COLOR_BLANCO,
        border_color=COLOR_BORDE,
    )

    def on_hora_elegida(e):
        if selector_hora.value:
            h_str = selector_hora.value.strftime("%H:%M")
            actual = campo_horas_form.value.strip() if campo_horas_form.value else ""
            campo_horas_form.value = f"{actual}, {h_str}" if actual else h_str
            page.update()

    selector_hora = ft.TimePicker(
        confirm_text="Aceptar",
        cancel_text="Cancelar",
        help_text="Elige la hora",
        on_change=on_hora_elegida,
    )
    page.overlay.append(selector_hora)

    contenedor_principal = ft.Container(expand=True)

    # ==========================================================
    # PANTALLA 1: CÍRCULOS DE PROGRESO
    # ==========================================================
    def construir_vista_habitos():
        habitos = obtener_habitos()
        tarjetas = []

        for h in habitos:
            hechos = len(h["marcadas"])
            meta = h["meta"]
            progreso = min(1.0, hechos / meta)
            completado = hechos >= meta

            visual_centro = renderizar_visual(
                h["icono"],
                tamano=42,
                color=COLOR_BLANCO if completado else COLOR_VERDE,
            )

            circulo = ft.Container(
                width=136,
                height=136,
                border_radius=68,
                bgcolor=COLOR_VERDE if completado else COLOR_BLANCO,
                border=ft.Border.all(1, COLOR_VERDE if completado else COLOR_BORDE),
                alignment=ft.Alignment(0, 0),
                on_click=lambda e, hab=h: abrir_detalle(hab["id"]),
                content=ft.Stack(
                    alignment=ft.Alignment(0, 0),
                    controls=[
                        ft.ProgressRing(
                            width=128,
                            height=128,
                            value=progreso,
                            stroke_width=7,
                            color=COLOR_BLANCO if completado else COLOR_VERDE,
                            bgcolor=COLOR_GRIS_ANILLO,
                        ),
                        ft.Column(
                            alignment=ft.MainAxisAlignment.CENTER,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=4,
                            controls=[
                                visual_centro,
                                ft.Text(
                                    f"{hechos}/{meta} ✓" if completado else f"{hechos}/{meta}",
                                    size=12,
                                    weight=ft.FontWeight.BOLD,
                                    color=COLOR_BLANCO if completado else COLOR_TEXTO,
                                ),
                            ],
                        ),
                    ],
                ),
            )

            subtitulo = h["frecuencia"].upper()
            if h["hora_objetivo"]:
                primera_hora = h["hora_objetivo"].split(",")[0].strip()
                if h["minutos_antes"] > 0:
                    subtitulo = f"{subtitulo} • {primera_hora} (-{h['minutos_antes']}m)"
                else:
                    subtitulo = f"{subtitulo} • {primera_hora}"

            bloque = ft.Container(
                expand=True,
                padding=6,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=6,
                    controls=[
                        circulo,
                        ft.Text(
                            h["nombre"],
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color=COLOR_TEXTO,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            subtitulo,
                            size=10,
                            color=COLOR_SUBTEXTO,
                            text_align=ft.TextAlign.CENTER,
                        ),
                    ],
                ),
            )
            tarjetas.append(bloque)

        # Círculo "+" para agregar nueva tarea
        boton_agregar = ft.Container(
            expand=True,
            padding=6,
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                controls=[
                    ft.Container(
                        width=136,
                        height=136,
                        border_radius=68,
                        border=ft.Border.all(3, COLOR_VERDE),
                        bgcolor=COLOR_BLANCO,
                        alignment=ft.Alignment(0, 0),
                        on_click=lambda e: abrir_formulario(),
                        content=ft.Icon(ft.Icons.ADD_ROUNDED, size=54, color=COLOR_VERDE),
                    ),
                    ft.Text(
                        "Agregar tarea",
                        size=13,
                        weight=ft.FontWeight.BOLD,
                        color=COLOR_TEXTO,
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
            ),
        )
        tarjetas.append(boton_agregar)

        filas = []
        for i in range(0, len(tarjetas), 2):
            par = tarjetas[i:i + 2]
            if len(par) == 1:
                par.append(ft.Container(expand=True))
            filas.append(ft.Row(spacing=10, controls=par))

        return ft.Container(
            expand=True,
            padding=18,
            bgcolor=COLOR_FONDO,
            content=ft.Column(
                expand=True,
                spacing=14,
                controls=[
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                        border_radius=14,
                        bgcolor=COLOR_BLANCO,
                        border=ft.Border.all(1, COLOR_BORDE),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Column(
                                    spacing=1,
                                    controls=[
                                        ft.Text(
                                            "Control de Disciplina",
                                            size=18,
                                            weight=ft.FontWeight.BOLD,
                                            color=COLOR_TEXTO,
                                        ),
                                        ft.Text(
                                            date.today().strftime("%d %b %Y").upper(),
                                            size=11,
                                            weight=ft.FontWeight.BOLD,
                                            color=COLOR_AMBAR,
                                        ),
                                    ],
                                ),
                                ft.Row(
                                    spacing=2,
                                    controls=[
                                        ft.TextButton(
                                            "Probar",
                                            icon=ft.Icons.NOTIFICATIONS_ACTIVE_ROUNDED,
                                            style=ft.ButtonStyle(color=COLOR_AMBAR),
                                            on_click=lambda e: disparar_aviso("", "", 0, 0),
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    ),
                    ft.Column(
                        expand=True,
                        scroll=ft.ScrollMode.AUTO,
                        spacing=14,
                        controls=filas,
                    ),
                    barra_navegacion(),
                ],
            ),
        )

    # ==========================================================
    # PANTALLA 2: ESTADÍSTICAS
    # ==========================================================
    def construir_vista_estadisticas():
        stats = obtener_estadisticas()
        habitos = obtener_habitos()
        dias_etiquetas = ["L", "M", "M", "J", "V", "S", "D"]
        max_val = max(stats["por_dia"]) if max(stats["por_dia"]) > 0 else 1

        barras = []
        for idx, dia in enumerate(dias_etiquetas):
            val = stats["por_dia"][idx]
            altura = max(12, int((val / max_val) * 110))
            barras.append(
                ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.END,
                    spacing=6,
                    controls=[
                        ft.Text(str(val), size=11, color=COLOR_TEXTO, weight=ft.FontWeight.BOLD),
                        ft.Container(
                            width=24,
                            height=altura,
                            border_radius=8,
                            bgcolor=COLOR_VERDE if val > 0 else COLOR_GRIS_ANILLO,
                        ),
                        ft.Text(dia, size=12, weight=ft.FontWeight.BOLD, color=COLOR_SUBTEXTO),
                    ],
                )
            )

        iconos_habitos = [
            ft.Container(
                width=46,
                height=46,
                border_radius=23,
                bgcolor=COLOR_VERDE_SUAVE,
                border=ft.Border.all(1, COLOR_VERDE),
                alignment=ft.Alignment(0, 0),
                content=renderizar_visual(h["icono"], tamano=22, color=COLOR_VERDE),
            )
            for h in habitos[:6]
        ]

        return ft.Container(
            expand=True,
            padding=18,
            bgcolor=COLOR_FONDO,
            content=ft.Column(
                expand=True,
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=22, vertical=8),
                        border_radius=20,
                        bgcolor=COLOR_VERDE,
                        content=ft.Text(
                            "TODO EL TIEMPO",
                            size=13,
                            weight=ft.FontWeight.BOLD,
                            color=COLOR_BLANCO,
                        ),
                    ),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=8,
                        controls=iconos_habitos if iconos_habitos else [
                            ft.Text("Agrega hábitos para ver estadísticas", color=COLOR_SUBTEXTO)
                        ],
                    ),
                    ft.Container(
                        padding=16,
                        border_radius=14,
                        bgcolor=COLOR_BLANCO,
                        border=ft.Border.all(1, COLOR_BORDE),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_AROUND,
                            controls=[
                                ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            str(stats["mejor_racha"]),
                                            size=28,
                                            weight=ft.FontWeight.BOLD,
                                            color=COLOR_VERDE,
                                        ),
                                        ft.Text("MEJOR RACHA", size=11, color=COLOR_SUBTEXTO),
                                    ],
                                ),
                                ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            f"{stats['porcentaje']}%",
                                            size=28,
                                            weight=ft.FontWeight.BOLD,
                                            color=COLOR_TEXTO,
                                        ),
                                        ft.Text("CUMPLIMIENTO", size=11, color=COLOR_SUBTEXTO),
                                    ],
                                ),
                                ft.Column(
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    controls=[
                                        ft.Text(
                                            str(stats["realizadas"]),
                                            size=28,
                                            weight=ft.FontWeight.BOLD,
                                            color=COLOR_AMBAR,
                                        ),
                                        ft.Text("REALIZADAS", size=11, color=COLOR_SUBTEXTO),
                                    ],
                                ),
                            ],
                        ),
                    ),
                    ft.Text("REALIZADAS POR DÍA", size=13, weight=ft.FontWeight.BOLD, color=COLOR_SUBTEXTO),
                    ft.Container(
                        height=170,
                        padding=14,
                        border_radius=14,
                        bgcolor=COLOR_BLANCO,
                        border=ft.Border.all(1, COLOR_BORDE),
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_AROUND,
                            vertical_alignment=ft.CrossAxisAlignment.END,
                            controls=barras,
                        ),
                    ),
                    ft.Container(expand=True),
                    barra_navegacion(),
                ],
            ),
        )

    # ==========================================================
    # PANTALLA 3: DETALLE DE TAREA, CASILLAS Y NOTA DEL DÍA
    # ==========================================================
    def construir_vista_detalle():
        habitos = obtener_habitos()
        h = next((x for x in habitos if x["id"] == estado["habito_activo"]), None)
        if not h:
            return construir_vista_habitos()

        lista_horas = [x.strip() for x in h["hora_objetivo"].split(",") if x.strip()]
        casillas = []
        for i in range(1, h["meta"] + 1):
            esta_marcada = i in h["marcadas"]
            h_prog = lista_horas[i - 1] if i - 1 < len(lista_horas) else ""
            titulo = f"#{i} ({h_prog})" if h_prog else f"#{i}"
            sub = f"● Hecho {h['marcadas'][i][1]}" if esta_marcada else "● Pendiente"

            casillas.append(
                ft.Container(
                    expand=True,
                    padding=8,
                    border_radius=10,
                    bgcolor=COLOR_VERDE_SUAVE if esta_marcada else COLOR_BLANCO,
                    border=ft.Border.all(1.5 if esta_marcada else 1, COLOR_VERDE if esta_marcada else COLOR_BORDE),
                    content=ft.Column(
                        spacing=2,
                        controls=[
                            ft.Checkbox(
                                label=titulo,
                                value=esta_marcada,
                                active_color=COLOR_VERDE,
                                on_change=lambda e, hid=h["id"], fr=h["frecuencia"], num=i: on_marcar(
                                    hid, fr, num, e.control.value
                                ),
                            ),
                            ft.Text(
                                sub,
                                size=11,
                                color=COLOR_VERDE if esta_marcada else COLOR_SUBTEXTO,
                            ),
                        ],
                    ),
                )
            )

        filas_casillas = []
        for idx in range(0, len(casillas), 2):
            par = casillas[idx:idx + 2]
            if len(par) == 1:
                par.append(ft.Container(expand=True))
            filas_casillas.append(ft.Row(spacing=8, controls=par))

        info_alarma = (
            f"Alarma activa: {h['minutos_antes']} min antes de cada hora"
            if h["minutos_antes"] > 0 and h["hora_objetivo"]
            else "Sin alarma programada"
        )

        campo_nota = ft.TextField(
            value=obtener_nota(h["id"]),
            hint_text="Escribe tu nota de hoy (ej: ¡Meta cumplida!)...",
            multiline=True,
            min_lines=3,
            max_lines=5,
            bgcolor=COLOR_BLANCO,
            border_color=COLOR_BORDE,
        )

        def on_listo(e):
            guardar_nota(h["id"], campo_nota.value or "")
            cambiar_vista("habitos")

        return ft.Container(
            expand=True,
            padding=18,
            bgcolor=COLOR_FONDO,
            content=ft.Column(
                expand=True,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.TextButton("← Volver", on_click=lambda e: cambiar_vista("habitos")),
                            ft.Row(
                                spacing=4,
                                controls=[
                                    ft.TextButton(
                                        "Modificar",
                                        icon=ft.Icons.EDIT_ROUNDED,
                                        style=ft.ButtonStyle(color=COLOR_AMBAR),
                                        on_click=lambda e: abrir_formulario(h),
                                    ),
                                    ft.TextButton(
                                        "",
                                        icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                        style=ft.ButtonStyle(color=COLOR_ROJO),
                                        on_click=lambda e: on_eliminar(h["id"]),
                                    ),
                                ],
                            ),
                        ],
                    ),
                    ft.Container(
                        width=76,
                        height=76,
                        border_radius=38,
                        bgcolor=COLOR_VERDE_SUAVE,
                        border=ft.Border.all(2, COLOR_VERDE),
                        alignment=ft.Alignment(0, 0),
                        content=renderizar_visual(h["icono"], tamano=36, color=COLOR_VERDE),
                    ),
                    ft.Text(
                        f"{h['nombre']} ({h['frecuencia']})",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=COLOR_TEXTO,
                    ),
                    ft.Text(info_alarma, size=12, color=COLOR_AMBAR, weight=ft.FontWeight.BOLD),
                    ft.Column(spacing=8, controls=filas_casillas),
                    campo_nota,
                    ft.Button(
                        "LISTO",
                        width=360,
                        bgcolor=COLOR_VERDE,
                        color=COLOR_BLANCO,
                        on_click=on_listo,
                    ),
                ],
            ),
        )

    # ==========================================================
    # PANTALLA 4: AGREGAR / MODIFICAR HÁBITO
    # ==========================================================
    def construir_vista_formulario():
        hab_edit = None
        if estado["edit_id"] is not None:
            hab_edit = next((x for x in obtener_habitos() if x["id"] == estado["edit_id"]), None)

        campo_nombre = ft.TextField(
            label="Nombre del hábito",
            value=hab_edit["nombre"] if hab_edit else "",
            hint_text="Ej: Beber agua, Correr, Meditar...",
            bgcolor=COLOR_BLANCO,
            border_color=COLOR_BORDE,
        )
        campo_meta = ft.TextField(
            label="Veces por periodo",
            value=str(hab_edit["meta"]) if hab_edit else "1",
            bgcolor=COLOR_BLANCO,
            border_color=COLOR_BORDE,
        )
        campo_horas_form.value = hab_edit["hora_objetivo"] if hab_edit else ""

        botones_freq = {}

        def elegir_freq(f):
            estado["frecuencia"] = f
            for k, b in botones_freq.items():
                b.bgcolor = COLOR_VERDE if k == f else COLOR_BLANCO
                b.color = COLOR_BLANCO if k == f else COLOR_TEXTO
            page.update()

        for f in ["Diario", "Semanal", "Mensual"]:
            activo = estado["frecuencia"] == f
            botones_freq[f] = ft.Button(
                f,
                bgcolor=COLOR_VERDE if activo else COLOR_BLANCO,
                color=COLOR_BLANCO if activo else COLOR_TEXTO,
                on_click=lambda e, fr=f: elegir_freq(fr),
            )

        botones_alarma = {}

        def elegir_alarma(m):
            estado["minutos_antes"] = m
            for k, b in botones_alarma.items():
                b.bgcolor = COLOR_AMBAR if k == m else COLOR_BLANCO
                b.color = COLOR_BLANCO if k == m else COLOR_TEXTO
            page.update()

        for mins in OPCIONES_ALARMA:
            etiqueta = "No" if mins == 0 else f"{mins}m"
            activo = estado["minutos_antes"] == mins
            botones_alarma[mins] = ft.Button(
                etiqueta,
                bgcolor=COLOR_AMBAR if activo else COLOR_BLANCO,
                color=COLOR_BLANCO if activo else COLOR_TEXTO,
                on_click=lambda e, m=mins: elegir_alarma(m),
            )

        # Vista previa del ícono o imagen seleccionada
        preview_visual = ft.Container(
            width=64,
            height=64,
            border_radius=32,
            bgcolor=COLOR_VERDE_SUAVE,
            border=ft.Border.all(2, COLOR_VERDE),
            alignment=ft.Alignment(0, 0),
            content=renderizar_visual(estado["icono"], tamano=30, color=COLOR_VERDE),
        )

        def actualizar_visual(nuevo_valor):
            estado["icono"] = nuevo_valor
            preview_visual.content = renderizar_visual(nuevo_valor, tamano=30, color=COLOR_VERDE)
            page.update()

        def on_subir_imagen(e):
            ruta_img = seleccionar_imagen_pc()
            if ruta_img:
                actualizar_visual(ruta_img)

        def on_guardar(e):
            if campo_nombre.value and campo_nombre.value.strip():
                try:
                    meta = max(1, int(campo_meta.value.strip()))
                except ValueError:
                    meta = 1
                guardar_habito(
                    campo_nombre.value,
                    estado["icono"],
                    estado["frecuencia"],
                    meta,
                    campo_horas_form.value or "",
                    estado["minutos_antes"],
                    edit_id=estado["edit_id"],
                )
                cambiar_vista("habitos")

        return ft.Container(
            expand=True,
            padding=18,
            bgcolor=COLOR_FONDO,
            content=ft.Column(
                expand=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=12,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.TextButton("← Cancelar", on_click=lambda e: cambiar_vista("habitos")),
                            ft.Text(
                                "Modificar Hábito" if hab_edit else "Nuevo Hábito",
                                size=17,
                                weight=ft.FontWeight.BOLD,
                                color=COLOR_TEXTO,
                            ),
                            ft.Container(width=60),
                        ],
                    ),
                    campo_nombre,
                    campo_meta,
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Text("Repetir:", color=COLOR_SUBTEXTO),
                            botones_freq["Diario"],
                            botones_freq["Semanal"],
                            botones_freq["Mensual"],
                        ],
                    ),
                    ft.Row(
                        controls=[
                            ft.Button(
                                "+ Hora",
                                icon=ft.Icons.ACCESS_TIME_ROUNDED,
                                bgcolor=COLOR_BLANCO,
                                color=COLOR_TEXTO,
                                on_click=lambda e: abrir_reloj(),
                            ),
                            campo_horas_form,
                        ]
                    ),
                    ft.Text("Alarma antes de cada hora:", size=13, color=COLOR_SUBTEXTO),
                    ft.Row(
                        spacing=6,
                        controls=[botones_alarma[m] for m in OPCIONES_ALARMA],
                    ),
                    ft.Row(
                        spacing=12,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            preview_visual,
                            ft.Button(
                                "Elegir imagen de mi PC",
                                icon=ft.Icons.IMAGE_ROUNDED,
                                bgcolor=COLOR_BLANCO,
                                color=COLOR_TEXTO,
                                on_click=on_subir_imagen,
                            ),
                        ],
                    ),
                    ft.Text("O elige un ícono moderno:", size=12, color=COLOR_SUBTEXTO),
                    ft.Row(
                        wrap=True,
                        spacing=6,
                        controls=[
                            ft.Container(
                                width=46,
                                height=46,
                                border_radius=12,
                                bgcolor=COLOR_BLANCO,
                                border=ft.Border.all(1, COLOR_BORDE),
                                alignment=ft.Alignment(0, 0),
                                on_click=lambda e, k=clave: actualizar_visual(f"icon:{k}"),
                                content=ft.Icon(icono_md, size=24, color=COLOR_VERDE),
                            )
                            for clave, icono_md in ICONOS_MODERNOS.items()
                        ],
                    ),
                    ft.Button(
                        "GUARDAR",
                        width=380,
                        bgcolor=COLOR_VERDE,
                        color=COLOR_BLANCO,
                        on_click=on_guardar,
                    ),
                ],
            ),
        )

    # --- Navegación inferior ---
    def barra_navegacion():
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=4),
            border_radius=14,
            bgcolor=COLOR_BLANCO,
            border=ft.Border.all(1, COLOR_BORDE),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                controls=[
                    ft.TextButton(
                        "Hábitos",
                        icon=ft.Icons.CHECK_CIRCLE_OUTLINE_ROUNDED,
                        style=ft.ButtonStyle(color=COLOR_TEXTO),
                        on_click=lambda e: cambiar_vista("habitos"),
                    ),
                    ft.TextButton(
                        "Estadísticas",
                        icon=ft.Icons.BAR_CHART_ROUNDED,
                        style=ft.ButtonStyle(color=COLOR_TEXTO),
                        on_click=lambda e: cambiar_vista("estadisticas"),
                    ),
                    ft.TextButton(
                        "Nuevo",
                        icon=ft.Icons.ADD_CIRCLE_ROUNDED,
                        style=ft.ButtonStyle(color=COLOR_VERDE),
                        on_click=lambda e: abrir_formulario(),
                    ),
                ],
            ),
        )

    def abrir_reloj():
        selector_hora.open = True
        page.update()

    def abrir_detalle(habito_id):
        estado["habito_activo"] = habito_id
        cambiar_vista("detalle")

    def abrir_formulario(hab_edit=None):
        if hab_edit:
            estado["edit_id"] = hab_edit["id"]
            estado["icono"] = hab_edit["icono"]
            estado["frecuencia"] = hab_edit["frecuencia"]
            estado["minutos_antes"] = hab_edit["minutos_antes"]
        else:
            estado["edit_id"] = None
            estado["icono"] = "icon:run"
            estado["frecuencia"] = "Diario"
            estado["minutos_antes"] = 5
        cambiar_vista("formulario")

    def on_marcar(habito_id, frecuencia, numero_vez, valor):
        marcar_casilla(habito_id, frecuencia, numero_vez, valor)
        render()

    def on_eliminar(habito_id):
        eliminar_habito(habito_id)
        cambiar_vista("habitos")

    def cambiar_vista(nueva):
        estado["vista"] = nueva
        render()

    def render():
        if estado["vista"] == "estadisticas":
            contenedor_principal.content = construir_vista_estadisticas()
        elif estado["vista"] == "detalle":
            contenedor_principal.content = construir_vista_detalle()
        elif estado["vista"] == "formulario":
            contenedor_principal.content = construir_vista_formulario()
        else:
            contenedor_principal.content = construir_vista_habitos()
        page.update()

    page.add(contenedor_principal)
    render()
    page.run_task(vigilar_alarmas)


ft.run(main)