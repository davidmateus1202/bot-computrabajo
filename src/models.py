"""Estructuras de datos del dominio."""
from dataclasses import dataclass, field


@dataclass
class Oferta:
    """Una oferta de empleo encontrada en un portal."""
    fuente: str            # "computrabajo", "linkedin", ...
    id_externo: str        # identificador unico dentro del portal
    titulo: str
    empresa: str
    ciudad: str
    url: str
    descripcion: str = ""
    salario: str = ""
    modalidad: str = ""
    apply_url: str = ""    # URL directa de postulacion (data-href-offer-apply)

    # Resultado del matcher (se rellena despues)
    score: int | None = None
    razon_score: str = ""

    @property
    def clave(self) -> str:
        """Clave unica para deduplicar entre ejecuciones."""
        return f"{self.fuente}:{self.id_externo}"


@dataclass
class ResultadoPostulacion:
    """Resultado de intentar postularse a una oferta."""
    exito: bool
    estado: str            # "postulado", "requiere_manual", "error", "omitido"
    detalle: str = ""
    preguntas: list[str] = field(default_factory=list)
