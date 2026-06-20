"""Interfaz comun para todos los portales de empleo."""
from abc import ABC, abstractmethod
from collections.abc import Iterator

from ..models import Oferta, ResultadoPostulacion


class AdapterPortal(ABC):
    """Cada portal (Computrabajo, LinkedIn, ...) implementa este contrato."""

    nombre: str = "base"

    @abstractmethod
    def buscar(self, palabra_clave: str, ciudad: str, max_resultados: int) -> Iterator[Oferta]:
        """Genera ofertas para una busqueda dada (listado, sin postularse)."""
        raise NotImplementedError

    @abstractmethod
    def postular(self, oferta: Oferta) -> ResultadoPostulacion:
        """Intenta postularse. Si hay preguntas extra, devuelve estado
        'requiere_manual' con la lista de preguntas, sin enviar nada."""
        raise NotImplementedError
