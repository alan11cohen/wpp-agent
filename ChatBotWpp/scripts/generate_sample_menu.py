"""Genera menu_restaurante_prueba.pdf para testear RAG."""

from pathlib import Path

from fpdf import FPDF

OUTPUT = Path(__file__).resolve().parent.parent / "samples" / "menu_restaurante_prueba.pdf"


def build_pdf() -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 12, "La Esquina de Alan", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, "Cocina de autor - Buenos Aires", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(4)

    sections = [
        (
            "Horarios y ubicacion",
            [
                "Lunes a jueves: 12:00 a 15:30 y 20:00 a 23:30",
                "Viernes y sabado: 12:00 a 00:00",
                "Domingo: cerrado",
                "Direccion: Av. Corrientes 1234, CABA",
                "Reservas por WhatsApp o telefono 11-5555-0199",
                "Delivery: PedidosYa y Rappi (radio 3 km)",
            ],
        ),
        (
            "Entradas",
            [
                "Empanadas criollas (3 u.) - $4.500",
                "Provoleta con oregano - $6.800",
                "Burrata con tomates cherry - $9.200",
                "Tabla de fiambres (2 personas) - $14.000",
            ],
        ),
        (
            "Platos principales",
            [
                "Milanesa napolitana con papas fritas - $12.500",
                "Bife de chorizo (300 g) con ensalada - $18.900",
                "Ravioles de ricota y espinaca - $11.200",
                "Salmon grillado con vegetales - $16.400 (sin TACC)",
                "Hamburguesa La Esquina (doble cheddar) - $10.800",
                "Opcion vegana: curry de garbanzos - $9.600",
            ],
        ),
        (
            "Postres",
            [
                "Flan casero con dulce de leche - $4.200",
                "Brownie con helado - $5.500",
                "Ensalada de frutas - $3.800",
            ],
        ),
        (
            "Bebidas",
            [
                "Agua sin gas 500 ml - $1.500",
                "Gaseosa 500 ml - $2.200",
                "Cerveza artesanal pint - $4.800",
                "Vino malbec copa - $5.600",
            ],
        ),
        (
            "Promociones",
            [
                "Menu ejecutivo lun a vie 12-15 h: entrada + plato + bebida - $15.900",
                "2x1 en empanadas los martes de 19 a 21 h",
            ],
        ),
        (
            "Informacion importante",
            [
                "Aceptamos efectivo, debito, credito y Mercado Pago.",
                "Plato sin TACC: salmon grillado y curry vegano (cocina separada).",
                "No tenemos estacionamiento propio; hay garage a 50 m.",
                "Mascotas: solo en terraza y en portabebes.",
            ],
        ),
    ]

    width = pdf.epw
    for title, lines in sections:
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(width, 10, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        for line in lines:
            pdf.multi_cell(width, 6, f"- {line}")
        pdf.ln(2)

    pdf.set_font("Helvetica", "I", 9)
    pdf.multi_cell(
        width,
        5,
        "Documento de prueba para ChatBotWpp. Preguntas sugeridas: "
        "horario del domingo, precio milanesa, opciones veganas, promocion martes.",
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUTPUT))
    print(f"Generado: {OUTPUT}")


if __name__ == "__main__":
    build_pdf()
