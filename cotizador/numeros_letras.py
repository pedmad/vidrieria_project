"""Conversor exacto de montos en pesos mexicanos (MXN) a letras en español."""

from decimal import Decimal, ROUND_HALF_UP

_UNIDADES = (
    "",
    "un",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
)

_ESPECIALES_10_19 = (
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciséis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
)

_VEINTI = (
    "veinte",
    "veintiún",
    "veintidós",
    "veintitrés",
    "veinticuatro",
    "veinticinco",
    "veintiséis",
    "veintisiete",
    "veintiocho",
    "veintinueve",
)

_DECENAS = (
    "",
    "diez",
    "veinte",
    "treinta",
    "cuarenta",
    "cincuenta",
    "sesenta",
    "setenta",
    "ochenta",
    "noventa",
)

_CENTENAS = (
    "",
    "ciento",
    "doscientos",
    "trescientos",
    "cuatrocientos",
    "quinientos",
    "seiscientos",
    "setecientos",
    "ochocientos",
    "novecientos",
)


def _convertir_menor_1000(numero: int) -> str:
    """Convierte un entero entre 1 y 999 a letras en forma apocopada ('un')."""
    if numero == 100:
        return "cien"

    partes: list[str] = []
    centenas = numero // 100
    resto = numero % 100

    if centenas > 0:
        partes.append(_CENTENAS[centenas])

    if 1 <= resto <= 9:
        partes.append(_UNIDADES[resto])
    elif 10 <= resto <= 19:
        partes.append(_ESPECIALES_10_19[resto - 10])
    elif 20 <= resto <= 29:
        partes.append(_VEINTI[resto - 20])
    elif resto >= 30:
        decena = resto // 10
        unidad = resto % 10
        if unidad == 0:
            partes.append(_DECENAS[decena])
        else:
            partes.append(f"{_DECENAS[decena]} y {_UNIDADES[unidad]}")

    return " ".join(partes)


def _entero_a_letras(numero: int) -> str:
    """Convierte un entero no negativo (hasta cientos de miles de millones)."""
    if numero == 0:
        return "cero"

    partes: list[str] = []

    millones = numero // 1_000_000
    resto_millones = numero % 1_000_000
    if millones > 0:
        if millones == 1:
            partes.append("un millón")
        else:
            partes.append(f"{_entero_a_letras(millones)} millones")

    miles = resto_millones // 1_000
    unidades = resto_millones % 1_000
    if miles > 0:
        if miles == 1:
            partes.append("mil")
        else:
            partes.append(f"{_convertir_menor_1000(miles)} mil")

    if unidades > 0:
        partes.append(_convertir_menor_1000(unidades))

    return " ".join(partes)


def numero_a_letras_mxn(monto: Decimal | float | int | str) -> str:
    """Convierte un monto a texto con el formato de Vidriería Central.

    Ejemplo:
        Decimal("18299.99") -> "dieciocho mil doscientos noventa y nueve pesos 99/100 MN"
    """
    valor = Decimal(str(monto)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if valor < 0:
        raise ValueError("El monto no puede ser negativo.")

    entero = int(valor)
    centavos = int((valor - entero) * 100)
    texto_entero = _entero_a_letras(entero)

    if entero == 1:
        moneda = "peso"
    elif entero >= 1_000_000 and entero % 1_000_000 == 0:
        moneda = "de pesos"
    else:
        moneda = "pesos"

    return f"{texto_entero} {moneda} {centavos:02d}/100 MN"
